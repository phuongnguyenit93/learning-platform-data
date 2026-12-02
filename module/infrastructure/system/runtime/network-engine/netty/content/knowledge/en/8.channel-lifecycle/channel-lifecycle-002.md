# Trạng thái open, registered, active và writable

Trong chương **Channel và vòng đời** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, `Channel` đại diện cho một kênh I/O bất đồng bộ: kết nối TCP, socket lắng nghe TCP hoặc endpoint UDP. Để viết client/server đúng, cần phân biệt bốn phép kiểm tra quan trọng: `isOpen()`, `isRegistered()`, `isActive()` và `isWritable()`. Chúng trả lời **bốn câu hỏi khác nhau** và không thể thay thế cho nhau.

Một kết nối đang mở chưa chắc đã đăng ký với EventLoop; đã đăng ký chưa chắc đã kết nối thành công; đang active chưa chắc ghi thêm dữ liệu ngay là an toàn về bộ đệm. Đặc biệt, **`isWritable()` phản ánh trạng thái khả năng tiếp nhận dữ liệu outbound theo cơ chế Netty**, không phải cam kết peer đang đọc nhanh, socket có thể gửi ngay hay toàn bộ dữ liệu đã đến đích.

Mục tiêu của bài là nắm cách các trạng thái thay đổi trong vòng đời Channel, đọc callback tương ứng, xử lý kết quả bất đồng bộ bằng `ChannelFuture`, thiết kế backpressure hợp lý và kiểm thử đúng tầng. Kiến thức này liên kết trực tiếp với EventLoop, ChannelPipeline, codec, ByteBuf/reference counting, TCP/UDP, TLS và tránh chặn EventLoop.

## 1. Bốn trạng thái trả lời bốn câu hỏi

| API | Câu hỏi mà API trả lời | Không nên suy diễn |
| --- | --- | --- |
| `channel.isOpen()` | Channel còn ở trạng thái mở theo vòng đời của nó không? | Không chứng minh TCP đã kết nối hoặc peer còn sống |
| `channel.isRegistered()` | Channel hiện đã được đăng ký vào một `EventLoop` chưa? | Không chứng minh Channel đã active hay có dữ liệu |
| `channel.isActive()` | Channel đã active theo định nghĩa **loại Channel/transport** chưa? | Không chứng minh có request, handshake TLS hoàn tất hoặc peer đang đọc |
| `channel.isWritable()` | Channel có đang được Netty xem là có thể nhận thêm outbound data theo cơ chế writability không? | Không chứng minh không có backpressure, không có lỗi mạng, hay ghi đã tới peer |

Một cách nhớ:

- **Open** là tình trạng vòng đời của Channel.
- **Registered** là quan hệ giữa Channel với EventLoop.
- **Active** là tình trạng hoạt động I/O ở tầng Channel, với ý nghĩa phụ thuộc loại socket.
- **Writable** là tín hiệu điều tiết **ghi outbound** của Netty.

Bốn thuộc tính được lấy bằng các phương thức riêng vì chúng phản ánh các trục trạng thái khác nhau. Không tồn tại một chuỗi điều kiện bất biến “open → registered → active → writable” mà mọi Channel ở mọi thời điểm buộc phải tuân theo.

```java
Channel ch = ctx.channel();

boolean open       = ch.isOpen();
boolean registered = ch.isRegistered();
boolean active     = ch.isActive();
boolean writable   = ch.isWritable();
```

Đoạn mã trên có thể đặt trong một handler để quan sát. `ctx` là `ChannelHandlerContext` của handler, không phải global socket. Giá trị ghi nhận là **ảnh chụp ở thời điểm gọi**; trạng thái có thể thay đổi trong những bước xử lý tiếp theo.

## 2. `isOpen()` — Channel chưa bị đóng

`isOpen()` cho biết Channel vẫn còn mở theo mô hình vòng đời của Netty. Với TCP socket, một Channel mới tạo có thể **open nhưng chưa connected**. Ngược lại, sau khi close hoàn tất, Channel không còn mở và không thể được dùng như kết nối đang sống.

Ví dụ client:

```java
SocketChannel channel = new NioSocketChannel();
System.out.println(channel.isOpen());   // Thông thường true.
System.out.println(channel.isActive()); // Chưa connect: false.
```

Đây là ví dụ minh họa, không nên tạo rồi bỏ một Channel thực tế mà không đăng ký hoặc đóng. Khi dùng `Bootstrap.connect(...)`, Netty sẽ đảm nhiệm quá trình tạo/đăng ký/kết nối và phải có logic close/shutdown group phù hợp.

