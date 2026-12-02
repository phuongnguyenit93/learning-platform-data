# bind, connect, disconnect và close theo transport

## 1. Mục tiêu: cùng một API, ý nghĩa có thể khác theo transport

Trong chương **Channel và vòng đời**, bốn thao tác `bind()`, `connect()`, `disconnect()` và `close()` là nền tảng để hiểu cách một `Channel` được tạo, trở thành khả dụng, trao đổi dữ liệu và kết thúc. Chúng cùng xuất hiện trong API Netty, nhưng **không phải transport nào cũng có cùng ý nghĩa hoặc hỗ trợ toàn bộ thao tác theo cách giống nhau**.

Với module **RUNTIME_NETWORK_ENGINE_NETTY**, việc hiểu vòng đời Channel giúp xây dựng TCP client/server hoặc UDP endpoint bất đồng bộ, tổ chức `EventLoop` và `ChannelPipeline`, quản lý `ByteBuf`/reference counting, dùng TLS đúng thời điểm, điều tiết backpressure và kiểm thử bằng `EmbeddedChannel`.

Cần phân biệt ba đối tượng ngay từ đầu:

- **TCP listening Channel** (ví dụ `NioServerSocketChannel`): server gọi `bind()` để lắng nghe; mỗi kết nối đến sẽ tạo **một TCP child Channel**.
- **TCP connected Channel** (ví dụ `NioSocketChannel`): client dùng `connect()` để tạo kết nối; mỗi child phía server là một kết nối đã được accept.
- **UDP datagram Channel** (ví dụ `NioDatagramChannel`): thường gọi `bind()` để nhận/gửi datagram; `connect()` chỉ liên kết socket với một peer mặc định, **không bắt tay tạo kết nối tin cậy như TCP**.

Bốn ý chính cần ghi nhớ:

1. `bind` = gắn socket vào **địa chỉ local**.
2. `connect` = thiết lập/định danh **địa chỉ remote**, nhưng cơ chế khác nhau giữa TCP và UDP.
3. `disconnect` = bỏ liên kết remote **nếu transport hỗ trợ**; với TCP thông thường không phải cách đưa socket về trạng thái sẵn sàng connect lại.
4. `close` = đóng Channel/socket; một Channel đã đóng **không được tái sử dụng** để mở kết nối mới.

## 2. Khung nhìn vòng đời: open, registered, active, writable

Không nên đồng nhất mọi trạng thái với “đang kết nối”. Netty cho phép hỏi từng khía cạnh khác nhau:

| API/khái niệm | Trả lời câu hỏi | Điều không được suy ra |
| --- | --- | --- |
| `channel.isOpen()` | Channel đã đóng hẳn hay chưa? | Open **không** đồng nghĩa TCP đã connect. |
| `channel.isRegistered()` | Channel đang đăng ký với một `EventLoop`? | Registered không bảo đảm socket đã active. |
| `channel.isActive()` | Channel có ở trạng thái hoạt động theo định nghĩa của **loại Channel/transport**? | Active không bảo đảm đã TLS handshake hoặc xác thực nghiệp vụ. |
| `channel.isWritable()` | Outbound còn được đánh dấu có thể ghi theo cơ chế watermark/flags? | Không bảo đảm peer đọc được, không giới hạn cứng tổng bộ nhớ. |
| `channel.localAddress()` | Địa chỉ local hiện gắn với Channel. | Có địa chỉ local không đồng nghĩa có peer. |
| `channel.remoteAddress()` | Peer liên kết với Channel, nếu có. | UDP remote address không chứng minh peer đang chạy. |
| `channel.closeFuture()` | Future hoàn tất khi Channel được **đóng**. | Không hoàn tất chỉ vì một UDP Channel được `disconnect()` mà vẫn mở. |

Các trạng thái có thể kết hợp: TCP client có thể **open + registered** trong khi vẫn đang kết nối; UDP socket đã **bound + active** nhưng `remoteAddress()==null` vì chưa gọi `connect()`; TCP channel có thể active nhưng tạm **non-writable** do peer đọc chậm.

### 2.1. Sự kiện pipeline thường gặp

`ChannelInboundHandler` có thể nhận các callback:

- `channelRegistered(ctx)`: Channel được đăng ký với EventLoop.
- `channelActive(ctx)`: Channel chuyển sang trạng thái active.
- `channelRead(ctx, msg)` và `channelReadComplete(ctx)`: có dữ liệu inbound.
- `channelInactive(ctx)`: Channel không còn active.
- `channelUnregistered(ctx)`: Channel bị hủy đăng ký khỏi EventLoop.
- `exceptionCaught(ctx, cause)`: lỗi đi qua pipeline; không phải mọi lỗi đều tự làm Channel đóng.
- `userEventTriggered(ctx, event)`: các sự kiện do handler khác tạo, ví dụ idle hay một số thông báo input shutdown.

**Không xây logic phụ thuộc thứ tự tuyệt đối cho mọi trường hợp lỗi.** Trong đường kết nối thành công điển hình, registration xảy ra trước active; khi đóng, inactive thường tới trước unregistered. Nhưng sự kiện nào có mặt, cách chuyển trạng thái và thời điểm callback còn phụ thuộc loại Channel, connect thành công/thất bại, close ở trạng thái nào và implementation. Logic cleanup phải chịu được sự kiện trễ, lỗi hoặc việc Channel chưa từng active.

### 2.2. Sơ đồ khái niệm TCP

```mermaid
flowchart LR
    S["ServerBootstrap"] --> B["Parent bind(local)"]
    B --> L["Listening Channel active"]
    L --> A["accept()"]
    A --> CH["Child TCP Channel active"]
    C["Bootstrap client"] --> X["connect(remote)"]
    X --> CC["Client TCP Channel active"]
    CC <--> CH
    CC --> CL1["close"]
    CH --> CL2["close / peer FIN / reset"]
    L --> CL3["Đóng listener"]
```

