# ChannelInboundHandlerAdapter và ChannelDuplexHandler

Trong Netty, **handler** là điểm ứng dụng nhận và chuyển tiếp sự kiện của một `Channel`. Hai lớp dễ gặp khi thiết kế handler là `ChannelInboundHandlerAdapter` và `ChannelDuplexHandler`. Chúng có phần chung là tiếp nhận sự kiện **inbound**, nhưng `ChannelDuplexHandler` còn tham gia đường **outbound** như `write`, `flush`, `read` hoặc `close`. Chọn sai loại handler hoặc quên chuyển tiếp sự kiện có thể khiến pipeline ngừng đọc, phản hồi không được gửi, promise không hoàn tất hoặc `ByteBuf` bị rò rỉ.

Bài thuộc chương **Thiết kế Handler** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục đích là xây dựng client/server bất đồng bộ với Netty, hiểu `EventLoop`, `Channel` và pipeline handler/codec cho TCP/UDP, đồng thời quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel` mà **không chặn EventLoop**. Bài này tập trung vào hợp đồng của hai adapter, cách chọn lớp và cách dùng an toàn trong thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn cần:

1. Nêu được sự khác nhau giữa **inbound-only handler** và **duplex handler**.
2. Nhận diện các callback `channelActive`, `channelRead`, `channelReadComplete`, `channelWritabilityChanged`, `write`, `flush` và `close`.
3. Vẽ đúng hướng sự kiện **inbound HEAD → TAIL** và **outbound TAIL → HEAD**, hiểu khác biệt giữa `ctx.writeAndFlush()` và `channel.writeAndFlush()`.
4. Thiết kế handler quan sát dữ liệu mà vẫn chuyển tiếp đúng; biết khi nào cần `fireChannelRead`, `ctx.write`, `ctx.flush` và `promise`.
5. Xác định bên nào sở hữu `ByteBuf` khi tiêu thụ, chuyển tiếp, sao chép hoặc gửi lại buffer.
6. Chọn handler instance riêng cho từng kết nối; chỉ dùng `@Sharable` khi thật sự thread-safe và không trộn trạng thái các Channel.
7. Viết ví dụ TCP line echo có **inbound audit** và **duplex wire metrics**, kiểm thử bằng `EmbeddedChannel`.
8. Tránh chặn worker EventLoop và phối hợp đúng với backpressure, TLS và transport UDP.

**Tiền đề:** Java căn bản, TCP là dòng byte, `ChannelPipeline`, `ChannelInitializer`, `ChannelHandlerContext` và `EventLoopGroup`. Ví dụ dùng API Netty 4.x.

## 2. Một pipeline có hai hướng sự kiện

Trước khi chọn lớp cha cho handler, phải hiểu event đang đi **hướng nào**.

~~~mermaid
flowchart LR
    OS["Socket TCP"] --> Head["HEAD"]
    Head --> Wire["Duplex wire metrics"]
    Wire --> Frame["Frame decoder"]
    Frame --> Decode["String decoder"]
    Decode --> Audit["Inbound audit"]
    Audit --> Business["Business handler"]
    Business --> Tail["TAIL"]
~~~

Đường **inbound** đi từ HEAD về TAIL qua những handler xử lý inbound. Đường **outbound** bắt đầu tại vị trí phát sự kiện (thường là TAIL khi gọi từ `Channel`, hoặc một `ChannelHandlerContext` cụ thể) rồi đi ngược về HEAD qua những handler xử lý outbound.

~~~mermaid
flowchart RL
    Business["Business handler<br/>ctx.writeAndFlush(String)"] --> Encoder["StringEncoder<br/>String → ByteBuf"]
    Encoder --> Duplex["Duplex wire metrics<br/>write(ByteBuf), flush()"]
    Duplex --> Head["HEAD / socket"]
~~~

Lưu ý: hai sơ đồ mô tả **vai trò và đường đi sự kiện**, không có nghĩa mỗi hộp là một thread. Nếu không gắn executor riêng, callback của các handler trên cùng Channel thường chạy trên `EventLoop` của Channel ấy.

### 2.1. Inbound, outbound và luồng dữ liệu không đồng nhất

| Khái niệm | Ví dụ | Điều không được suy ra |
| --- | --- | --- |
| **Inbound event** | `channelRead(ctx, ByteBuf)` | Một lần đọc luôn đủ một request TCP |
| **Outbound event** | `write(ctx, msg, promise)` | Future ghi thành công nghĩa là client đã xử lý nghiệp vụ |
| **Message trong pipeline** | `ByteBuf`, `String`, `DatagramPacket`, đối tượng request | Tất cả handler đều nhìn thấy cùng một kiểu message |
| **Executor/thread** | `EventLoop`, `DefaultEventExecutorGroup` | Mỗi handler có thread riêng |

Các callback bị chi phối bởi vị trí handler và kiểu dữ liệu mà handler trước đó đã phát ra. Một handler được đặt sau `LineBasedFrameDecoder` có thể chỉ nhận frame hoàn chỉnh, còn handler trước decoder thấy những mảnh byte transport đọc được.

## 3. So sánh ChannelInboundHandlerAdapter và ChannelDuplexHandler

Hai lớp đều thuộc `io.netty.channel`. Về thiết kế, `ChannelDuplexHandler` kế thừa `ChannelInboundHandlerAdapter` và bổ sung khả năng xử lý `ChannelOutboundHandler`.

| Tiêu chí | `ChannelInboundHandlerAdapter` | `ChannelDuplexHandler` |
| --- | --- | --- |
| Nhận inbound events | **Có** | **Có** |
| Override `channelRead`, `channelActive`, `channelReadComplete` | **Có** | **Có** |
| Override `channelWritabilityChanged` | **Có** (đây là inbound event) | **Có** |
| Override `exceptionCaught` | **Có** | **Có** |
| Override `write(ctx, msg, promise)` | **Không** trực tiếp từ lớp này | **Có** |
| Override `flush(ctx)` | **Không** | **Có** |
| Override `read(ctx)`, `close(ctx, promise)` | **Không** | **Có** |
| Mặc định chuyển tiếp sự kiện | Các phương thức adapter mặc định forward | Các phương thức inbound/outbound mặc định forward |
| Tình huống phù hợp | Audit/validation inbound, đếm frame, lifecycle, kiểm tra idle | Quan sát cả đọc/ghi, ghi metrics wire, điều phối flush, chính sách I/O hai chiều |
| Quản lý reference-counting tự động cho `channelRead`? | **Không** | **Không** |
| Mặc nhiên an toàn để share giữa mọi Channel? | **Không** | **Không** |

**Một chi tiết thường bị bỏ qua:** Để theo dõi `Channel.isWritable()` thông qua `channelWritabilityChanged`, **không bắt buộc** dùng `ChannelDuplexHandler`, vì sự kiện thay đổi writability là inbound event. Chỉ chọn duplex khi thực sự cần can thiệp hoặc quan sát outbound operations như `write` và `flush`.

### 3.1. Khi nào nên dùng lớp nào?

Chọn `ChannelInboundHandlerAdapter` khi handler chỉ cần:

- Theo dõi lifecycle của kết nối: `channelActive`, `channelInactive`, `userEventTriggered`.
- Kiểm tra/đếm dữ liệu inbound, chuyển tiếp message còn hợp lệ.
- Làm việc với inbound exception, timeout hoặc thay đổi writability.
- Chặn một inbound message không hợp lệ và **chủ động** trả lời hoặc đóng kết nối.

Chọn `ChannelDuplexHandler` khi cần:

- Đo cả số byte **đã đọc** và số byte **được đưa vào outbound pipeline**.
- Ghi nhận số lần `flush`/`write` theo Channel.
- Thực thi chính sách outbound như audit, giới hạn kiểu dữ liệu gửi hoặc phối hợp read/flush.
- Theo dõi/điều chỉnh lifecycle outbound, ví dụ `disconnect` hay `close`, với quyền hạn và chính sách rõ ràng.

**Không chọn duplex chỉ vì “mạnh hơn”.** Phạm vi can thiệp lớn hơn cũng làm tăng nguy cơ quên `ctx.write(...)`, `ctx.flush()` hoặc không hoàn tất `ChannelPromise`.

## 4. Bảng callback và cách chuyển tiếp

| Sự kiện | Loại | Callback khi override | Cách chuyển tiếp thông thường |
| --- | --- | --- | --- |
| Channel được đăng ký | Inbound | `channelRegistered(ctx)` | `ctx.fireChannelRegistered()` |
| Channel active | Inbound | `channelActive(ctx)` | `ctx.fireChannelActive()` |
| Đọc được message | Inbound | `channelRead(ctx, msg)` | `ctx.fireChannelRead(msg)` |
| Kết thúc một đợt đọc | Inbound | `channelReadComplete(ctx)` | `ctx.fireChannelReadComplete()` |
| Trạng thái writable đổi | Inbound | `channelWritabilityChanged(ctx)` | `ctx.fireChannelWritabilityChanged()` |
| User event, idle, protocol event | Inbound | `userEventTriggered(ctx, event)` | `ctx.fireUserEventTriggered(event)` |
| Exception lan truyền | Inbound | `exceptionCaught(ctx, cause)` | `ctx.fireExceptionCaught(cause)` hoặc xử lý/đóng |
| Yêu cầu đọc thêm | Outbound | `read(ctx)` | `ctx.read()` |
| Ghi message | Outbound | `write(ctx, msg, promise)` | `ctx.write(msg, promise)` |
| Đẩy các write chờ | Outbound | `flush(ctx)` | `ctx.flush()` |
| Yêu cầu đóng Channel | Outbound | `close(ctx, promise)` | `ctx.close(promise)` |

`ChannelDuplexHandler` còn có các callback outbound như `bind`, `connect`, `disconnect` và `deregister`. Mỗi callback có hợp đồng riêng; hãy dùng **đúng phương thức ctx tương ứng**, truyền đúng tham số và promise.

Bạn có thể gọi `super.channelRead(...)` hay `super.write(...)` khi không thay đổi hành vi, vì triển khai mặc định của adapter chuyển tiếp. Nhưng khi tự override để chặn, log hoặc sửa message, nên viết rõ hành động forward/consume để người review thấy rõ ownership.

### 4.1. Cặp callback dễ bị hiểu sai

- `channelRead` **không** mang nghĩa “đã có một request hoàn chỉnh”. Với TCP, handler thô có thể nhận nửa frame. `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` nên đứng trước business handler.
- `channelReadComplete` chỉ cho biết **một đợt đọc I/O** đã kết thúc. Nó không phải TCP EOF, không phải cuối response và không phải sự kiện “client hoàn tất nghiệp vụ”.
- `channelWritabilityChanged` báo trạng thái khả năng ghi của Channel thay đổi, thường do outbound buffer watermarks. Nó không xác nhận một message đã được đối tác đọc.
- `write` và `flush` là hai outbound events khác nhau: gọi `write` không tự động yêu cầu flush, còn `writeAndFlush` yêu cầu cả hai.

## 5. Mẫu ChannelInboundHandlerAdapter: audit inbound an toàn

Một inbound audit handler nên **đọc thông tin cần thiết** rồi chuyển tiếp message mà không phá thay đổi reader index hoặc tự release buffer đã forward.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class InboundAuditHandler extends ChannelInboundHandlerAdapter {
    // State thuộc một Channel; tạo instance mới trong initChannel().
    private long messages;
    private long readCycles;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Chỉ nên log tối thiểu; log đồng bộ lớn sẽ chặn EventLoop.
        System.out.println("active: " + ctx.channel().id().asShortText());
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        messages++;
        // Audit không tiêu thụ message và không thay đổi nội dung.
        ctx.fireChannelRead(msg); // Bàn giao ownership cho handler sau.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        readCycles++;
        ctx.fireChannelReadComplete();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        System.out.printf("inactive %s, messages=%d, readCycles=%d%n",
            ctx.channel().id().asShortText(), messages, readCycles);
        ctx.fireChannelInactive();
    }
}
~~~

Ví dụ này dùng `System.out` cho dễ quan sát, **không phải mẫu logging production**. Ghi console đồng bộ có thể giữ EventLoop lâu; dùng logger có sampling, không log payload nhạy cảm và đo impact của observability.

**Điểm quan trọng:** Nếu bạn đặt audit **trước decoder**, biến `messages` đếm các `ByteBuf` thô; đặt **sau decoder**, biến đó có thể đếm `String` hoặc request object. Khi gắn tên metric, hãy đặt đúng “`rawChunks`”, “`frames`”, “`requests`” thay vì gọi chung là “packets”.

### 5.1. Quan sát ByteBuf mà không phá reader index

Nếu chỉ cần số byte đang đọc được:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof ByteBuf) {
        ByteBuf buf = (ByteBuf) msg;
        int readable = buf.readableBytes(); // Không đổi readerIndex.
        recordInboundBytes(readable);       // Phải cực nhanh, không block.
    }
    ctx.fireChannelRead(msg);
}
~~~

`recordInboundBytes` là hàm metric do ứng dụng triển khai. Không gọi `buf.readBytes(...)` chỉ để “xem nội dung” nếu bạn không muốn decoder sau bị thay đổi `readerIndex`. Nếu cần snapshot, dùng phương thức truy cập không làm thay đổi readerIndex với giới hạn và chính sách bảo mật phù hợp.

## 6. Mẫu ChannelDuplexHandler: đo inbound và outbound

Một duplex handler có thể thấy `ByteBuf` đọc vào và `ByteBuf` được ghi ra, **nếu đặt đúng vị trí**. Trong ví dụ bên dưới, handler được đặt gần HEAD, trước `LineBasedFrameDecoder` và `StringEncoder`. Vì inbound đi từ HEAD đến TAIL và outbound đi ngược, vị trí ấy cho phép đo byte trong pipeline trước/sau codec.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

final class WireMetricsHandler extends ChannelDuplexHandler {
    private long inboundBytes;
    private long outboundBytes;
    private long inboundEvents;
    private long outboundWrites;
    private long flushEvents;
    private long readCompleteEvents;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        inboundEvents++;
        if (msg instanceof ByteBuf) {
            inboundBytes += ((ByteBuf) msg).readableBytes();
        }
        ctx.fireChannelRead(msg); // Không release message đã forward.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx)
            throws Exception {
        readCompleteEvents++;
        ctx.fireChannelReadComplete();
    }

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) throws Exception {
        outboundWrites++;
        if (msg instanceof ByteBuf) {
            outboundBytes += ((ByteBuf) msg).readableBytes();
        }

        // Bảo toàn message và đúng promise do caller cung cấp.
        ctx.write(msg, promise);
    }

    @Override
    public void flush(ChannelHandlerContext ctx) throws Exception {
        flushEvents++;
        ctx.flush(); // Không nuốt flush, nếu không write có thể bị giữ.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        System.out.printf(
            "channel=%s in=%dB out=%dB inEvents=%d writes=%d "
                + "flushes=%d readComplete=%d%n",
            ctx.channel().id().asShortText(),
            inboundBytes, outboundBytes, inboundEvents, outboundWrites,
            flushEvents, readCompleteEvents
        );
        ctx.fireChannelInactive();
    }
}
~~~

Lưu ý giới hạn đo:

- `inboundBytes` đo **ByteBuf đi qua vị trí này**; nếu transport/handler trước có giải mã hoặc biến đổi, đó không còn là wire bytes theo nghĩa đen.
- `outboundBytes` là lượng byte *được yêu cầu ghi đi qua handler*, **không phải** số byte hệ điều hành xác nhận đã gửi hay số byte client đã nhận.
- `outboundWrites` khác `flushEvents`. Nhiều `write` có thể gom trong một `flush`; một lệnh `writeAndFlush` đi qua cả hai event.
- `readCompleteEvents` không phải số request TCP. Một read cycle có thể không tạo business message hoặc tạo nhiều message.
- Nếu có `SslHandler`, vị trí đặt metrics quyết định bạn đang đo **plaintext** hay **ciphertext**.
- Counter kiểu `long` có thể overflow nếu Channel sống rất lâu; hệ thống quan sát thực tế cần chọn metric và kiểu cộng phù hợp.

### 6.1. Vì sao write cần ChannelPromise?

Trong `ChannelDuplexHandler.write(ctx, msg, promise)`, `promise` đại diện cho khả năng báo **hoàn tất hoặc thất bại** của thao tác ghi bất đồng bộ. Nếu bạn chỉ ghi log rồi bỏ qua lời gọi `ctx.write(msg, promise)`, promise có thể **không bao giờ hoàn tất** và message reference-counted có thể bị rò rỉ.

Mẫu đúng khi không cần biến đổi:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    ctx.write(msg, promise);
}
~~~

Mẫu **sai**:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    // Sai: bỏ message, không release, không complete promise.
    return;
}
~~~

Nếu handler chủ động **từ chối** một outbound message (ví dụ sai protocol), nó phải hoàn tất đường xử lý bị chặn:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    if (!isAllowedOutbound(msg)) {
        ReferenceCountUtil.release(msg); // Bên từ chối vẫn đang sở hữu msg.
        promise.tryFailure(
            new IllegalArgumentException("Outbound message rejected"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`isAllowedOutbound` là hàm policy do ứng dụng định nghĩa. Cần import `io.netty.util.ReferenceCountUtil`. Trong production, đừng tiết lộ nội dung nhạy cảm qua lỗi hoặc cố tình chặn mà không có cách báo thất bại; nếu sửa đổi message, phải quản lý ownership của **cả message gốc và message thay thế**.

**Quan trọng:** `write` thành công ở Netty **không đồng nghĩa remote application đã xử lý nghiệp vụ**. Nếu hệ thống cần đảm bảo đó, giao thức phải có ACK/response và correlation ID ở tầng ứng dụng.

### 6.2. Vì sao flush cũng cần chuyển tiếp?

`write` thường chỉ đưa message vào outbound path, còn `flush` thúc đẩy các write đã chờ. Một duplex handler override `flush(...)` mà không gọi `ctx.flush()` có thể làm các kết nối trông như **đã xử lý request nhưng client không nhận phản hồi**.

~~~java
@Override
public void flush(ChannelHandlerContext ctx) {
    recordFlushEvent(); // Metric nhẹ, không block.
    ctx.flush();
}
~~~

Gom nhiều `write` rồi flush một lần có thể hiệu quả cho một số workload, nhưng phải có điểm flush chắc chắn. `channelReadComplete` là một chỗ thường dùng để flush phản hồi đã tạo trong một đợt đọc; các phản hồi từ callback async hoàn tất **sau readComplete** cần flush riêng. Không dùng vòng bận hoặc `Thread.sleep()` để chờ socket writable.

## 7. Ví dụ hoàn chỉnh: TCP echo có hai loại handler

Ví dụ server dưới đây tạo một pipeline riêng cho mỗi TCP connection:

~~~text
HEAD
  -> WireMetricsHandler         [ChannelDuplexHandler]
  -> LineBasedFrameDecoder      [inbound]
  -> StringDecoder              [inbound]
  -> StringEncoder              [outbound]
  -> InboundAuditHandler        [ChannelInboundHandlerAdapter]
  -> EchoHandler                [SimpleChannelInboundHandler<String>]
TAIL
~~~

**Đường inbound:** TCP bytes → `WireMetricsHandler.channelRead(ByteBuf)` → frame decoder → String decoder → audit → business handler.

**Đường outbound từ EchoHandler:** `ctx.writeAndFlush(String)` → `StringEncoder` → `WireMetricsHandler.write(ByteBuf)` và `flush()` → socket.

### 7.1. Java server

Để đoạn này chạy độc lập với ví dụ code của từng handler trước đó, lớp dưới đây chứa phiên bản rút gọn của cả hai handler và business handler.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class InboundDuplexEchoServer {

    static final class WireMeter extends ChannelDuplexHandler {
        long bytesRead;
        long bytesWritten;
        int writes;
        int flushes;
        int readCompletes;

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof ByteBuf) {
                bytesRead += ((ByteBuf) msg).readableBytes();
            }
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            readCompletes++;
            ctx.fireChannelReadComplete();
        }

        @Override
        public void write(ChannelHandlerContext ctx,
                Object msg, ChannelPromise promise) {
            writes++;
            if (msg instanceof ByteBuf) {
                bytesWritten += ((ByteBuf) msg).readableBytes();
            }
            ctx.write(msg, promise);
        }

        @Override
        public void flush(ChannelHandlerContext ctx) {
            flushes++;
            ctx.flush();
        }
    }

    static final class InboundAudit extends ChannelInboundHandlerAdapter {
        int decodedMessages;

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            // Đặt sau StringDecoder: msg thường là String hoàn chỉnh.
            decodedMessages++;
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.printf("channel=%s messages=%d%n",
                ctx.channel().id().asShortText(), decodedMessages);
            ctx.fireChannelInactive();
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("echo:" + line + "\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Demo only. Production cần phân loại lỗi/log an toàn.
            cause.printStackTrace();
            ctx.close();
        }
    }

    static void installHandlers(Channel ch) {
        ch.pipeline()
            .addLast("wireMeter", new WireMeter())
            .addLast("frame", new LineBasedFrameDecoder(1024))
            .addLast("textDecoder",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("textEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("audit", new InboundAudit())
            .addLast("business", new EchoHandler());
    }

    public static void main(String[] args)
            throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installHandlers(ch);
                    }
                });

            Channel listening = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel();

            System.out.println("Echo server on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.2. Cách thử và đọc trạng thái

Chạy trong project Java có Netty 4.x tương thích. Dùng TCP client dòng hoặc netcat nếu môi trường có sẵn:

~~~text
nc 127.0.0.1 9000
HELLO
echo:HELLO
WORLD
echo:WORLD
~~~

Đây là phiên CLI **minh họa**, không phải output đã được kiểm thử trực tiếp ở đây. Khi client gửi `HELLO\n`, `LineBasedFrameDecoder` phát một frame và `StringDecoder` chuyển thành String `HELLO`; audit đếm một message. `EchoHandler` ghi String `echo:HELLO\n`; `StringEncoder` tạo ByteBuf rồi `WireMeter` mới thấy outbound bytes.

Nếu client gửi `HE` rồi sau đó mới gửi `LLO\n`, `WireMeter` có thể ghi nhận **nhiều đợt nhận ByteBuf** nhưng `InboundAudit` chỉ nhận một String hoàn chỉnh. Nếu client gửi hai dòng trong cùng một lần đọc, audit có thể nhận hai String. **Số lần raw read không đồng nhất số request TCP.**

## 8. ctx.write và channel.write: handler có thể bị bỏ qua

Giả sử pipeline thứ tự:

~~~text
HEAD -> WireMeter -> StringEncoder -> Business -> OutboundAudit -> TAIL
~~~

Khi Business handler gọi:

~~~java
ctx.writeAndFlush("HELLO\n");
~~~

Sự kiện outbound bắt đầu **tại context của Business** và đi về HEAD. `OutboundAudit` nằm sau Business về phía TAIL nên **không được gọi** trong đường này.

Nếu gọi từ bên ngoài qua:

~~~java
channel.writeAndFlush("HELLO\n");
~~~

Outbound bắt đầu từ **TAIL**, có thể đi qua `OutboundAudit` trước khi đến `StringEncoder` và `WireMeter`.

Hệ quả thực tế: nếu cần audit mọi outbound write, hạn mức hoặc một bước encode bắt buộc, không được đặt handler ở vị trí có thể bị bỏ qua bởi những callsite quan trọng. Hãy kiểm tra **điểm phát write** khi review pipeline, chứ không chỉ đọc thứ tự `addLast(...)`.

## 9. ByteBuf và reference counting

`ChannelInboundHandlerAdapter` và `ChannelDuplexHandler` **không tự động release** message trong `channelRead`. Một `ByteBuf` reference-counted hoặc `DatagramPacket` cần ownership rõ ràng.

| Cách xử lý | Trách nhiệm |
| --- | --- |
| Quan sát rồi forward bằng `ctx.fireChannelRead(msg)` | Chuyển ownership tới handler sau; **không release** message đã giao |
| Tiêu thụ message trong adapter và không forward | Release đúng tham chiếu trong nhánh thành công/lỗi |
| Echo `ByteBuf` trong `SimpleChannelInboundHandler<ByteBuf>` | Thường cần `retain()` trước khi giao buffer cho outbound vì handler mặc định auto-release inbound |
| Chặn outbound write trong duplex handler | Nếu không chuyển tiếp, phải giải phóng message do mình giữ và hoàn tất/fail promise |
| Biến đổi outbound ByteBuf | Quản lý cả buffer đầu vào và buffer đầu ra theo hợp đồng ownership, kể cả khi exception |
| Chuyển ByteBuf sang task async | Copy có giới hạn hoặc retain/release và shutdown/cancellation rõ ràng |

### 9.1. Hai lỗi nguy hiểm

Sai thứ nhất: forward rồi release cùng tham chiếu:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // SAI: đã chuyển ownership.
}
~~~

Sai thứ hai: lấy buffer từ `SimpleChannelInboundHandler<ByteBuf>` đưa vào `ctx.writeAndFlush(msg)` mà không retain; handler mặc định giải phóng inbound sau `channelRead0`, khiến outbound có thể dùng đối tượng đã release.

Mẫu echo đúng khi callback auto-release:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain());
}
~~~

Một quyền sở hữu mới được tạo bởi `retain()` được giao cho outbound pipeline. Nếu write bị chặn bởi custom outbound handler, handler chặn phải giải phóng message theo đúng ownership; không được chỉ trả về mà để promise treo.

### 9.2. Đừng giữ ByteBuf quá hạn callback

Khi handler gửi ByteBuf sang thread khác, việc callback trở về không giữ buffer sống lâu. Nếu một handler auto-release, task dùng lại `msg` sau đó có nguy cơ truy cập vùng nhớ đã giải phóng. Với payload nhỏ và có giới hạn frame, sao chép byte vào mảng mới trước khi offload thường dễ kiểm soát hơn. Với payload lớn, cân nhắc giữ reference và quy trình release trong mọi nhánh hoàn thành, timeout, bị hủy hoặc Channel đóng.

## 10. Handler có trạng thái, @Sharable và tính tuần tự

Một `ChannelPipeline` thuộc **mỗi Channel**. Một `ChannelHandler` instance có thể gắn ở nhiều pipeline **chỉ nếu thực sự được thiết kế để chia sẻ an toàn**.

| Trường hợp | Nên làm |
| --- | --- |
| Handler giữ `messagesSeen`, `inboundBytes` hoặc trạng thái phiên trong field | **Tạo instance riêng cho từng Channel** trong `ChannelInitializer` |
| Handler không giữ trạng thái theo Channel và an toàn khi gọi đồng thời | Có thể dùng `@ChannelHandler.Sharable` nếu thỏa hợp đồng |
| Handler dùng đối tượng state chung giữa nhiều Channel | Phân tách theo Channel hoặc đồng bộ hóa/thiết kế concurrent đúng |
| Handler gắn `EventExecutorGroup` riêng | Xem xét quyền sở hữu trạng thái và thứ tự callback theo executor |
| Decoder có cumulation hoặc protocol session state | Thường không dùng chung instance giữa Channel |

**Không** đánh dấu `@Sharable` cho `WireMetricsHandler` ở ví dụ vì các counter nằm trong field của instance. Nếu dùng chung instance mà không thiết kế per-Channel state, số liệu sẽ trộn giữa các kết nối, ngoài ra callbacks có thể chạy đồng thời từ nhiều EventLoop.

Netty thường gán một Channel vào một EventLoop; callback I/O của Channel đó được điều phối tuần tự trong ngữ cảnh tương ứng khi không có executor đặc biệt. Tuy nhiên, **điều này không có nghĩa một handler được share giữa nhiều Channel sẽ không bao giờ bị gọi đồng thời**: các Channel có thể thuộc các EventLoop khác nhau.

## 11. ChannelWritabilityChanged và backpressure

Một handler **chỉ inbound** vẫn có thể nhận `channelWritabilityChanged`:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Ví dụ: phát tín hiệu pause/resume producer bên ngoài.
    onWritableChanged(ctx.channel(), writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

`onWritableChanged` là logic của ứng dụng, cần gọn và không chặn. `Channel.isWritable()` chịu ảnh hưởng trạng thái hàng đợi outbound và `WriteBufferWaterMark`. Trạng thái này **không thay thế** chính sách giới hạn hàng đợi ứng dụng, cũng không cam kết client đã nhận xong.

Một chính sách backpressure thực tế cần:

1. Giới hạn số request in-flight và hàng đợi producer/outbound.
2. Khi Channel không writable, ngừng hoặc giảm tốc nguồn sinh phản hồi.
3. Khi writable trở lại, resume có giới hạn để không tạo burst quá tải.
4. Nếu tạm ngừng đọc inbound bằng `AUTO_READ=false`, có điều kiện bật lại bằng `read()`/config; tránh kẹt với frame TCP chưa đủ byte.
5. Không dùng vòng `while (!channel.isWritable())` hay `Thread.sleep()` trong EventLoop để chờ.

### 11.1. Duplex handler có thể chặn read, nhưng phải cẩn thận

`ChannelDuplexHandler` cho phép override `read(ctx)`. Đây là **outbound event yêu cầu đọc**, không phải callback nhận dữ liệu `channelRead(ctx, msg)`.

~~~java
@Override
public void read(ChannelHandlerContext ctx) {
    // Có thể quan sát hoặc áp chính sách đọc.
    ctx.read(); // Mẫu pass-through: vẫn cho yêu cầu đọc tới transport.
}
~~~

Nếu bỏ qua `ctx.read()` mà không có cơ chế resume rõ ràng, Channel có thể không tiếp tục đọc như mong đợi. Điều này đặc biệt nhạy cảm khi cấu hình manual read. Muốn điều tiết inbound, thường nên dùng `AUTO_READ` cùng policy và test hơn là chặn `read` tùy tiện mà không kiểm soát trạng thái.

## 12. TLS và UDP thay đổi message handler nhìn thấy

### 12.1. TLS

Khi TCP dùng TLS, `SslHandler` đứng gần HEAD để giải mã ciphertext inbound và mã hóa plaintext outbound:

~~~text
Inbound:
socket -> SslHandler -> (ByteBuf plaintext) -> FrameDecoder
       -> MessageDecoder -> Business

Outbound:
Business -> Encoder -> FrameEncoder -> SslHandler -> socket
~~~

Nếu `WireMetricsHandler` đặt **trước `SslHandler`** theo inbound HEAD → TAIL, nó có thể quan sát byte ciphertext trên inbound; outbound từ business đi về HEAD qua `SslHandler` rồi mới tới metrics handler để đo byte ciphertext. Nếu đặt **sau `SslHandler`** và trước codec ứng dụng, nó quan sát byte plaintext phù hợp với vị trí.

`channelActive` của TCP không đồng nghĩa TLS handshake đã hoàn tất; dùng `SslHandler.handshakeFuture()` hoặc sự kiện phù hợp. Audit/metrics handler cũng không được log khóa, token hay nội dung bí mật.

### 12.2. UDP

`NioDatagramChannel` có thể phát `DatagramPacket`, không phải `ByteBuf` TCP thuần. `DatagramPacket` chứa `content()` và sender/recipient, là reference-counted holder.

Một duplex metrics handler chỉ đếm `msg instanceof ByteBuf` **sẽ bỏ qua byte payload** của `DatagramPacket`. Với UDP, có thể kiểm tra `msg instanceof DatagramPacket` rồi lấy `packet.content().readableBytes()`, không tự release khi còn forward packet. Không sao chép quy tắc “TCP stream framing” sang UDP một cách máy móc, vì mỗi datagram đã có ranh giới riêng.

## 13. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` tạo pipeline giả lập không cần mở socket thật, rất phù hợp để kiểm tra `ChannelInboundHandlerAdapter` và `ChannelDuplexHandler`. Ta xác minh:

- Dữ liệu TCP bị chia qua hai lần `writeInbound`, nhưng business handler chỉ nhận một `String` đầy đủ.
- Inbound audit quan sát đúng một message sau framing.
- Duplex handler ghi nhận raw inbound bytes và outbound bytes sau `StringEncoder`.
- `write/flush` được forward đúng nên outbound có một `ByteBuf` hợp lệ.
- ByteBuf do test lấy ra phải được release.
- Hai Channel có handler instance và trạng thái riêng.

### 13.1. JUnit 5 test với pipeline của server

Giả sử class `InboundDuplexEchoServer` ở mục 7 nằm trong cùng package với test và phương thức `installHandlers(Channel)` có thể được gọi. Dùng field package-private như trong ví dụ để quan sát bộ đếm.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class HandlerDesignTest {
    private static EmbeddedChannel newChannel() {
        return new EmbeddedChannel(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel ch) {
                InboundDuplexEchoServer.installHandlers(ch);
            }
        });
    }

    private static ByteBuf bytes(String data) {
        return Unpooled.copiedBuffer(
            data, StandardCharsets.UTF_8);
    }

    @Test
    void duplexSeesWireBytesAuditSeesDecodedMessage() {
        EmbeddedChannel ch = newChannel();
        try {
            InboundDuplexEchoServer.WireMeter meter =
                ch.pipeline().get(InboundDuplexEchoServer.WireMeter.class);
            InboundDuplexEchoServer.InboundAudit audit =
                ch.pipeline().get(InboundDuplexEchoServer.InboundAudit.class);

            assertNotNull(meter);
            assertNotNull(audit);

            assertFalse(ch.writeInbound(bytes("HE")));
            assertEquals(2L, meter.bytesRead);
            assertEquals(0, audit.decodedMessages);
            assertNull(ch.readOutbound());

            assertFalse(ch.writeInbound(bytes("LLO\n")));
            assertEquals(6L, meter.bytesRead);
            assertEquals(1, audit.decodedMessages);

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("echo:HELLO\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }

            assertEquals(11L, meter.bytesWritten);
            assertEquals(1, meter.writes);
            assertTrue(meter.flushes >= 1);
            assertEquals(2, meter.readCompletes);
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void perChannelCountersAreIndependent() {
        EmbeddedChannel a = newChannel();
        EmbeddedChannel b = newChannel();

        try {
            assertFalse(a.writeInbound(bytes("A\n")));
            assertFalse(b.writeInbound(bytes("BC\n")));

            InboundDuplexEchoServer.WireMeter aMeter =
                a.pipeline().get(InboundDuplexEchoServer.WireMeter.class);
            InboundDuplexEchoServer.WireMeter bMeter =
                b.pipeline().get(InboundDuplexEchoServer.WireMeter.class);

            assertNotSame(aMeter, bMeter);
            assertEquals(2L, aMeter.bytesRead);
            assertEquals(3L, bMeter.bytesRead);

            ByteBuf aResponse = a.readOutbound();
            ByteBuf bResponse = b.readOutbound();
            assertNotNull(aResponse);
            assertNotNull(bResponse);
            try {
                assertEquals("echo:A\n",
                    aResponse.toString(StandardCharsets.UTF_8));
                assertEquals("echo:BC\n",
                    bResponse.toString(StandardCharsets.UTF_8));
            } finally {
                aResponse.release();
                bResponse.release();
            }
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
~~~

**Vì sao `writeInbound` trả `false` trong những test này?** Vì inbound messages được business handler tiêu thụ; chúng không còn nằm trong inbound queue của EmbeddedChannel. Kết quả `false` **không** nói rằng outbound không xuất hiện. Phải đọc `readOutbound()` riêng để xác minh phản hồi.

**Phân biệt với transport thật:** `EmbeddedChannel` kiểm tra propagation, framing, outbound encoding và ownership, nhưng không chứng minh boss/worker được gán thế nào, kernel chia byte TCP ra sao hoặc socket thật có throughput bao nhiêu. Những điều đó cần integration/performance test với socket và workload thực.

### 13.2. Test để phát hiện quên ctx.write hoặc ctx.flush

Hãy cố tình sửa `WireMeter.write(...)` để chỉ tăng counter mà **không** gọi `ctx.write(msg, promise)`. Kỳ vọng test `readOutbound()` thất bại vì không có phản hồi, và message/promise có thể bị bỏ rơi. Khôi phục `ctx.write` rồi cố tình bỏ `ctx.flush()` trong `flush(...)`, quan sát phản hồi chưa được đẩy ra đúng thời điểm.

Không giữ hai lỗi đó trong code sau thử nghiệm; bổ sung regression test để bảo đảm handler luôn forward outbound hoặc **chủ động** xử lý promise và ownership khi từ chối.

## 14. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách giải quyết |
| --- | --- | --- |
| Handler audit không nhận message | Đặt sai chiều/vị trí hoặc handler trước không `fireChannelRead` | Kiểm tra inbound traversal và forwarding |
| Business không nhận request đầy đủ | Trực tiếp nhận ByteBuf TCP thô, thiếu framing | Đặt frame decoder trước business handler |
| `writeAndFlush` được gọi nhưng không có phản hồi | Duplex `write` hoặc `flush` bị override rồi nuốt event | Gọi `ctx.write(msg,promise)` và `ctx.flush()` |
| Future ghi không hoàn tất | Handler chặn write nhưng không complete/fail promise | Forward đúng promise hoặc fail rõ ràng |
| `IllegalReferenceCountException` | Forward rồi release hoặc dùng ByteBuf sau auto-release | Kiểm soát quyền sở hữu, retain/release |
| Đo outbound bytes luôn bằng 0 | Duplex đặt trước/sau encoder sai kỳ vọng hoặc msg không là ByteBuf | Kiểm tra kiểu msg, thứ tự outbound và vị trí đo |
| Metrics giữa client bị trộn | Một handler có field state gắn nhiều Channel | Tạo instance riêng hoặc per-Channel state an toàn |
| Client khác bị chậm khi audit chạy | Log/blocking I/O trong callback EventLoop | Logging có giới hạn, metric non-blocking, offload khi cần |
| Thay handler không làm callback đến | Vị trí ctx.write/fireChannelRead làm handler bị bỏ qua | Vẽ đường đi event từ HEAD/TAIL hoặc từ ctx cụ thể |
| UDP metrics bỏ sót payload | Chỉ đếm `ByteBuf`, quên `DatagramPacket.content()` | Dùng xử lý theo đúng message type |
| Tắt auto read rồi kẹt | Duplex override `read` mà không forward/resume | Thiết kế rõ policy `read()`/backpressure |
| Đã write success nhưng đối tác nói chưa xử lý | Nhầm transport completion với ACK nghiệp vụ | Thêm application ACK, deadline và correlation ID |

## 15. Bài thực hành

**Bài A — Chọn lớp cha.** Một handler chỉ cần đếm số request inbound và ghi nhận `channelInactive`. Bạn chọn lớp nào? Nếu bổ sung yêu cầu đo số lần `write` và `flush`, lựa chọn cần thay đổi ra sao? Vì sao chỉ quan sát `channelWritabilityChanged` chưa buộc phải chuyển sang Duplex?

**Bài B — Vẽ hai chiều.** Với pipeline `WireMeter → FrameDecoder → StringDecoder → StringEncoder → Audit → Business`, hãy ghi từng kiểu message khi event đi inbound và outbound. Chỉ ra handler nào bị bỏ qua ở từng chiều.

**Bài C — Bẫy context.** Thêm một outbound audit handler **sau** business. Gọi `ctx.writeAndFlush` trong business và so sánh với `channel.writeAndFlush` từ bên ngoài. Audit có quan sát được tất cả write không? Điều chỉnh thứ tự handler để không bị bỏ qua.

**Bài D — Thực hành promise.** Tạo duplex handler từ chối outbound message có kiểu sai. Hãy viết nhánh từ chối sao cho message reference-counted được release, `ChannelPromise` thất bại và không treo vô hạn. Viết `EmbeddedChannel` test xác minh future là failure.

**Bài E — Per-Channel state.** Viết duplex handler lưu số byte inbound/outbound của riêng mỗi kết nối; mở hai `EmbeddedChannel`, đẩy payload khác kích thước rồi chứng minh counters tách biệt.

**Bài F — Backpressure.** Thêm `channelWritabilityChanged` vào inbound handler. Thiết kế một bounded producer queue có thể pause/resume; xác định lúc nào gọi `read()` nếu dùng manual read và khi nào nên từ chối request thay vì enqueue tiếp.

**Bài G — TLS và UDP.** Vẽ lại vị trí metrics handler khi có `SslHandler`. Muốn đo plaintext byte, đặt metrics ở phía nào so với TLS? Với UDP, thay `ByteBuf` bằng loại message nào, và cần lấy payload ở đâu?

## 16. Checklist review handler

- [ ] Chọn `ChannelInboundHandlerAdapter` nếu chỉ cần inbound, `ChannelDuplexHandler` khi cần outbound.
- [ ] Biết mọi event callback đang nhận/chuyển tiếp theo chiều nào.
- [ ] Nếu không tiêu thụ message, `ctx.fireChannelRead(msg)` được gọi đúng và không double-release.
- [ ] Nếu override `channelReadComplete`, `channelWritabilityChanged`, lifecycle event, đã forward khi cần.
- [ ] Duplex `write` truyền đúng `ChannelPromise` hoặc fail promise khi chặn; không làm rò rỉ message.
- [ ] Duplex `flush` có đường forward; message được flush đúng thời điểm.
- [ ] Không giả định `ChannelFuture` write success bằng application ACK.
- [ ] `ByteBuf`/`DatagramPacket` ownership rõ, kể cả chuyển qua async executor.
- [ ] Không share handler có mutable per-Channel fields; `@Sharable` chỉ dùng khi an toàn.
- [ ] Không dùng synchronous DB/HTTP/logging hay `Thread.sleep` trên EventLoop.
- [ ] Có framing trước business handler trên TCP stream.
- [ ] Metrics và audit xem xét vị trí tương đối với codec và `SslHandler`.
- [ ] Có backpressure, bounded queues và chính sách pause/resume rõ.
- [ ] Dùng `EmbeddedChannel` test propagation, byte counts, outbound và cleanup.
- [ ] Có integration test khi cần kiểm chứng TLS, UDP hoặc phân bố Channel theo EventLoop.

## 17. Tài liệu tham khảo

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — Channel, pipeline, handler và EventLoop.
- [`ChannelInboundHandlerAdapter` API](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html) — các inbound callbacks và default forwarding.
- [`ChannelDuplexHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html) — inbound và outbound callbacks trong một handler.
- [`ChannelOutboundHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundHandler.html) — write, flush, read, connect, close và promise.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — propagation từ context hiện tại.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — chiều inbound/outbound, thứ tự handler.
- [`ChannelPromise` API](https://netty.io/4.1/api/io/netty/channel/ChannelPromise.html) — hợp đồng completion của outbound I/O.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit test handler và pipeline.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — quản lý `ByteBuf`/reference counting.

*Giới hạn áp dụng:* Bài và ví dụ dùng API thuộc dòng Netty 4.x. Số event, batching, thread scheduling và ý nghĩa trạng thái writable có thể phụ thuộc phiên bản/transport/cấu hình. Các kiểm thử minh họa logic và cần được chạy cùng vòng kiểm thử dự án; kiểm tra Content QA chuyên sâu thuộc bước tiếp theo của quy trình.