**Open không bảo đảm remote còn sống.** Peer có thể vừa mất mạng, quá trình phát hiện lỗi chưa hoàn tất hoặc TCP đang chờ timeout. Vì vậy, ứng dụng còn cần xử lý `channelInactive()`, `exceptionCaught()`, idle/read deadline, heartbeat hoặc xác nhận cấp ứng dụng tùy giao thức.

### 2.1. Khi đóng: `close()` và `closeFuture()`

`Channel.close()` khởi tạo thao tác đóng bất đồng bộ và trả về `ChannelFuture`. Khi cần làm việc **sau khi close hoàn thành**, dùng listener hoặc theo dõi `closeFuture()`:

```java
Channel channel = ctx.channel();

channel.close().addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("Close error: " + future.cause());
    }
});

channel.closeFuture().addListener(future -> {
    // Ghi nhận Channel đã hoàn tất việc đóng.
    System.out.println("Channel closed: " + channel.id());
});
```

Không nên gọi `sync()` hoặc `await()` bên trong EventLoop handler để chờ một thao tác cần chính EventLoop xử lý. Với ứng dụng minh họa, có thể dùng `server.closeFuture().sync()` **trên main thread**, bên ngoài callback I/O.

## 3. `isRegistered()` — Channel thuộc một EventLoop

`isRegistered()` cho biết Channel đã được đăng ký với EventLoop. Sau registration, `channel.eventLoop()` xác định EventLoop quản lý I/O và các tác vụ của Channel đó. Một EventLoop thường phục vụ **nhiều Channel**; không tạo một thread riêng cho mỗi kết nối.

```mermaid
flowchart TB
    GROUP["EventLoopGroup"] --> LOOP1["EventLoop A"]
    GROUP --> LOOP2["EventLoop B"]
    LOOP1 --> CH1["Channel 1: registered"]
    LOOP1 --> CH2["Channel 2: registered"]
    LOOP2 --> CH3["Channel 3: registered"]
    CH1 --> PIPE1["Pipeline 1"]
    CH2 --> PIPE2["Pipeline 2"]
    CH3 --> PIPE3["Pipeline 3"]
```

Khi một Channel đăng ký thành công, Netty phát sinh sự kiện inbound `channelRegistered(...)`. Khi nó bị hủy đăng ký, `channelUnregistered(...)` có thể xuất hiện. Hai callback này nói về **registration**, không nói trực tiếp về TCP connect/disconnect.

Một Channel **đã đăng ký nhưng chưa active** là tình huống bình thường, ví dụ client đang trong quá trình connect hoặc socket được đăng ký trước khi bind. Ngoài ra, một child TCP Channel đã được hệ điều hành accept có thể biểu thị active về mặt socket trước khi giai đoạn đăng ký vào worker EventLoop hoàn tất. Vì thế không được coi registered và active là hai cờ luôn bằng nhau.

### 3.1. Không lấy EventLoop của Channel chưa đăng ký một cách mù quáng

`channel.eventLoop()` chỉ nên được dùng khi Channel đã có EventLoop hợp lệ. Trong code xây dựng bootstrap hoặc tạo Channel thủ công, có thể chưa hoàn thành registration. Thông thường cấu hình trong `ChannelInitializer` và các callback pipeline phù hợp sẽ cho ngữ cảnh EventLoop; kiểm tra vòng đời trước khi truy cập dữ liệu gắn với executor.

```java
@Override
public void channelRegistered(ChannelHandlerContext ctx) {
    System.out.println("Registered on: "
        + ctx.channel().eventLoop());
    ctx.fireChannelRegistered();
}
```

Nếu handler tự xử lý sự kiện, hãy chuyển tiếp bằng `ctx.fireChannelRegistered()` khi pipeline phía sau còn cần nhận sự kiện. Nuốt sự kiện vòng đời có thể làm những handler khác không thấy callback dự kiến.

### 3.2. Registered không đồng nghĩa chỉ có một luồng truy cập Channel

Callback của pipeline mặc định thường chạy trên EventLoop đã đăng ký, nhưng code ứng dụng có thể gọi `channel.writeAndFlush(...)` từ thread khác. Hơn nữa, một handler được gán `DefaultEventExecutorGroup` có thể xử lý callback trên executor khác `channel.eventLoop()`. Trạng thái mutable do ứng dụng sở hữu vẫn cần thread confinement hoặc đồng bộ hóa thích hợp.

## 4. `isActive()` — tình trạng hoạt động phụ thuộc loại Channel

Ý nghĩa của active phụ thuộc transport và Channel implementation:

| Loại Channel | Khi nào thường active? | Điều cần phân biệt |
| --- | --- | --- |
| **TCP client** (`NioSocketChannel`) | Kết nối TCP đã thiết lập thành công | Trước khi connect hoàn tất có thể open/registered nhưng chưa active |
| **Accepted TCP child** (`NioSocketChannel`) | Socket đã kết nối với client và còn active | Có thể active về mặt socket trước khi registration hoàn chỉnh |
| **TCP server** (`NioServerSocketChannel`) | Socket server đã bind và đang lắng nghe | Active ở đây **không có nghĩa** đã có client hay request |
| **UDP** (`NioDatagramChannel`) | Socket datagram đã bind theo định nghĩa Channel | Active **không có nghĩa** có kết nối TCP; UDP có thể nhận datagram từ nhiều sender |

Netty phát sự kiện `channelActive(...)` khi Channel chuyển sang trạng thái active theo vòng đời. `channelInactive(...)` báo Channel không còn active. **Không được coi hai sự kiện này là việc một request đến/kết thúc**: trên TCP keep-alive, một kết nối có thể xử lý nhiều request trong cùng một khoảng active.

### 4.1. TCP active không đồng nghĩa TLS handshake thành công

Với server TLS, `channelActive()` có thể đến khi socket TCP đã active trong khi TLS handshake vẫn chưa hoàn tất. Hãy theo dõi sự kiện TLS riêng (ví dụ `SslHandshakeCompletionEvent` từ `SslHandler`) trước khi cho phép các bước nghiệp vụ yêu cầu kết nối đã xác thực mật mã.

Tương tự, TCP active không chứng minh người dùng đã đăng nhập, dữ liệu ứng dụng hợp lệ hoặc peer đã đọc một byte nào. Những trạng thái đó thuộc giao thức/ứng dụng ở tầng cao hơn.

### 4.2. Tính đến half-closure

Ở TCP, một phía có thể đóng chiều gửi nhưng vẫn nhận chiều còn lại tùy cấu hình half-closure và socket. Các callback như `ChannelInputShutdownEvent` có thể tham gia khi half-closure được bật. Vì vậy, không dùng riêng `isActive()` làm trạng thái “cả hai chiều đều truyền bình thường” trong mọi giao thức. Thiết kế ứng dụng cần rõ chính sách xử lý EOF, peer shutdown, timeout và đóng hoàn toàn.

## 5. `isWritable()` — khả năng tiếp nhận outbound và backpressure

`Channel.isWritable()` là tín hiệu **writability ở cấp Netty Channel**. Trong Netty 4.x, cơ chế write buffer và các bit writability do framework/handler sử dụng có thể khiến nó chuyển từ `true` sang `false` rồi trở lại `true`. Đây là tín hiệu quan trọng để tránh đưa thêm dữ liệu vào một kết nối mà phía nhận xử lý quá chậm.

**Writability không phải là phép kiểm tra OS socket luôn sẵn sàng ghi ngay lập tức.** Một Channel có thể active mà `isWritable() == false` do outbound buffer đã quá ngưỡng; ngược lại, `isWritable() == true` không chứng minh rằng dữ liệu đã được gửi hết hay peer đã xử lý.

### 5.1. High/low watermark và độ trễ phục hồi

Đối với outbound write buffer, hai ngưỡng phổ biến:

- **High watermark:** khi lượng byte đang chờ tăng vượt ngưỡng cao, Channel có thể trở thành *unwritable*.
- **Low watermark:** khi lượng byte chờ giảm xuống dưới ngưỡng thấp, Channel có thể trở lại *writable*.
- **Khoảng giữa:** dùng hai ngưỡng khác nhau giúp tránh trạng thái writable dao động liên tục quanh một ngưỡng duy nhất.

```text
Pending outbound bytes
   ^
   |            vượt HIGH ──> isWritable() = false
   |              _________
   |             /         \
HIGH ------------+---------\-----------------
   |                        \
   |                         \   tiếp tục giảm
LOW  --------------------------+--------------
   |                            về dưới LOW
   |                      isWritable() = true
   +-----------------------------------------> thời gian
```

Đây là sơ đồ khái niệm. Giá trị byte chính xác, cách tính pending bytes, điều kiện chuyển ngưỡng và những nguyên nhân writability khác phụ thuộc implementation/configuration. Tùy cơ chế, Channel có thể chuyển trạng thái bởi cả **user-defined writability**, nên không được quy mọi `channelWritabilityChanged()` về một ngưỡng byte duy nhất.

Cấu hình ví dụ cho từng TCP child trong `ServerBootstrap`:

```java
.childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(8 * 1024, 16 * 1024))
```

`WriteBufferWaterMark` nhận `low` rồi `high`. Đây là cấu hình minh họa giúp dễ quan sát trên một môi trường thử nghiệm; **không** phải giá trị tối ưu khuyến nghị cho mọi production workload. Đơn vị đo/budget thực tế cần xét thêm độ dài message, allocator, write frequency, số kết nối và năng lực peer.

### 5.2. Callback `channelWritabilityChanged()`