Parent và child là các Channel **khác nhau**: đóng listening Channel ngừng nhận kết nối mới; không nên dựa vào hành động đó để khẳng định mọi child đã đóng ngay lập tức.

## 3. Bảng so sánh bind/connect/disconnect/close theo transport

| Channel / transport | `bind(local)` | `connect(remote)` | `disconnect()` | `close()` |
| --- | --- | --- | --- | --- |
| **TCP server listener** | Thao tác chính: lắng nghe địa chỉ local/port. | Không dùng để “kết nối tới client”. | Không dùng để dừng một kết nối child; thường không hỗ trợ theo nghĩa này. | Đóng listener, ngừng accept mới. |
| **TCP client SocketChannel** | Có thể chỉ định local IP/port; thường để OS tự chọn khi connect. | Thực hiện TCP connection establishment với server. | TCP không hỗ trợ tách remote rồi tái dùng socket như UDP; API disconnect trên Channel không hỗ trợ thường dẫn đến close. | Đóng kết nối/socket, hoàn tất close future. |
| **TCP child Channel đã accept** | Local socket đã hình thành từ accept; không bind lại như listener. | Đã connected với client; không connect sang peer khác. | Không dùng làm “ngắt mà giữ child để tái sử dụng”. | Đóng kết nối tương ứng một client. |
| **UDP DatagramChannel** | Bind local port để nhận datagram, hoặc OS có thể auto-bind trong một số thao tác. | Chỉ định peer mặc định và áp dụng semantics socket UDP connected. | Có thể gỡ liên kết peer; socket vẫn có thể bound/open. | Đóng UDP endpoint, không nhận/gửi thêm từ Channel này. |

**Lưu ý phiên bản/transport:** Netty công bố khả năng `disconnect()` qua `channel.metadata().hasDisconnect()`. Nếu Channel không hỗ trợ disconnect độc lập, Netty có thể thực hiện close theo API contract. Kiểm tra capability thay vì giả định gọi `disconnect()` là cách tái sử dụng mọi loại socket.

### 3.1. Địa chỉ local và remote

Ví dụ TCP server bind `0.0.0.0:8080` để nghe trên các IPv4 interface thích hợp; client connect tới một IP cụ thể của server. Listener có local address, **không có remote address của một client cố định**. Mỗi child Channel có cả địa chỉ local và remote.

Client có thể thực hiện `connect(remoteHost, remotePort)` và để OS chọn ephemeral local port. Cần chủ động chọn local bind khi có yêu cầu về IP/interface hoặc chính sách mạng, không phải để “tăng tốc” tùy tiện.

UDP server bind `0.0.0.0:9000` có thể nhận packet từ nhiều sender. Khi UDP channel chưa connected, lấy địa chỉ người gửi từ `DatagramPacket.sender()`, không dùng `channel.remoteAddress()` làm địa chỉ của tất cả packet.

## 4. TCP server: bind để lắng nghe, accept tạo child Channel

### 4.1. Điều gì diễn ra tại bind?

Với Netty 4.1.x trên NIO:

1. Tạo `NioEventLoopGroup` cho boss và workers.
2. Tạo `ServerBootstrap`, chỉ định `NioServerSocketChannel`.
3. Dùng `option(...)` cho **parent** (ví dụ `SO_BACKLOG`) và `childOption(...)` cho **accepted child** (ví dụ `TCP_NODELAY`).
4. Đặt `childHandler(...)` để xây pipeline **riêng từng kết nối TCP**.
5. Gọi `bind(localPort)`; Netty trả về `ChannelFuture`, vì bind là thao tác theo mô hình bất đồng bộ.
6. Khi bind thành công, parent Channel có thể accept client; Netty tạo các child Channel mới và đăng ký chúng với worker group.

**`bind().sync()` trên main thread** có thể phù hợp cho chương trình demo muốn đợi bind hoàn tất. **Trong handler của EventLoop, không dùng `sync()/await()` để chờ**; thay bằng `addListener(...)`.

### 4.2. TCP server echo theo dòng: một listener, nhiều child

Đoạn sau minh họa bind, tạo child, xử lý message và đóng theo vòng đời. Cần Netty 4.1.x tương thích trong classpath.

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