Khi Netty thay đổi writability, pipeline có thể nhận inbound event:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    System.out.println("writable=" + writable);
    ctx.fireChannelWritabilityChanged();
}
```

Không dùng callback này như một “ACK” từ peer. Nó chủ yếu hữu ích để **điều chỉnh tốc độ sinh/gửi dữ liệu** trong ứng dụng.

Có thể quan sát thêm:

```java
long bytesBeforeUnwritable = channel.bytesBeforeUnwritable();
long bytesBeforeWritable   = channel.bytesBeforeWritable();
```

Hai API trả về thông tin liên quan ngưỡng writability của Channel, không phải tổng số byte đã được TCP xác nhận ở đầu bên kia. Đừng lấy chúng làm thước đo duy nhất cho tốc độ mạng hoặc lượng dữ liệu thật đã tới peer.

### 5.3. Writability và khả năng đọc là hai trục riêng

`isWritable()` nói về **outbound**; `channel.config().isAutoRead()`/`setAutoRead(...)` nói về việc ứng dụng có cho phép Netty **tự động đọc inbound** hay không.

Khi outbound bị áp lực, một chiến lược đơn giản có thể tạm dừng đọc input để tránh tiếp tục tạo thêm phản hồi. Nhưng việc tắt auto-read **không tự giải phóng** write buffer, không bảo đảm remote ngừng gửi ngay và không thay thế giới hạn queue/buffer toàn ứng dụng. Phải có đường **bật lại** khi đủ capacity, hoặc đóng kết nối theo chính sách khi không thể phục hồi.

Nếu nhiều thành phần cùng điều khiển auto-read (ví dụ quota request, TLS flow control, rate limiting), một handler tự bật `setAutoRead(true)` có thể phá chính sách của handler khác. Khi production có nhiều nguyên nhân tạm dừng, cần bộ điều phối pause reasons hoặc cơ chế ownership rõ ràng.

## 6. Vòng đời điển hình: client/server TCP

Không nên xem bốn cờ là bốn trạng thái loại trừ nhau. Một Channel có thể đồng thời open, registered, active và writable; writable có thể bật/tắt nhiều lần khi Channel vẫn active.

```mermaid
flowchart TD
    NEW["Được tạo<br/>thường open=true, registered=false, active=false"] --> REG["Đăng ký EventLoop<br/>registered=true"]
    REG --> ACT["Bind/connect hoàn tất<br/>active=true"]
    ACT --> WRITE["Truyền dữ liệu<br/>writable true/false theo áp lực"]
    WRITE --> WRITE
    WRITE --> INACT["Kết nối ngừng active<br/>channelInactive"]
    INACT --> UNREG["Hủy đăng ký<br/>channelUnregistered"]
    UNREG --> CLOSE["Đóng hoàn tất<br/>isOpen=false"]
```

Sơ đồ là **đường đi dễ gặp**, không phải thứ tự bắt buộc của mọi loại Channel. Với accepted TCP child, socket có thể active trước khi được worker đăng ký. Khi đóng, trình tự nội bộ giữa đánh dấu open, inactive và deregister phụ thuộc implementation; có thể có thời điểm thoáng qua Channel không còn open nhưng vẫn đang hoàn tất thủ tục deregister. Điều quan trọng là đọc **đúng callback và Future tương ứng**, không tự suy ra thứ tự tuyệt đối cho mọi luồng thực thi.

### 6.1. Bảng ví dụ các tổ hợp giá trị

| Tình huống | Open | Registered | Active | Writable |
| --- | --- | --- | --- | --- |
| Client socket mới tạo, chưa connect | Thường true | Thường false | False | Không dùng để kết luận đã sẵn sàng gửi |
| TCP client đăng ký xong nhưng connect chưa thành công | True | True | False | Không phải tín hiệu thành công của connect |
| TCP client đã connect, outbound chưa quá tải | True | True | True | Thường true |
| TCP connection active nhưng write buffer đang quá tải | True | True | True | False |
| TCP server đã bind/listen, chưa có client | True | True | True | Không nói gì về khả năng xử lý request của child |
| Accepted TCP child trước khi worker đăng ký xong | Có thể true | Có thể false | Có thể true | Không dùng thay kiểm tra registration |
| Channel đã đóng hoàn tất | False | Thường false | False | Không còn ý nghĩa để quyết định gửi message mới |

Bảng chỉ nêu **những trường hợp hợp lệ thường gặp**, không liệt kê mọi trạng thái trung gian có thể thấy giữa các luồng. `isWritable` được cố ý không gán cứng trong vài dòng vì không nên dùng nó thay cho `isActive`/`connectFuture`.

### 6.2. Callback nào tương ứng với thay đổi nào?

| Thay đổi | Callback/điểm quan sát | Cách xử lý điển hình |
| --- | --- | --- |
| Channel được đăng ký | `channelRegistered()` | Ghi nhận EventLoop, thiết lập trạng thái theo vòng đời khi cần |
| Channel trở thành active | `channelActive()` | Bắt đầu phiên, timer, thông báo session sẵn sàng ở tầng TCP |
| Channel có dữ liệu inbound | `channelRead()` / `channelReadComplete()` | Decode frame, xử lý, quản lý ownership ByteBuf |
| Writability thay đổi | `channelWritabilityChanged()` | Giảm/tăng sản xuất outbound, xử lý backpressure |
| Channel không còn active | `channelInactive()` | Hủy timer, đánh dấu session đóng, giải phóng việc đang chờ |
| Channel không còn đăng ký | `channelUnregistered()` | Dọn trạng thái gắn với registration khi cần |
| Thao tác bind/connect/write/close hoàn thành | `ChannelFuture.addListener(...)` | Xử lý thành công/thất bại của thao tác cụ thể |

`channelReadComplete()` không nghĩa là application request đã hoàn chỉnh; điều đó phụ thuộc framing/codec. `writeAndFlush(...)` trả Future thông báo kết quả ghi ở tầng Netty, **không** có nghĩa peer đã xử lý dữ liệu thành công.

## 7. Ví dụ thực hành Netty: quan sát bốn trạng thái

Ví dụ sau dùng **Netty 4.x với Java NIO**, mở TCP server tại `127.0.0.1:9092` và echo từng dòng văn bản. Nó in bốn cờ trong các callback vòng đời và callback writability. Với lượng dữ liệu outbound tăng quá cao, handler minh họa cách **tạm dừng auto-read của chính nó** và bật lại khi phục hồi.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ChannelStateServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(8 * 1024, 16 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("framing",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("state", new StateHandler());
                    }
                })
                .bind("127.0.0.1", 9092)
                .sync() // Chỉ chờ trên main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9092");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class StateHandler
            extends SimpleChannelInboundHandler<String> {
        private boolean pausedByWritability;

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            trace("REGISTERED", ctx);
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            trace("ACTIVE", ctx);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            trace("READ", ctx);
            ctx.writeAndFlush("echo: " + message + "\n")
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void channelWritabilityChanged(ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();

            // Chính handler này sở hữu việc tạm dừng đọc
            // trong ví dụ cô lập, không phối hợp nhiều pause reasons.
            if (!ch.isWritable() && !pausedByWritability
                    && ch.config().isAutoRead()) {
                pausedByWritability = true;
                ch.config().setAutoRead(false);
            } else if (ch.isWritable() && pausedByWritability) {
                pausedByWritability = false;
                ch.config().setAutoRead(true);
            }

            trace("WRITABILITY", ctx);
            ctx.fireChannelWritabilityChanged();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            trace("INACTIVE", ctx);
            ctx.fireChannelInactive();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) {
            trace("UNREGISTERED", ctx);
            ctx.fireChannelUnregistered();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }

        private static void trace(
                String label, ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            System.out.printf(
                "%-13s id=%s open=%s registered=%s active=%s "
                    + "writable=%s thread=%s%n",
                label,
                ch.id().asShortText(),
                ch.isOpen(),
                ch.isRegistered(),
                ch.isActive(),
                ch.isWritable(),
                Thread.currentThread().getName());
        }
    }
}
```

### 7.1. Chạy và hiểu kết quả

Nếu môi trường có `nc`:

```bash
nc 127.0.0.1 9092
hello
second line
```

Client nhận:

```text
echo: hello
echo: second line
```

Trong log server, một chuỗi **có thể** thấy là `REGISTERED` → `ACTIVE` → `READ` → `INACTIVE` → `UNREGISTERED`. Kết quả cần đọc theo từng Channel ID vì các kết nối khác nhau có thể xử lý xen kẽ trên nhiều worker EventLoop. Không nên yêu cầu tất cả callback luôn có đúng một chuỗi log giống nhau bất chấp nguyên nhân đóng và transport.

**Vì sao callback `WRITABILITY` có thể chưa xuất hiện?** Với client đọc nhanh và những dòng echo rất nhỏ, pending outbound bytes có thể không vượt watermark. `isWritable()` thường giữ `true` trong toàn bộ phiên bình thường. Muốn quan sát backpressure, dùng **kiểm thử có kiểm soát** với peer đọc rất chậm và lượng outbound đủ lớn, đồng thời đặt giới hạn tải để không làm tràn bộ nhớ.

**Lưu ý về code demo:** `System.out.printf` dùng để quan sát trong bài học; ghi log đồng bộ quá nhiều trên EventLoop cũng có thể gây chậm. Trong production, dùng logging/metrics phù hợp và tránh ghi từng byte/từng callback ở tốc độ cao.