public final class LifecycleTcpServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(4096));
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(
                                        ChannelHandlerContext ctx) {
                                    System.out.println(
                                        "accepted: " + ctx.channel().remoteAddress());
                                    ctx.fireChannelActive();
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    ctx.writeAndFlush("ECHO: " + line + "\n")
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void channelInactive(
                                        ChannelHandlerContext ctx) {
                                    System.out.println(
                                        "child inactive: " + ctx.channel().id());
                                    ctx.fireChannelInactive();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            listener = server.bind("127.0.0.1", 8080).sync().channel();
            System.out.println("listener active: " + listener.isActive());
            listener.closeFuture().sync(); // Chỉ main thread đợi.
        } finally {
            if (listener != null) {
                listener.close().sync();
            }
            // Demo shutdown group; ứng dụng lớn nên quản lý và drain
            // các child Channel riêng trước khi shutdown.
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Giải thích vòng đời:**

- `listener.closeFuture()` đợi **parent listener** đóng, không phải đợi từng child kết thúc độc lập.
- Mỗi khi client connect thành công, server tạo một child Channel riêng; callback `channelActive()` trong `childHandler` chỉ dành cho **child**.
- `LineBasedFrameDecoder` bảo đảm handler nhận từng line, không nhầm mỗi lần đọc TCP là một message. `StringEncoder` mã hóa response outbound.
- Gọi `ctx.close()` trong `exceptionCaught()` đưa child vào quá trình đóng; việc đóng là bất đồng bộ, không cần/chưa được gọi `sync()` tại đó.
- Mã demo in log để quan sát sự kiện; trên đường xử lý có tải cao, logging synchronous quá nhiều cũng có thể block EventLoop.
- Trong production cần TLS, xác thực, giới hạn kết nối, timeout, admission control, quản lý các child Channel và shutdown có thứ tự.

### 4.3. Đóng listener khác đóng tất cả child

Một server có thể ngừng nhận kết nối mới bằng cách đóng **parent** nhưng các child đã được accept vẫn cần chính sách riêng. Nếu muốn dừng dịch vụ có kiểm soát:

1. Ngừng accept kết nối mới bằng cách đóng listener.
2. Ngừng nhận thêm công việc nghiệp vụ; thông báo draining nếu protocol hỗ trợ.
3. Cho các request đang xử lý hoàn tất trong **deadline** đã chọn; hạn chế response mới.
4. Đóng các child channel còn mở; có thể theo dõi chúng bằng `ChannelGroup`.
5. Chờ các close future và kết thúc worker executor, EventLoopGroup trong thời hạn hợp lý.

`ChannelGroup` giúp giữ và đóng tập Channel đã đăng ký; thường lưu accepted child tại khởi tạo hoặc lúc active, và tự bỏ khi chúng đóng. Không quên tính đến future/exception, task đang chờ, `ByteBuf` pending và connection bị treo. **Chỉ đóng listener rồi coi mọi child đã kết thúc là sai.**

## 5. TCP client: connect, local bind tùy chọn và close

### 5.1. Connect không đồng nghĩa một lời gọi blocking

TCP client sử dụng `Bootstrap` và `NioSocketChannel`, thường có một `EventLoopGroup`. `connect(remote)` trả về `ChannelFuture`:

```mermaid
sequenceDiagram
    participant App as Client application
    participant EL as Client EventLoop
    participant OS as TCP stack
    participant S as Server
    App->>EL: Bootstrap.connect(remote)
    Note over App: Có ChannelFuture ngay
    EL->>OS: Khởi tạo non-blocking connect
    OS->>S: TCP SYN / handshake
    S-->>OS: Hoàn tất TCP setup (nếu thành công)
    OS-->>EL: Connect completed
    EL-->>App: Future success + channelActive
    App->>EL: writeAndFlush(request)
    EL-->>S: Gửi bytes khi có thể
```

Thứ tự biểu diễn để giải thích ý nghĩa; trong thực tế thời điểm listener và các callback phụ thuộc lịch thực thi. Nếu connect thất bại (server không lắng nghe, mạng không tới, timeout...), future hoàn tất **failed** kèm cause; không nên giả định `channelActive()` đã xảy ra.

### 5.2. Client echo mẫu

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LifecycleTcpClient {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap client = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(4096));
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(
                                        ChannelHandlerContext ctx) {
                                    ctx.writeAndFlush("xin chào Netty\n");
                                    ctx.fireChannelActive();
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    System.out.println("reply=" + line);
                                    ctx.close();
                                }

                                @Override
                                public void channelInactive(
                                        ChannelHandlerContext ctx) {
                                    System.out.println("client disconnected");
                                    ctx.fireChannelInactive();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel channel = client.connect("127.0.0.1", 8080)
                                    .sync().channel(); // Chỉ main thread.
            channel.closeFuture().sync();              // Chờ kết thúc.
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

Chạy TCP server ở mục 4 trước, sau đó chạy client. Phản hồi dự kiến là `reply=ECHO: xin chào Netty`. Ví dụ dùng `connect().sync()` trong **main thread** để trình bày đơn giản; khi triển khai một client không chặn, dùng `ChannelFuture.addListener(...)` hoặc cơ chế async điều phối kết quả connect.

**Trường hợp cần chọn local source address:** có thể cấu hình `Bootstrap.localAddress(...)` hoặc overload `connect(remote, local)` nếu API/transport hỗ trợ. Điều này dùng cho lựa chọn network interface/local port, không phải là bước bắt buộc trước mọi TCP connect. Nếu local port bị chiếm hoặc mạng bị ràng buộc, connect có thể thất bại.

### 5.3. Connect timeout, read timeout và request timeout khác nhau

- `ChannelOption.CONNECT_TIMEOUT_MILLIS` giới hạn thời gian **establish TCP connection**.
- `ReadTimeoutHandler` liên quan việc không nhận inbound trong khoảng thời gian được cấu hình.
- `IdleStateHandler` phát sự kiện idle read/write/all (hữu ích cho heartbeat).
- **Request deadline** là giới hạn đầu-cuối do ứng dụng quản lý, bao gồm queue, nghiệp vụ, response.
- **TLS handshake timeout** do cấu hình `SslHandler`/TLS flow quản lý; khác TCP connect timeout.

Một kết nối TCP được tạo nhanh **không bảo đảm** request sẽ nhận được kết quả đúng hạn.

## 6. disconnect và close: đừng áp dụng một nghĩa cho TCP và UDP

### 6.1. TCP: disconnect thường kết thúc socket

Trong TCP truyền thống, khi đã nối tới peer, socket đó **không được sử dụng như một UDP socket để “disconnect rồi connect tới peer khác”**. Nếu chỉ muốn đóng kết nối TCP, API rõ nghĩa là `close()`.

Tại mức Netty, `Channel.disconnect()` là phương thức chung cho nhiều loại transport. Khi một Channel **không hỗ trợ** “disconnect nhưng vẫn mở”, implementation có thể thực thi close. Muốn kiểm tra:

```java
boolean canDisconnectWithoutClose =
    channel.metadata().hasDisconnect();

if (canDisconnectWithoutClose) {
    // Có semantics disconnect riêng do loại Channel cung cấp.
    channel.disconnect().addListener(future -> {
        if (!future.isSuccess()) {
            // Ghi nhận/điều phối lỗi.
        }
    });
} else {
    // TCP thông thường: kết thúc Channel hiện tại.
    channel.close();
}
```

**Không dùng `disconnect()` như một phương pháp “reset TCP connection” rồi gọi `connect()` trên cùng Channel.** Sau khi close, tạo **Channel mới** bằng `Bootstrap.connect()` để tái kết nối.

### 6.2. Half-close TCP khác disconnect

TCP có khái niệm **half-close**: một phía có thể ngừng gửi (FIN cho chiều outbound) nhưng vẫn tiếp tục nhận từ peer. Đây là một phần của protocol TCP và hỗ trợ những ứng dụng cần kết thúc luồng gửi mà vẫn đọc phản hồi.

Trong Netty, `io.netty.channel.socket.DuplexChannel` cung cấp các thao tác như `shutdownOutput()`, `shutdownInput()`, `shutdown()` đối với Channel hỗ trợ half-closure. Với TCP SocketChannel phù hợp, `ChannelOption.ALLOW_HALF_CLOSURE` cho phép xử lý tình huống peer đóng chiều input mà chưa tự động đóng cả Channel, và có thể phát các user event liên quan shutdown input.

```java
import io.netty.channel.ChannelOption;
import io.netty.channel.socket.DuplexChannel;

// Khi khởi tạo accepted TCP channels:
serverBootstrap.childOption(ChannelOption.ALLOW_HALF_CLOSURE, true);

// Trong handler, khi protocol đã gửi xong toàn bộ outbound:
if (ctx.channel() instanceof DuplexChannel) {
    DuplexChannel tcp = (DuplexChannel) ctx.channel();
    tcp.shutdownOutput().addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
        }
    });
}
```

Mã trên chỉ minh họa API: ở thực tế phải bảo đảm các write cần thiết đã được flush/hoàn tất theo contract trước khi shutdown outbound, rồi quản lý thời điểm close cuối cùng. Không bật half-closure nếu protocol không cần; sai chính sách EOF/timeout có thể để Channel ở trạng thái không dùng được nhưng vẫn chiếm tài nguyên.

**Phân biệt ba thao tác:**

- `shutdownOutput()`: ngừng gửi trên một chiều của TCP duplex socket, nếu được hỗ trợ.
- `disconnect()`: thao tác theo capability của Channel; **không** đồng nghĩa half-close.
- `close()`: kết thúc toàn Channel và tiến tới giải phóng tài nguyên.

### 6.3. Close bất đồng bộ, không phải một lệnh xác nhận peer xử lý

`Channel.close()` trả về một `ChannelFuture`. Khi future thành công, Channel phía local đã hoàn tất thủ tục đóng theo contract của Netty. Điều này **không chứng minh** peer đã đọc toàn bộ response, giải mã, xử lý hoặc commit dữ liệu nghiệp vụ.

Nếu protocol cần đảm bảo một request được xử lý, hãy dùng **application-level ACK**, request ID, timeout và chính sách retry có tính đến idempotency. Không chỉ gọi `writeAndFlush(...); close();` rồi giả định mọi byte luôn đến đích: tùy thời điểm, buffer và trạng thái mạng, pending writes có thể thất bại hoặc chưa tới peer.

Mẫu thông dụng nếu muốn đóng sau một write:

```java
ctx.writeAndFlush("BYE\n")
   .addListener(io.netty.channel.ChannelFutureListener.CLOSE);
```

Mẫu này **đóng sau khi Netty hoàn tất thao tác ghi**; không thay thế xác nhận tầng ứng dụng. Nếu cần protocol shutdown có deadline, hãy thiết kế state machine và quản lý ACK/close riêng.

## 7. UDP: bind, gửi datagram, connect và disconnect

### 7.1. UDP connectionless nhưng có connect API

UDP cung cấp **datagram**, không có stream TCP, handshake TCP, bảo đảm giao hàng hoặc thứ tự. UDP socket có thể:

- **Bind** vào local port để nhận packet từ nhiều peer.
- **Gửi packet tới địa chỉ tùy chọn** khi chưa connected bằng cách đóng gói `DatagramPacket(content, recipient)`.
- **Connect** tới một peer mặc định: OS/Netty lưu liên kết địa chỉ remote, cho phép các thao tác gửi không cần chỉ định recipient riêng theo cách transport hỗ trợ và thường giới hạn/filter datagram đến từ peer khác. Đây **không phải** xác nhận peer sẵn sàng nhận.
- **Disconnect** để bỏ liên kết peer mặc định, trong khi socket có thể tiếp tục bound/open và dùng lại cho các datagram theo địa chỉ.
- **Close** để đóng endpoint UDP; những packet gửi sau khi đóng không dùng được Channel đó.

```mermaid
flowchart TD
    U["Tạo NioDatagramChannel"] --> B["bind(local): nhận packet nhiều peer"]
    B --> D["Gửi DatagramPacket(recipient)"]
    B --> C["connect(peer): gắn remote mặc định"]
    C --> S["write ByteBuf tới peer mặc định"]
    C --> DC["disconnect(): bỏ gắn peer"]
    DC --> D
    B --> CL["close(): đóng endpoint"]
    C --> CL
    DC --> CL
```

**Cẩn thận:** nếu channel đã bound/active trước khi `connect()`, có thể **không có một `channelActive` mới** chỉ vì UDP đổi remote association. Đừng sử dụng `channelActive` như sự kiện “đã xác thực/handshake với peer” cho UDP.

### 7.2. Ví dụ UDP endpoint minh họa đủ bốn thao tác

Đây là ví dụ **lifecycle**, không phải proof-of-delivery: nếu không có process lắng nghe ở `127.0.0.1:9000`, các lời gọi send UDP vẫn có thể hoàn tất mà không có response.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class LifecycleUdpEndpoint {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);
        Channel udp = null;

        try {
            Bootstrap endpoint = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            DatagramPacket packet) {
                        String value = packet.content()
                            .toString(StandardCharsets.UTF_8);
                        System.out.println(
                            packet.sender() + " -> " + value);
                        // Input DatagramPacket sẽ auto-release.
                    }
                });

            // Local port 0: OS chọn một UDP port còn trống.
            udp = endpoint.bind(0).sync().channel();
            InetSocketAddress peer =
                new InetSocketAddress("127.0.0.1", 9000);

            // UDP chưa connected: bắt buộc cung cấp recipient.
            udp.writeAndFlush(new DatagramPacket(
                Unpooled.copiedBuffer("ping1", StandardCharsets.UTF_8),
                peer
            )).sync();

            // UDP connect chỉ gắn peer mặc định, không bắt tay TCP.
            udp.connect(peer).sync();

            // Có remote mặc định nên có thể gửi trực tiếp ByteBuf.
            udp.writeAndFlush(
                Unpooled.copiedBuffer("ping2", StandardCharsets.UTF_8)
            ).sync();

            // Bỏ peer mặc định, nhưng UDP channel vẫn có thể bound/open.
            udp.disconnect().sync();
            System.out.println("udp open after disconnect = " + udp.isOpen());

            // Đóng endpoint. Không dùng lại Channel này sau close.
            udp.close().sync();
        } finally {
            if (udp != null) {
                udp.close().sync();
            }
            group.shutdownGracefully().sync();
        }
    }
}
```

**Điểm kỹ thuật:** `SimpleChannelInboundHandler<DatagramPacket>` thường auto-release inbound packet sau `channelRead0`. Đối với outbound, message `DatagramPacket`/`ByteBuf` sau write được pipeline quản lý theo contract; không release cùng buffer một lần nữa ngay sau khi `writeAndFlush()` đã tiếp nhận. `sync()` trong demo chỉ chạy trên **main thread**. Trong handler I/O, phải dùng listener, không đợi.

Sau `disconnect()`, nếu tiếp tục gửi theo chế độ UDP unconnected, cần chỉ rõ recipient trong `DatagramPacket`. Với UDP, `closeFuture()` chỉ hoàn thành khi **close** xảy ra; `disconnect()` không nhất thiết đóng Channel.

### 7.3. So sánh TCP close và UDP disconnect

| Tình huống | TCP | UDP |
| --- | --- | --- |
| Client muốn liên lạc với peer mới | Đóng Channel cũ, tạo và connect Channel TCP mới. | Có thể disconnect peer cũ rồi connect peer khác trên UDP Channel phù hợp. |
| Ngừng giao tiếp nhưng vẫn giữ socket local bound | Half-close có giới hạn và semantics riêng, không phải unconnect TCP. | UDP disconnect có thể giữ socket bound để gửi/nhận theo địa chỉ. |
| Peer không tồn tại | TCP connect thường thất bại/timeout. | UDP connect/send **không chứng minh peer tồn tại**. |
| Ngừng nhận/gửi hoàn toàn | Close Channel. | Close Channel. |
| Bảo đảm peer đã xử lý dữ liệu | Cần ACK tầng ứng dụng nếu yêu cầu. | Cũng cần ACK tầng ứng dụng, cùng xử lý loss/reorder/duplicate. |

## 8. ChannelFuture và cách xử lý bất đồng bộ đúng

Các thao tác `bind`, `connect`, `disconnect` và `close` đều có mô hình kết quả bất đồng bộ. Khi sử dụng API Netty, cần phân biệt:

- **Future success:** thao tác ở mức Channel/Netty hoàn tất theo contract.
- **Future failure:** thao tác gặp lỗi; xem `cause()` và điều phối close/retry phù hợp.
- **Future cancellation:** thao tác chưa chắc thành công và cần xử lý trạng thái terminal theo quy tắc của ứng dụng.
- **`closeFuture()`:** future riêng cho **vòng đời đóng Channel**, không phải bằng chứng mọi request đã hoàn thành.

Ví dụ connect client không block:

```java
ChannelFuture connecting = clientBootstrap.connect(remoteAddress);
connecting.addListener(future -> {
    if (future.isSuccess()) {
        Channel ch = ((ChannelFuture) future).channel();
        ch.writeAndFlush(initialRequest)
          .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
    } else {
        Throwable cause = future.cause();
        // Ghi log có giới hạn, đánh dấu trạng thái và lên lịch retry.
        // Đừng mở vòng lặp connect() liên tục ngay trong callback.
    }
});
```

Đoạn này là **snippet**: `clientBootstrap`, `remoteAddress` và `initialRequest` là các biến đã cấu hình phù hợp. Đừng giữ `ByteBuf` thuộc inbound auto-release để làm `initialRequest` ở callback khác khi chưa copy/retain.

**Anti-pattern:**

```java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // Sai: EventLoop có thể bị block hoặc gây lỗi bảo vệ deadlock.
    ctx.writeAndFlush("hello").syncUninterruptibly();
}
```

Thay bằng `ctx.writeAndFlush(...).addListener(...)`; bảo đảm có encoder cho kiểu message (ví dụ `StringEncoder`) trước đường outbound. Mỗi thao tác hoàn tất và callback có thể chạy sau khi ứng dụng đã nhận lệnh shutdown; vì vậy luôn kiểm tra state cần thiết.

## 9. Quan hệ giữa vòng đời Channel và TLS, pipeline, ByteBuf

### 9.1. Active TCP chưa đủ để coi TLS sẵn sàng

Với TCP + TLS, `channelActive()` thường liên quan đến **TCP transport** đã active; **TLS handshake** phải hoàn tất riêng trước khi trao đổi dữ liệu ứng dụng cần bảo vệ. `SslHandler` expose `handshakeFuture()` để xử lý bất đồng bộ:

```java
SslHandler ssl = ctx.pipeline().get(SslHandler.class);
ssl.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        // TLS handshake xong; có thể mở trạng thái "ready" của protocol.
    } else {
        ctx.close();
    }
});
```

Snippet giả định `SslHandler` đã được thêm vào pipeline đúng vị trí và handler gọi đoạn này ở thời điểm phù hợp. Đối với client TLS, cần xác minh certificate và hostname; đối với server, cấu hình certificate/private key hợp lệ và chính sách xác thực phù hợp. Một Channel active nhưng handshake TLS lỗi **không phải** kết nối ứng dụng an toàn.

Khi đóng kết nối TLS, cần lưu ý nghi thức đóng TLS (ví dụ `close_notify`) cùng hạn chờ và lỗi mạng; đừng tự cho rằng thao tác close ở TCP đồng nghĩa mọi tầng đã hoàn tất exchange ứng dụng.

### 9.2. ByteBuf ownership có thể cắt ngang callback close

Trong TCP pipeline, `ByteBuf` inbound có thể là dữ liệu từ socket hoặc frame do decoder tạo. `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release message inbound sau callback. Nếu muốn echo hoặc gửi tiếp **cùng buffer** ra outbound:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf inbound) {
    // Retain một reference cho outbound trước khi inbound auto-release.
    ctx.writeAndFlush(inbound.retain())
       .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

Nếu giữ `ByteBuf` cho tác vụ async xảy ra sau `channelRead0`, cần `copy()` hoặc `retain()`, release đúng một lần ở consumer và xử lý nhánh task bị từ chối. Khi đóng channel lúc outbound vẫn đang pending, các write có thể thành công hoặc thất bại tùy thời điểm; không giữ buffer thêm vô hạn để chờ đóng.

**Không có quan hệ 1:1** giữa sự kiện `channelRead()` và business message trên TCP. Phải sử dụng framing decoder (length-prefix, delimiter...) trước khi gắn logic request/response hoặc lifecycle timeout. UDP giữ ranh giới datagram nhưng không bảo đảm delivery.

### 9.3. ChannelGroup và dọn tài nguyên

Nếu server quản lý hàng nghìn connection, cleanup bao gồm:

- Dữ liệu session/token/attributes gắn với channel.
- Listener của future và scheduled timeout; tránh giữ tham chiếu đến Channel đã đóng.
- Request in-flight, pending outbound response và task worker chưa kết thúc.
- `ByteBuf` retain/copy thuộc các consumer.
- Đăng ký channel trong registry hoặc `ChannelGroup`, metrics open/close.
- TLS session, timer heartbeat và logic reconnect phía client nếu có.

Một callback `channelInactive` là chỗ **thường thích hợp** để bắt đầu cleanup state per-channel, nhưng cần cleanup idempotent vì một request còn có thể timeout hoặc worker callback hoàn tất sau khi channel đã đóng. Không giả định `channelInactive` được gọi nếu Channel chưa từng active thành công.

## 10. Backpressure, timeout và reconnect quanh vòng đời

### 10.1. Writable không đồng nghĩa connected hoặc khỏe mạnh

`channel.isWritable()` liên quan đến khả năng ghi theo trạng thái outbound; nó không phải một phép kiểm tra reachability của peer. Một TCP connection có thể active nhưng `isWritable()==false` do outbound pending bytes vượt watermark. Ngược lại, giá trị writable cũng không xác nhận peer đã nhận dữ liệu.

Với TCP server, có thể cấu hình:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Khi pending outbound vượt ngưỡng cao, `channelWritabilityChanged()` có thể phát tín hiệu cần giảm tải. Đó **không phải hard cap** của toàn bộ heap/direct memory và không tự chặn producer. Kết hợp bounded queue, giới hạn request in-flight, phản ứng với client đọc chậm và timeout.

### 10.2. Timeout phải phản ánh giai đoạn kết nối

| Giai đoạn | Ví dụ vấn đề | Cơ chế phù hợp |
| --- | --- | --- |
| TCP connect | Peer không phản hồi thiết lập kết nối. | `CONNECT_TIMEOUT_MILLIS` phía client. |
| TLS handshake | Socket active nhưng handshake không hoàn tất. | Handshake future và TLS timeout. |
| Idle connection | Peer ngừng đọc/ghi trong thời gian dài. | `IdleStateHandler`/heartbeat phù hợp. |
| Request response | DB hoặc peer xử lý quá chậm. | Deadline của ứng dụng, request ID, timeout và cleanup. |
| Shutdown/draining | Request còn đang xử lý khi server dừng. | Deadline cho drain, close future, xử lý task còn treo. |

Timer của Netty cũng cần EventLoop chạy; **chặn EventLoop bằng `Thread.sleep()`, JDBC sync hoặc `Future.get()` sẽ khiến cả timer đến muộn**.

### 10.3. Reconnect phải dùng Channel mới

Khi TCP client bị đóng do peer reset hoặc network failure:

1. Xác định **loại lỗi** và trạng thái nghiệp vụ; quyết định có nên reconnect hay không.
2. Hủy/hoàn tất những request pending trên Channel cũ; không giữ chúng vô thời hạn.
3. Tạo **Channel mới** bằng `Bootstrap.connect()`, dùng EventLoopGroup còn hoạt động.
4. Áp dụng backoff có jitter và giới hạn retry để tránh “thác kết nối” khi server phục hồi.
5. Thực hiện TLS handshake/xác thực/khôi phục session theo protocol mới.
6. Retry các operation an toàn theo tính idempotency và sử dụng request ID nếu cần.

Không gọi `connect()` lần nữa trên Channel TCP đã đóng. Không tạo lại một `NioEventLoopGroup` cho mỗi lần retry rồi quên shutdown; nhóm loop có thể sống suốt vòng đời client và cấp nhiều Channel kế tiếp nhau.

## 11. Kiểm thử bằng EmbeddedChannel và socket thật

### 11.1. EmbeddedChannel để kiểm thử callback và ownership

`EmbeddedChannel` có thể kiểm tra phản ứng của handler khi Channel đóng mà không mở TCP socket. Ví dụ JUnit 5:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class ChannelCloseHandlerTest {
    @Test
    void firesInactiveWhenOpenChannelCloses() {
        AtomicBoolean inactiveCalled = new AtomicBoolean(false);

        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelInactive(ChannelHandlerContext ctx) {
                    inactiveCalled.set(true);
                    ctx.fireChannelInactive();
                }
            }
        );

        assertTrue(channel.isOpen());
        channel.close();
        channel.runPendingTasks();
        assertFalse(channel.isOpen());
        assertTrue(inactiveCalled.get());

        channel.finishAndReleaseAll();
    }
}
```

Test minh họa một Channel đã active được đóng và handler nhận sự kiện inactive. Với test đặc thù hơn, kiểm tra cleanup một lần, future failure khi write sau close, cancellation của timer và release `ByteBuf`.

**Giới hạn quan trọng:** `EmbeddedChannel` **không** tạo listening TCP socket, không thực hiện TCP handshake thật, không mô phỏng UDP peer association của kernel hoặc TLS transport thực. Không lấy kết quả `EmbeddedChannel.bind()/disconnect()` để kết luận socket behavior của `NioSocketChannel` hay `NioDatagramChannel`.

### 11.2. Integration test TCP bind → connect → close

Đoạn sau kiểm tra một **vòng đời socket thật trên loopback**, dùng cổng local `0` để OS tự chọn, không dựa vào cổng cố định đang rảnh:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TcpLifecycleIntegrationTest {
    @Test
    void bindsConnectsAndCloses() throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(1);
        Channel listener = null;
        Channel client = null;
        CountDownLatch accepted = new CountDownLatch(1);

        try {
            listener = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelActive(ChannelHandlerContext ctx) {
                                accepted.countDown();
                                ctx.fireChannelActive();
                            }
                        });
                    }
                })
                .bind("127.0.0.1", 0).sync().channel();

            InetSocketAddress address =
                (InetSocketAddress) listener.localAddress();

            client = new Bootstrap()
                .group(workers)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInboundHandlerAdapter())
                .connect(address).sync().channel();

            assertTrue(accepted.await(5, TimeUnit.SECONDS));
            assertTrue(client.isActive());

            client.close().sync(); // Đóng client TCP Channel.
            assertFalse(client.isOpen());
            assertTrue(client.closeFuture().isDone());
        } finally {
            if (client != null) client.close().sync();
            if (listener != null) listener.close().sync();
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

Đoạn test cần dependency JUnit 5 và Netty 4.1.x tương thích. Client và accepted child trong ví dụ dùng chung worker group chỉ để giản lược số thread của test; với server/client ở các process thật, chúng có event loop và vòng đời riêng.

**Bổ sung test:** đóng listener nhưng giữ child một khoảng thời gian, xác minh policy ứng dụng; client connect tới port không có listener và xử lý future lỗi; đóng khi write còn pending; thử TLS handshake success/failure; đo lỗi khi reconnect với backoff; và kiểm tra ChannelGroup đóng toàn bộ child trong shutdown.

### 11.3. Integration test UDP có ý nghĩa hơn chỉ kiểm tra future

Với UDP, test trên loopback nên có **hai** `NioDatagramChannel` bind cổng 0, một endpoint gửi `DatagramPacket`, endpoint kia nhận và xác minh `sender()`/payload. Sau đó:

1. Gọi `connect(peer)` ở phía gửi.
2. Gửi `ByteBuf` với remote mặc định và xác nhận gói đến trong timeout.
3. Gọi `disconnect()` và xác minh Channel còn open/bound theo transport được kiểm thử.
4. Tiếp tục gửi datagram với recipient explicit.
5. Cuối cùng `close()` và kiểm tra `closeFuture()` hoàn tất.

Đây là test vòng đời và hành vi API trên OS cụ thể, **không phải bảo đảm delivery UDP trong mọi mạng**; cần timeout và tránh giả định callback luôn tới chính xác vào một mili-giây.

## 12. Các lỗi triển khai phổ biến

| Sai lầm | Biểu hiện | Cách sửa |
| --- | --- | --- |
| Gọi `bind()` rồi tưởng TCP server chỉ có một Channel | Không theo dõi child connection, đóng parent không dọn session. | Tách parent listener và child Channel; quản lý child riêng. |
| Gọi `connect()` TCP trong callback rồi `sync()` | EventLoop bị chặn hoặc Netty ném lỗi bảo vệ deadlock. | Dùng listener/callback; chỉ chờ blocking từ main/test thread. |
| Gọi `disconnect()` TCP để “đổi peer” | Channel đóng/không thể tái sử dụng. | Close Channel cũ, `Bootstrap.connect()` tạo Channel mới. |
| Tưởng `connect()` UDP xác nhận server còn sống | Send future thành công nhưng peer không nhận hoặc không chạy. | Định nghĩa ACK/heartbeat/timeout ứng dụng nếu cần. |
| Tưởng `closeFuture()` đợi ACK của request | Mất response hoặc retry tạo thao tác trùng. | Application ACK và idempotency. |
| Dùng `isActive()` làm bằng chứng TLS handshake đã xong | Gửi nghiệp vụ trước khi TLS/protocol ready. | Lắng nghe `SslHandler.handshakeFuture()` và state ứng dụng. |
| Gọi `writeAndFlush()` rồi release cùng `ByteBuf` | Use-after-release, crash hoặc corrupt buffer. | Chuyển ownership đúng; retain khi outbound chia sẻ input. |
| Quên release `DatagramPacket` tự giữ để xử lý async | Leak direct memory hoặc lỗi lifetime. | Copy/retain và release chính xác, hoặc xử lý trong callback. |
| Đóng connection nhưng worker task vẫn chạy | Response bị gửi nhầm/lỗi, session tồn đọng. | Check deadline/state và cleanup idempotent. |
| Đọc chậm nhưng vẫn tạo vô hạn response | Pending writes tăng, OOM/timeout. | Bounded queues, watermark, pause/resume có kiểm soát. |
| TCP server dùng `SO_BACKLOG` làm giới hạn connection | Hệ thống có nhiều client hơn kỳ vọng hoặc vẫn quá tải. | Backlog là queue accept; cần admission control cho active connections. |
| Dùng `EmbeddedChannel` kết luận semantics OS socket | Test logic pass nhưng integration thật lỗi. | Test socket thật theo từng transport/nền tảng. |

## 13. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành A — quan sát sự kiện TCP

Từ server ở mục 4 và client ở mục 5, thêm một `ChannelInboundHandlerAdapter` ghi log có giới hạn các sự kiện `channelRegistered`, `channelActive`, `channelInactive` và `channelUnregistered`. Thử: kết nối thành công, server đóng child, client chủ động đóng, connect tới port không lắng nghe, và đóng parent trước child. So event log với trạng thái `isOpen/isActive/isRegistered`; đừng giả định mọi trường hợp phải có chuỗi sự kiện giống nhau.

### Bài thực hành B — UDP connected/unconnected

Tạo hai UDP endpoint dùng `Bootstrap.bind(0)`. Gửi datagram không connect với recipient chỉ định; sau đó connect ở phía gửi, gửi `ByteBuf` không kèm recipient; disconnect và tiếp tục gửi `DatagramPacket`. Đo event/remote address, kiểm tra Channel có còn open và cuối cùng close. Bổ sung timeout: không nhận datagram không có nghĩa `writeAndFlush()` sẽ báo lỗi.

### Bài thực hành C — graceful shutdown

Quản lý child TCP Channels bằng `ChannelGroup`; xây thủ tục dừng server theo thứ tự: đóng listener, ngừng nhận request mới, chờ in-flight trong deadline, đóng child, dọn task/timeout/ByteBuf và shutdown EventLoopGroup. Thử đóng khi một client đọc rất chậm; đo pending outbound, số Channel còn mở và tỷ lệ response hoàn tất.

### Bài thực hành D — connection lifecycle với TLS

Gắn `SslHandler` vào pipeline TCP server/client với certificate hợp lệ trong môi trường test. Đo riêng **TCP connect latency** và **TLS handshake latency**; xác minh code không coi `channelActive` là đủ điều kiện để trao đổi dữ liệu ứng dụng. Thử handshake lỗi, timeout và close ở giai đoạn handshake.

### Câu hỏi tự kiểm tra

1. Sự khác nhau giữa `isOpen()`, `isRegistered()`, `isActive()` và `isWritable()` là gì?
2. Tại sao server TCP có parent listening Channel và nhiều child Channel?
3. `bind()` và `connect()` tác động lên địa chỉ local hay remote?
4. Với TCP client, có bắt buộc gọi `bind()` thủ công trước `connect()` không?
5. Vì sao `disconnect()` không phải giải pháp reconnect của TCP?
6. Half-close qua `shutdownOutput()` khác `close()` và `disconnect()` thế nào?
7. Vì sao UDP `connect()` không xác nhận rằng peer đang chạy?
8. Sau UDP `disconnect()`, khi gửi tới peer bất kỳ cần chỉ định địa chỉ bằng cách nào?
9. `closeFuture()` có chờ peer xác nhận request hoặc xử lý nghiệp vụ không?
10. Khi nào được gọi `ChannelFuture.sync()`, khi nào phải dùng listener?
11. `channelActive` có bảo đảm TLS handshake hoàn tất không?
12. Nếu một outbound buffer tham chiếu input của `SimpleChannelInboundHandler<ByteBuf>`, cần xử lý reference count ra sao?
13. Đóng listener TCP có đồng nghĩa mọi child được đóng trong cùng thời điểm không?
14. Vì sao cần kết hợp `EmbeddedChannel` với integration test trên socket thật?

**Ghi nhớ:** `bind`, `connect`, `disconnect` và `close` là các thao tác vòng đời **theo ngữ nghĩa của từng transport**. Trong TCP, parent listener và child connection khác nhau; trong UDP, socket có thể bind và gửi nhiều datagram mà không TCP-connect, và connect/disconnect chỉ quản lý peer association. Mọi thao tác đều cần kiểm tra future, cleanup tài nguyên và giữ EventLoop không bị chặn để hệ thống mạng bất đồng bộ hoạt động tin cậy.