### 7.2. Vì sao `autoRead` chỉ là một phần của giải pháp?

Khi handler tắt `autoRead`, Channel có thể tạm ngừng yêu cầu tự động đọc inbound, nhưng peer vẫn có thể gửi vào TCP/kernel buffer cho đến khi cơ chế flow control ở mạng phát huy tác dụng. Một ứng dụng sản xuất cần thêm giới hạn số request đang xử lý, queue, byte buffer, tốc độ gửi và deadline. Nếu handler khác cũng cần tạm dừng đọc, nên quản lý các lý do pause một cách tập trung.

## 8. Ghi dữ liệu khi active/writable: cách hiểu đúng

Một đoạn code có vẻ trực quan:

```java
if (channel.isOpen()
        && channel.isRegistered()
        && channel.isActive()
        && channel.isWritable()) {
    channel.writeAndFlush(message);
}
```

Nhưng đây **không phải bảo đảm tuyệt đối rằng lần ghi sẽ thành công**:

- Giá trị trạng thái có thể thay đổi giữa lúc kiểm tra và lúc thao tác.
- `isWritable() == false` không nhất thiết đồng nghĩa mọi lần `write(...)` bị từ chối; Netty có thể vẫn nhận thêm ghi, nhưng tăng rủi ro tích tụ buffer và độ trễ. Ứng dụng nên **điều tiết producer** thay vì tiếp tục xếp hàng vô hạn.
- `isWritable() == true` không bảo đảm peer đã nhận, socket không có lỗi hoặc outbound buffer không tăng nhanh ngay sau đó.
- Sau `writeAndFlush` cần quan sát `ChannelFuture` để biết kết quả ở tầng Netty, hoặc thiết kế acknowledgment riêng nếu muốn xác nhận nghiệp vụ.

```java
ChannelFuture future = ctx.writeAndFlush("payload\n");
future.addListener(result -> {
    if (!result.isSuccess()) {
        System.err.println("Write failed: " + result.cause());
        result.channel().close();
    }
});
```

`ChannelFuture` là cơ chế completion bất đồng bộ, còn `isWritable()` là tín hiệu **flow control**. Hai khái niệm phục vụ mục đích khác nhau.

### 8.1. `write` khác `flush`

`channel.write(message)` thường đưa message vào đường outbound đang chờ; `flush()` yêu cầu đẩy những dữ liệu đã `write` qua pipeline/transport theo khả năng hiện tại. `writeAndFlush(message)` kết hợp hai bước cho message đó. **Flush không đồng nghĩa remote application đã đọc và xử lý**.

Việc giữ dữ liệu quá lâu trong hàng đợi do không `flush`, liên tục tạo frame lớn, hoặc gửi nhiều message khi peer đọc chậm đều có thể làm pending bytes tăng. Vì vậy cần chọn batching/flush policy có kiểm soát cùng writability handling, chứ không đơn giản luôn gọi `flush()` sau mỗi byte.

## 9. Tương tác với ByteBuf, TLS và EventLoop

### 9.1. Ownership của ByteBuf độc lập với trạng thái Channel

Nếu handler nhận `ByteBuf` theo `SimpleChannelInboundHandler<ByteBuf>`, buffer inbound có thể được tự giải phóng sau `channelRead0`. Nếu cần giữ dữ liệu để xử lý bất đồng bộ, phải sao chép hoặc giữ thêm reference bằng `retain()`/`retainedDuplicate()` rồi `release()` đúng lần trên các đường hoàn thành/lỗi/hủy.

Không được lấy `channel.isActive() == true` làm lý do tiếp tục truy cập một `ByteBuf` đã bị giải phóng, và cũng không được kết luận rằng channel đóng sẽ tự giải phóng mọi buffer ứng dụng đang giữ ngoài pipeline. Quyền sở hữu và vòng đời message phải được thiết kế riêng.

### 9.2. Trạng thái TLS nằm trên TCP Channel

Một TCP `Channel` có thể active nhưng TLS chưa handshake xong, hoặc TLS đã phát lỗi sau khi kết nối TCP từng active. Khi dùng `SslHandler`, hãy theo dõi `SslHandshakeCompletionEvent` và lỗi liên quan để xác định trạng thái transport security, thay vì thay thế bằng bốn cờ Channel.

### 9.3. Không chặn EventLoop để chờ trạng thái đổi

Tuyệt đối tránh dạng:

```java
// SAI bên trong channelRead/channelActive trên EventLoop:
while (!ctx.channel().isWritable()) {
    Thread.sleep(10);
}
```

Nếu EventLoop bị chặn bởi vòng đợi, nó có thể không chạy được các sự kiện ghi/timer cần thiết để giải phóng buffer và làm writability phục hồi. Thay bằng `channelWritabilityChanged()`, giới hạn producer, quản lý queue và callback bất đồng bộ.

Điều tương tự áp dụng cho `future.sync()`/`await()`, JDBC blocking và xử lý CPU dài trên EventLoop.

## 10. Kiểm thử và quan sát trạng thái đúng tầng

### 10.1. `EmbeddedChannel` dùng để kiểm thử điều gì?

`EmbeddedChannel` cho phép mô phỏng pipeline, đẩy inbound/outbound message và kiểm tra logic handler mà không cần mở socket hệ điều hành thật:

```java
import io.netty.channel.embedded.EmbeddedChannel;

EmbeddedChannel channel = new EmbeddedChannel(
    new MyInboundHandler()
);

try {
    // channel.writeInbound(...) để kích hoạt handler,
    // channel.readOutbound() để kiểm tra message,
    // channel.runPendingTasks() khi có task đã lên lịch.
} finally {
    channel.finishAndReleaseAll();
}
```

Đây là **đoạn hướng dẫn kiểm thử**, cần định nghĩa `MyInboundHandler`, message, assertion và xử lý reference counting để thành test độc lập.

`EmbeddedChannel` hữu ích khi kiểm tra rằng handler đã phản ứng với `channelInactive`, đã hủy timer hoặc giảm gửi khi nhận sự kiện writability được mô phỏng. Tuy nhiên, nó **không thay thế** socket TCP thật để chứng minh connect/EOF, kernel send buffer, tốc độ tiêu thụ mạng, TLS handshake với peer hoặc OS native transport.

### 10.2. Kiểm thử tích hợp với TCP thật

Một integration test nên dùng `ServerBootstrap` và `Bootstrap`/Java socket trên loopback; để tránh xung đột cổng khi test tự động, bind port `0` rồi lấy địa chỉ thực tế của server. Kiểm tra các tình huống:

1. **Mới tạo/đăng ký:** ghi các giá trị open/registered/active trước và sau khi connect, so sánh với callback.
2. **Kết nối thành công:** `connectFuture.isSuccess()` và trạng thái active của child/client.
3. **Đóng chủ động:** gọi `close()`, chờ close future bên ngoài EventLoop, quan sát `channelInactive` và `channelUnregistered`.
4. **Peer đóng bất thường:** đóng phía client, kiểm tra server nhận inactive/exception theo cách phù hợp.
5. **Peer đọc chậm:** tạo áp lực outbound trong giới hạn an toàn, ghi nhận `channelWritabilityChanged` và quá trình phục hồi.
6. **TLS:** xác nhận `SslHandshakeCompletionEvent` thành công/thất bại riêng biệt với `channelActive`.
7. **ByteBuf leak:** bật leak detection phù hợp ở môi trường test và kiểm tra đường cancel/error có giải phóng buffer.

**Lưu ý:** không tạo một test đòi `channel.isWritable()` luôn trở `false` sau đúng N byte gửi qua socket, vì OS send buffer, lịch flush, kích thước message và write watermark quyết định kết quả. Muốn test chính xác logic backpressure của handler, có thể mô phỏng tín hiệu writability ở tầng đơn vị và tách integration test kiểm tra hành vi thực.

### 10.3. Định vị sự cố qua bốn cờ

| Hiện tượng | Trạng thái cần xem | Điều tra tiếp |
| --- | --- | --- |
| TCP client không gửi được request | `isOpen`, `isRegistered`, `isActive`, connect future | DNS/address, firewall, timeout, connect failure, đóng sớm |
| Server đang lắng nghe nhưng không xử lý client | Parent active, child registered/active, pipeline child | Accept, worker registration, handler/codec, exception logs |
| Dữ liệu outbound tích tụ | `isWritable`, write buffer, Future failures | Peer đọc chậm, quota, flush policy, memory pressure |
| Handler không nhận sự kiện đọc | `isActive`, `isRegistered`, `isAutoRead` | Đã tắt autoRead chưa bật lại, codec đang chờ đủ frame |
| TLS không sử dụng được dù TCP active | TCP active và TLS handshake result | Cert/trust/hostname/protocol, SslHandler ordering |
| Rò bộ nhớ khi Channel đã đóng | Channel close future và buffer ownership | Pending tasks, retained ByteBuf, queues, close/cancel cleanup |
| Task lỗi sau khi Channel bị đóng | `closeFuture` và executor lifecycle | Hủy task, kiểm tra active, xử lý rejected execution |

## 11. Ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`isOpen()` nghĩa là kết nối TCP đã thiết lập” | Socket có thể open trước connect/bind |
| “`isRegistered()` nghĩa là client đã gửi request” | Chỉ báo quan hệ Channel–EventLoop |
| “`isActive()` nghĩa là peer còn khỏe và đã handshake TLS” | Chỉ báo active ở tầng Channel; liveness/TLS cần kiểm tra riêng |
| “`isWritable()` nghĩa là OS socket có thể gửi hết ngay” | Báo writability theo cơ chế outbound của Netty |
| “Khi `isWritable()` false thì không bao giờ được gọi write” | Đó là tín hiệu phải điều tiết; ghi tiếp có thể tích lũy buffer, cần policy rõ |
| “`AUTO_READ=false` làm peer lập tức ngừng gửi” | Chỉ điều khiển việc Netty tự đọc; TCP/kernel vẫn có buffer |
| “Mọi Channel phải registered trước khi active” | Accepted child có thể active về mặt socket trước khi registration xong |
| “`writeAndFlush()` thành công là ứng dụng peer đã xử lý message” | Future chỉ báo kết quả thao tác I/O ở tầng Netty |
| “Channel đóng sẽ hủy mọi timer và ByteBuf ứng dụng giữ” | Ứng dụng phải quản lý task, buffer ownership và cleanup |
| “Dùng sleep đợi writable là giải pháp backpressure” | Chặn EventLoop có thể trì hoãn chính quá trình phục hồi |
| “`channelInactive` và `channelUnregistered` là cùng một sự kiện” | Một sự kiện nói về active, một nói về registration |

## 12. Bài tập thực hành

**Bài 1 — Ghi log trạng thái.** Chạy `ChannelStateServer`. Mở một TCP client, gửi hai dòng và đóng kết nối. Ghi lại `open/registered/active/writable` ở từng callback theo cùng Channel ID. Vì sao trạng thái active của parent ServerChannel không cần client?

**Bài 2 — Connect thất bại.** Viết client Netty kết nối vào một cổng không có server đang lắng nghe. Dùng `ChannelFuture.addListener` để báo lỗi. Quan sát trạng thái trước connect và sau khi connect thất bại, không giả định có một chuỗi callback cứng cho mọi OS.

**Bài 3 — Backpressure.** Trên loopback test, để peer đọc chậm rồi gửi nhiều phản hồi với hạn mức cho phép. Ghi lại `isWritable()`, `bytesBeforeWritable()` và các lần `channelWritabilityChanged()`. Vì sao những giá trị này không phải số byte TCP peer đã ACK?

**Bài 4 — Tránh xung đột autoRead.** Thêm một cơ chế pause do quota request. Thiết kế danh sách lý do tạm dừng đọc sao cho writability phục hồi không tự bật autoRead nếu quota vẫn đang hết. Bài tập này quan trọng khi nhiều handler cùng quản lý flow control.

**Bài 5 — TLS.** Thêm `SslHandler` vào pipeline của accepted child Channel. Log `channelActive` và `SslHandshakeCompletionEvent`. Giải thích vì sao hai sự kiện không nhất thiết xuất hiện cùng thời điểm.

**Bài 6 — Hủy công việc.** Lập lịch heartbeat bằng `ctx.executor().scheduleAtFixedRate` và hủy Future khi `channelInactive`. Đo số heartbeat sau khi Channel đóng và xử lý đường lỗi/cancellation.

**Bài 7 — Buffer lifecycle.** Viết handler giữ `ByteBuf` qua một tác vụ chạy sau. So sánh `copy()` với `retain()`/`release()`; dùng `EmbeddedChannel.finishAndReleaseAll()` và leak detection để kiểm tra không leak/double-release.

### Câu hỏi tự kiểm tra

1. Một Channel `open=true, registered=true, active=false` có thể tồn tại khi nào?
2. Vì sao accepted child TCP có thể active trước khi registered?
3. Khi server `NioServerSocketChannel` active, có thể khẳng định đã có client mới không?
4. `isWritable()` khác thế nào với khả năng peer nhận dữ liệu trong thời gian thực?
5. Tại sao watermark nên có cả high và low?
6. Tại sao không nên dùng `while (!isWritable()) sleep(...)` trong EventLoop?
7. `channelInactive()` có thay thế `channelUnregistered()` không?
8. Muốn xác nhận TLS handshake thành công cần theo dõi sự kiện nào?
9. Vì sao `ChannelFuture` của `writeAndFlush` không tương đương application ACK?
10. Ai chịu trách nhiệm giải phóng buffer giữ trong một scheduled task khi Channel bị đóng?

Điểm phải nhớ: **open nói về vòng đời**, **registered nói về EventLoop**, **active nói về tình trạng Channel theo transport**, còn **writable nói về flow control outbound ở Netty**. Khi phân biệt rõ bốn trục, bạn có thể xử lý lifecycle, kết nối TCP/UDP, TLS, backpressure và cleanup mà không dựa vào các giả định sai.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — ChannelOption](https://netty.io/4.1/api/io/netty/channel/ChannelOption.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
