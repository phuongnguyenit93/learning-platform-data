# Channel và lớp trừu tượng của kết nối hoặc điểm truyền tải

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ bằng Netty: hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, quản lý `ByteBuf` và reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Trọng tâm của chương **Kiến trúc Netty** là cách các thành phần này phối hợp. Trong đó, **`Channel` là điểm tựa của hầu hết thao tác I/O**: ứng dụng đọc dữ liệu, ghi phản hồi, truy cập địa chỉ, theo dõi trạng thái và đóng tài nguyên thông qua một đối tượng thống nhất.

Bài học trả lời câu hỏi: **`Channel` biểu diễn kết nối hay điểm truyền tải nào, và vì sao cùng một API có thể phục vụ TCP server, TCP client và UDP?** Đồng thời, ta làm rõ ranh giới giữa `Channel`, socket của hệ điều hành, `EventLoop` và `ChannelPipeline` để tránh những sai lầm phổ biến khi viết ứng dụng bất đồng bộ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `io.netty.channel.Channel` là lớp trừu tượng cho một **đầu mối I/O** và không luôn tương đương với một kết nối TCP.
2. Phân biệt `ServerChannel` đang lắng nghe, `SocketChannel` của một kết nối TCP đã thiết lập, và `DatagramChannel` của UDP.
3. Đọc đúng `id()`, `parent()`, `localAddress()`, `remoteAddress()`, `isOpen()`, `isRegistered()` và `isActive()` của channel.
4. Hiểu quan hệ **một Channel – một ChannelPipeline – một EventLoop được gán** trong mô hình Netty NIO thông thường.
5. Sử dụng `ChannelFuture`, `write`, `flush`, `close` và sự kiện vòng đời mà không chặn `EventLoop`.
6. Nhận ra trách nhiệm quản lý `ByteBuf` và backpressure ở ranh giới channel.
7. Biết khi nào dùng TCP/UDP/`EmbeddedChannel` và cách kiểm tra hành vi thực tế.

## 2. Channel là gì?

`Channel` là một **giao diện (`interface`)** trong Netty, đại diện cho một thực thể có khả năng thực hiện các thao tác I/O như đăng ký với bộ điều phối sự kiện, nhận dữ liệu, gửi dữ liệu, bind, connect hoặc đóng, tùy loại transport. Một channel còn cung cấp:

- **Trạng thái và danh tính:** `id()`, `isOpen()`, `isActive()`, `isRegistered()`.
- **Địa chỉ:** `localAddress()`, `remoteAddress()`.
- **Cấu hình và bộ cấp phát:** `config()`, `alloc()`.
- **Đường xử lý sự kiện:** `pipeline()`.
- **Ngữ cảnh thực thi:** `eventLoop()` sau khi được đăng ký.
- **Tác vụ bất đồng bộ:** `write(...)`, `writeAndFlush(...)`, `bind(...)`, `connect(...)`, `close()`, với kết quả được biểu diễn qua `ChannelFuture` hoặc `ChannelPromise`.

Điểm quan trọng là **Channel không phải chính dữ liệu**. Dữ liệu truyền qua channel thường nằm trong `ByteBuf`, `ByteBufHolder` hoặc đối tượng message có kiểu phù hợp transport/pipeline. Channel giữ **ngữ cảnh để thực hiện I/O**, còn handler xử lý các message và sự kiện.

### So sánh Channel với socket của hệ điều hành

| Khía cạnh | Socket hệ điều hành | `Channel` của Netty |
|---|---|---|
| Bản chất | Tài nguyên giao tiếp mạng do kernel quản lý | Giao diện Java thống nhất bao quanh một đầu mối I/O |
| Giao thức | Socket TCP, UDP và các kiểu khác | Nhiều hiện thực: TCP server/client, UDP, local transport, channel kiểm thử |
| Hoạt động | Các system call/primitive như `bind`, `connect`, `send`, `recv` | API bất đồng bộ, futures, pipeline và event-loop integration |
| Xử lý dữ liệu | Byte stream hoặc datagram tại tầng socket | Message di chuyển qua `ChannelPipeline`, có thể được codec biến đổi |
| Vòng đời | Socket được mở, bind, connect/listen, đóng | Thêm trạng thái registered/active và các sự kiện handler |
| Quan hệ một-một | Tùy loại socket | Nhiều channel dựa trên socket; `EmbeddedChannel` không cần socket mạng thật |

Trong ví dụ TCP NIO, một `NioSocketChannel` thường bao quanh một Java NIO `SocketChannel` và một kết nối TCP. Nhưng **không được định nghĩa `Channel` là “một kết nối TCP”**: `NioServerSocketChannel` là điểm **lắng nghe** nhiều kết nối; `NioDatagramChannel` là điểm **gửi/nhận datagram** UDP; `EmbeddedChannel` chạy pipeline trong bộ nhớ phục vụ kiểm thử.

## 3. Ba loại Channel dễ gặp trong ứng dụng mạng

```mermaid
flowchart LR
    subgraph Server["Máy chủ TCP"]
      L["NioServerSocketChannel<br/>bind và lắng nghe"]
      A["NioSocketChannel A<br/>kết nối với client A"]
      B["NioSocketChannel B<br/>kết nối với client B"]
      L -. "accept" .-> A
      L -. "accept" .-> B
    end
    CA["TCP client A<br/>NioSocketChannel"] <-->|"TCP stream A"| A
    CB["TCP client B<br/>NioSocketChannel"] <-->|"TCP stream B"| B
    U["NioDatagramChannel UDP<br/>một endpoint local"] -. "nhận/gửi datagram<br/>đến nhiều peer" .- V["Các peer UDP"]
```

| Channel điển hình | Vai trò | `parent()` | `remoteAddress()` |
|---|---|---|---|
| `NioServerSocketChannel` | Lắng nghe kết nối TCP tại địa chỉ local | Thường `null` | Thường `null`: không có một peer cố định |
| `NioSocketChannel` ở phía server | Child channel ứng với **một kết nối đã accept** | Trỏ tới server channel cha | Endpoint của client tương ứng |
| `NioSocketChannel` ở phía client | Channel TCP do client chủ động connect | Thường `null` | Endpoint server sau khi kết nối |
| `NioDatagramChannel` | Endpoint nhận/gửi datagram UDP | Thường `null` | Thường `null` nếu chỉ bind; có peer mặc định nếu UDP đã `connect` |
| `EmbeddedChannel` | Channel ảo để kiểm thử handler/pipeline | Không phải server child TCP thật | Không phải socket mạng thực |

Từ đây có hai kết luận:

**Thứ nhất:** mỗi kết nối TCP đến server có **child channel riêng**, pipeline riêng và trạng thái riêng. Listening channel không chứa tất cả inbound/outbound data của các client trong một buffer duy nhất. Muốn log, ghi trả lời hay đóng **một client**, phải thao tác trên child channel của client đó.

**Thứ hai:** UDP không cần tạo một channel mới cho mỗi peer. Một UDP channel có thể bind một cổng và xử lý datagram từ nhiều địa chỉ nguồn; địa chỉ peer của **từng gói** được lấy từ `DatagramPacket.sender()`, không thể chỉ suy ra từ `channel.remoteAddress()`.

### ServerBootstrap và Bootstrap khởi tạo loại Channel nào?

- `ServerBootstrap` dành cho server stream-oriented, ví dụ TCP. `.channel(NioServerSocketChannel.class)` xác định loại **listening channel**.
- `.childHandler(...)` cấu hình pipeline cho **các child channel** được accept. `.handler(...)` của `ServerBootstrap` cấu hình pipeline của **listening channel**; hai nơi có vai trò khác nhau.
- `Bootstrap` dành cho client TCP hoặc điểm UDP, ví dụ `.channel(NioSocketChannel.class)` hoặc `.channel(NioDatagramChannel.class)`.
- Một `ChannelInitializer` thường dùng để thêm các handler vào pipeline của channel mới. Các channel độc lập có thể dùng cùng loại handler nhưng state theo kết nối nên nằm đúng trong handler/channel tương ứng.

## 4. Bên trong một Channel: những thành phần liên quan

```mermaid
flowchart TB
    A["Channel<br/>id / state / addresses / config"] --> E["EventLoop<br/>lịch xử lý I/O và task"]
    A --> P["ChannelPipeline<br/>chuỗi handler của channel"]
    A --> T["Transport implementation<br/>NIO / native / local / embedded"]
    P --> H1["Inbound handlers<br/>read / active / exception"]
    P --> H2["Outbound handlers<br/>write / flush / connect"]
    H1 <--> H2
    T --> K["OS socket hoặc transport tương ứng"]
```

### `ChannelPipeline`: luồng xử lý nằm cạnh Channel

`channel.pipeline()` trả về pipeline **thuộc channel đó**, nơi có `ChannelHandler` và `ChannelHandlerContext`. Pipeline cho phép phối hợp:

- Inbound: nhận byte/dữ liệu, decode, xác thực, xử lý request.
- Outbound: encode response, áp dụng TLS/transform rồi chuyển dữ liệu đến transport.
- Sự kiện trạng thái: `channelRegistered`, `channelActive`, `channelInactive`, `channelWritabilityChanged`, `exceptionCaught`.

Một channel có **một pipeline** nhưng pipeline có thể chứa nhiều handler. Không nên dùng cùng một đối tượng handler có state giữa nhiều channel nếu handler không được thiết kế `@Sharable` và an toàn cho việc chia sẻ.

### `EventLoop`: ai thực thi sự kiện của Channel?

Trong transport NIO thường gặp, một channel sau khi được đăng ký được gắn với một `EventLoop`; một event loop có thể quản lý **nhiều channel**. Các callback I/O của channel chạy tuần tự trên event loop tương ứng, trừ trường hợp người lập trình chủ động gắn handler với một `EventExecutorGroup` khác.

Mô hình này tránh cần một thread cho mỗi kết nối. Đổi lại, **handler chặn event loop sẽ làm trễ những channel khác cùng sử dụng event loop đó**. Ví dụ: không gọi `Thread.sleep`, truy vấn DB đồng bộ lâu, đọc file kiểu blocking, `future.sync()` hoặc `future.await()` ngay trong handler event loop.

### `ChannelConfig`, allocator và thuộc tính

- `channel.config()` quản lý tùy chọn liên quan transport và I/O, như `AUTO_READ` và write-buffer watermark.
- `channel.alloc()` cung cấp `ByteBufAllocator` cho channel. Việc dùng pooled/direct `ByteBuf` có thể giảm cấp phát nhưng yêu cầu quản lý vòng đời đúng.
- `channel.attr(AttributeKey<T>)` cho phép gắn metadata riêng theo channel, chẳng hạn mã kết nối hoặc thông tin phiên đã xác thực. Không nên dùng attributes để thay thế cho mọi state của ứng dụng; giới hạn dữ liệu giữ trong đó và dọn dẹp khi đóng kết nối.
- `channel.id()` trả về `ChannelId`, tiện để tương quan log. Đây không phải IP, port hoặc định danh người dùng đã xác thực.

## 5. Trạng thái Channel: open, registered và active khác nhau

Ba phương thức thường bị hiểu nhầm:

| Phương thức | Câu hỏi mà nó trả lời | Không được suy diễn |
|---|---|---|
| `isOpen()` | Channel còn mở ở tầng transport/Netty hay đã đóng? | Mở không có nghĩa đã kết nối tới peer |
| `isRegistered()` | Channel đã được đăng ký với `EventLoop` chưa? | Đã registered không có nghĩa TCP handshake đã hoàn thành |
| `isActive()` | Channel đã ở trạng thái hoạt động theo định nghĩa của transport chưa? | Active không có nghĩa peer đang đọc đủ nhanh hoặc message đã xử lý |

Ví dụ thường gặp:

1. Một `NioSocketChannel` mới tạo chưa connect có thể còn open nhưng chưa active.
2. Sau khi TCP client kết nối thành công, channel trở thành active.
3. Với server TCP, listening channel active khi đã bind/listen thành công, dù chưa có client nào.
4. Với UDP, channel có thể active sau bind, mặc dù không có kết nối TCP nào.

Trạng thái chính xác phụ thuộc **loại Channel** và thời điểm trong vòng đời. Đừng dùng `isActive()` như bằng chứng rằng một giao dịch nghiệp vụ đã hoàn thành.

### Chuỗi sự kiện vòng đời thường thấy

```text
Khởi tạo Channel / gắn handler vào pipeline
                 |
                 v
      Channel đăng ký EventLoop
      -> channelRegistered(...)
                 |
                 v
       Bind hoặc connect thành công
      -> channelActive(...)
                 |
                 v
      channelRead(...) / channelReadComplete(...)
      channelWritabilityChanged(...)
      userEventTriggered(...)
                 |
                 v
      Kết nối/socket ngừng hoạt động
      -> channelInactive(...)
                 |
                 v
      Hủy đăng ký khi phù hợp
      -> channelUnregistered(...)
```

Đây là **luồng minh họa**, không phải cam kết rằng mọi channel đều đi qua đúng số lần và thứ tự sự kiện trên. `handlerAdded` và `handlerRemoved` còn phụ thuộc thời điểm gắn/tháo handler; lỗi kết nối hoặc đóng sớm cũng làm thay đổi chuỗi callback.

`channelInactive` chỉ ra transport không còn active theo định nghĩa channel. Khi channel đóng, **`closeFuture()`** là cách thuận tiện để được thông báo thao tác đóng đã hoàn tất:

```java
channel.closeFuture().addListener((ChannelFutureListener) future -> {
    System.out.println("Channel closed: " + future.channel().id());
});
```

Không dùng `channel.isOpen()` để thăm dò liên tục trong vòng lặp blocking; nên phản ứng theo event/future.

## 6. API thường dùng trên Channel

| Nhóm | API | Ý nghĩa thực tế |
|---|---|---|
| Danh tính | `id()` | Định danh channel để ghép log |
| Quan hệ | `parent()` | Channel cha, thường có với TCP child đã accept |
| Địa chỉ | `localAddress()` / `remoteAddress()` | Endpoint mà transport nhìn thấy; giá trị có thể `null` |
| Trạng thái | `isOpen()` / `isRegistered()` / `isActive()` | Ba khái niệm khác nhau |
| Cấu hình | `config()` | Tùy chọn transport, ví dụ `AUTO_READ` |
| Thực thi | `eventLoop()` | Context xử lý I/O và task sau registration |
| Pipeline | `pipeline()` | Handler inbound/outbound của channel |
| Gửi | `write(msg)` | Đưa message vào outbound pipeline; chưa nhất thiết yêu cầu flush |
| Đẩy ghi | `flush()` | Yêu cầu flush các ghi đang chờ |
| Gửi ngay | `writeAndFlush(msg)` | Viết rồi flush trong một thao tác |
| Đóng | `close()` / `closeFuture()` | Yêu cầu đóng bất đồng bộ / quan sát việc đóng |
| Áp lực ghi | `isWritable()` | Tín hiệu có thể ghi thêm theo trạng thái writability của Netty |
| Định lượng | `bytesBeforeUnwritable()` / `bytesBeforeWritable()` | Ước lượng mức byte còn trước khi đổi trạng thái writable |

Có những API khác như `bind`, `connect`, `disconnect`, `deregister`, `read` và `newPromise`. **Không phải thao tác nào cũng có ý nghĩa hoặc được hỗ trợ giống nhau** đối với mọi transport. Chẳng hạn `connect` trên TCP liên quan bắt tay kết nối; với UDP nó chỉ thiết lập peer mặc định theo cơ chế datagram và không có TCP handshake.

## 7. Địa chỉ local, remote và quan hệ parent

Với một client TCP kết nối trực tiếp tới server, giả sử:

```text
Client local  = 127.0.0.1:53000
Client remote = 127.0.0.1:8080

Server listener local  = 127.0.0.1:8080
Server listener remote = null

Server child local  = 127.0.0.1:8080
Server child remote = 127.0.0.1:53000
```

Những giá trị này được quan sát từ **channel cụ thể**, không từ “toàn bộ server”. Cổng client `53000` chỉ là ví dụ; hệ điều hành thường cấp một ephemeral port khi connect.

`listener.parent()` thông thường là `null`; `serverChild.parent()` trỏ về listening server channel; `clientChannel.parent()` thường `null`. Một server có thể sở hữu nhiều child channels dùng chung cổng local, còn mỗi child có peer khác nhau.

Địa chỉ bind **`0.0.0.0:8080`** nghĩa là lắng nghe trên các giao diện IPv4 thích hợp. Nó không phải địa chỉ đích client nên kết nối; client cần IP/DNS thực sự có thể tiếp cận. Khi dùng TLS proxy, NAT hoặc load balancer, `remoteAddress()` thường phản ánh **peer mạng trực tiếp mà Channel nhìn thấy**, có thể là proxy, không nhất thiết là IP của người dùng cuối.

### Có phải channel luôn có đủ local và remote address?

Không. Trước hoặc trong quá trình `bind/connect`, địa chỉ có thể chưa sẵn sàng. Với listening channel TCP, `remoteAddress()` bình thường là `null`; UDP channel chỉ bind cũng có thể có `remoteAddress() == null`. Hãy log địa chỉ **sau future thành công** hoặc trong các callback vòng đời phù hợp, và xử lý trường hợp `null`.

## 8. Luồng sự kiện đi qua Pipeline như thế nào?

Trong Netty, **inbound** và **outbound** có chiều truyền khác nhau:

```text
TCP socket nhận byte
        |
        v
Pipeline HEAD --> Decoder --> BusinessHandler --> Pipeline TAIL
                 (inbound)     (inbound)

Ứng dụng gọi channel.writeAndFlush(response)
        |
        v
Pipeline TAIL --> Encoder --> SSL/TLS handler --> Pipeline HEAD --> transport
                 (outbound)    (outbound)
```

Đây là sơ đồ khái niệm: outbound handler có thể biến đổi dữ liệu, và thực tế handler như `SslHandler` có khả năng tham gia cả inbound lẫn outbound.

**`Channel.writeAndFlush(msg)` và `ctx.writeAndFlush(msg)` khác điểm bắt đầu truyền outbound:**

- `channel.writeAndFlush(msg)` bắt đầu từ **đuôi pipeline**, đi ngược qua các outbound handler liên quan.
- `ctx.writeAndFlush(msg)` bắt đầu từ **vị trí `ChannelHandlerContext` hiện tại** và đi ngược tới các outbound handler trước nó.
- Nếu một encoder được đặt **sau** vị trí context, gọi `ctx.writeAndFlush` từ context đó có thể **bỏ qua encoder**. Đó là nguyên nhân phổ biến gây gửi sai kiểu message hoặc codec không chạy.

Tương tự, `ctx.fireChannelRead(msg)` chuyển tiếp inbound message từ context hiện tại tới các handler phía sau, còn gọi `ctx.channel().pipeline().fireChannelRead(msg)` phát sự kiện từ đầu inbound pipeline. Tránh tùy tiện phát lại sự kiện từ đầu nếu logic không cần.

### `write` và `flush` không phải hai cách diễn đạt của cùng thao tác

`write(msg)` cho phép xếp một message vào outbound mà **chưa flush ngay**. `flush()` yêu cầu Netty đẩy các ghi đang chờ qua transport theo khả năng hiện tại. `writeAndFlush(msg)` kết hợp hai thao tác.

Với dữ liệu nhỏ gửi liên tiếp, code thường gom nhiều `write` rồi `flush` một lần:

```java
channel.write(first);
channel.write(second);
ChannelFuture result = channel.writeAndFlush(third);
result.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        System.err.println("Write failed: " + future.cause());
    }
});
```

**Future thành công không xác nhận phía nhận đã xử lý nghiệp vụ.** Nó chỉ cho biết thao tác ghi theo transport đã hoàn tất ở phía Netty; dữ liệu TCP có thể còn đang được truyền hoặc đang chờ ứng dụng peer đọc. Nếu nghiệp vụ cần xác nhận, hãy có **ACK tầng ứng dụng**.

## 9. Ví dụ đầy đủ: một listener, một server child, một client channel

Để quan sát sự khác biệt giữa các channel, chương trình sau:

1. Khởi tạo TCP server trên IPv4 loopback với port `0` để hệ điều hành cấp một cổng khả dụng.
2. Tạo TCP client kết nối tới cổng vừa được chọn.
3. Log `id`, loại channel, `parent`, trạng thái và hai địa chỉ từ cả ba phía.
4. Gửi `ByteBuf` có chuỗi `"xin chao Netty"` từ client; server child phản hồi lại trên **chính channel đó**.
5. Chờ tối đa 5 giây tại luồng `main` để nhận echo rồi đóng các channel và `EventLoopGroup`.

Ví dụ viết cho API **Netty 4.1.x**. Đặt trong `ChannelArchitectureDemo.java` của dự án có dependency Netty:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ChannelArchitectureDemo {
    private static void logChannel(String role, Channel channel) {
        Channel parent = channel.parent();
        System.out.printf(
            "%s | type=%s | id=%s | parent=%s%n" +
            "  open=%s registered=%s active=%s%n" +
            "  local=%s remote=%s thread=%s%n",
            role,
            channel.getClass().getSimpleName(),
            channel.id().asShortText(),
            parent == null ? "none" : parent.id().asShortText(),
            channel.isOpen(),
            channel.isRegistered(),
            channel.isActive(),
            channel.localAddress(),
            channel.remoteAddress(),
            Thread.currentThread().getName()
        );
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup(1);
        EventLoopGroup clientGroup = new NioEventLoopGroup(1);

        CountDownLatch echoReceived = new CountDownLatch(1);
        Channel serverListener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline().addLast(new ServerEchoHandler());
                    }
                });

            // Bind 127.0.0.1:0: hệ điều hành tự chọn cổng server.
            serverListener = server
                .bind(new InetSocketAddress("127.0.0.1", 0))
                .sync()  // Chờ trong main; không gọi trong handler.
                .channel();

            logChannel("server LISTENER", serverListener);

            Bootstrap bootstrap = new Bootstrap()
                .group(clientGroup)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline().addLast(
                            new ClientReplyHandler(echoReceived)
                        );
                    }
                });

            client = bootstrap
                .connect(serverListener.localAddress())
                .sync()
                .channel();

            logChannel("client", client);

            // Tạo ByteBuf để gửi. Quyền sở hữu chuyển vào outbound pipeline.
            client.writeAndFlush(
                Unpooled.copiedBuffer("xin chao Netty", CharsetUtil.UTF_8)
            ).sync();

            if (!echoReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Echo not received in time");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (serverListener != null) {
                serverListener.close().syncUninterruptibly();
            }
            clientGroup.shutdownGracefully().syncUninterruptibly();
            workerGroup.shutdownGracefully().syncUninterruptibly();
            bossGroup.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class ServerEchoHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            logChannel("server CHILD", ctx.channel());
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object message) {
            // Đưa lại đúng message nhận được vào outbound pipeline.
            // Không tự release message sau khi đã chuyển quyền sở hữu.
            ctx.channel().writeAndFlush(message).addListener(
                ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
            );
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    private static final class ClientReplyHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final CountDownLatch received;

        ClientReplyHandler(CountDownLatch received) {
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf data) {
            System.out.println("client received: " +
                data.toString(CharsetUtil.UTF_8));
            received.countDown();

            // SimpleChannelInboundHandler tự release inbound ByteBuf mặc định.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

Một lần chạy có thể cho kết quả tương tự (port, id, tên thread và thứ tự dòng sẽ khác):

```text
server LISTENER | type=NioServerSocketChannel | id=7bdb8a24 | parent=none
  open=true registered=true active=true
  local=/127.0.0.1:45327 remote=null thread=main

server CHILD | type=NioSocketChannel | id=5c01d9e2 | parent=7bdb8a24
  open=true registered=true active=true
  local=/127.0.0.1:45327 remote=/127.0.0.1:54132 thread=nioEventLoopGroup-...

client | type=NioSocketChannel | id=6a2f13b1 | parent=none
  open=true registered=true active=true
  local=/127.0.0.1:54132 remote=/127.0.0.1:45327 thread=main

client received: xin chao Netty
```

Quan sát:

- Listening channel và server child **cùng local port** nhưng có `id()` khác nhau; listener có `parent() == null`, child có parent trỏ về listener.
- Client có local ephemeral port khác cổng server; `remoteAddress()` trên server child khớp endpoint client trong trường hợp loopback trực tiếp.
- Callback `channelActive` của server child chạy trên worker event loop. Phần log từ `main` có thể hiển thị trước hoặc sau log event loop; **không được dựa vào thứ tự in giữa các thread** để suy luận quan hệ thời gian tổng quát.
- `ServerEchoHandler` sử dụng `ChannelInboundHandlerAdapter`: khi nhận `ByteBuf`, nó chuyển **chính message** cho outbound pipeline, vì vậy không tự `release` nữa. `ClientReplyHandler` dùng `SimpleChannelInboundHandler<ByteBuf>` và tự giải phóng message nhận sau khi `channelRead0` trả về theo mặc định.
- `sync()` và `CountDownLatch.await(...)` chỉ xuất hiện trong `main` để giữ demo dễ theo dõi. **Không gọi các thao tác chờ blocking đó trong callback event loop.**

Ví dụ gửi một chuỗi rất ngắn nên đọc được trọn vẹn trong một lần nhận thường xảy ra, nhưng **TCP không giữ ranh giới message**: một lần `write` có thể tạo nhiều lần `read`, hoặc nhiều lần ghi được gộp. Khi viết giao thức thực, dùng `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder` hoặc codec framing phù hợp trước handler nghiệp vụ.

## 10. ChannelFuture: lệnh bất đồng bộ hoàn tất ra sao?

Trong Netty, phần lớn thao tác I/O trả về một `ChannelFuture` ngay lập tức. Future cho biết công việc **đã hoàn tất hay chưa**, **thành công hay lỗi**, và gắn với channel của tác vụ.

Ví dụ khởi tạo client mà không chặn event loop:

```java
ChannelFuture future = bootstrap.connect("127.0.0.1", 8080);

future.addListener((ChannelFutureListener) result -> {
    if (!result.isSuccess()) {
        System.err.println("Connect failed: " + result.cause());
        return;
    }

    Channel channel = result.channel();
    System.out.println("Connected: " + channel.remoteAddress());

    channel.writeAndFlush(
        Unpooled.copiedBuffer("hello", CharsetUtil.UTF_8)
    ).addListener((ChannelFutureListener) writeResult -> {
        if (!writeResult.isSuccess()) {
            System.err.println("Write failed: " + writeResult.cause());
            writeResult.channel().close();
        }
    });
});
```

Đoạn này giả định `bootstrap` đã được cấu hình `group`, loại channel và handler.

Có ba lớp thành công cần tách biệt:

| Mốc | Bằng chứng | Chưa chứng minh |
|---|---|---|
| `connectFuture.isSuccess()` | Client thiết lập được kết nối theo transport | Server đã xử lý yêu cầu nghiệp vụ |
| `writeFuture.isSuccess()` | Netty hoàn thành thao tác ghi theo transport | Ứng dụng phía peer đã đọc/giải mã message |
| Nhận ACK nghiệp vụ | Logic ứng dụng phía peer đã xác nhận theo giao thức bạn thiết kế | Không tự đảm bảo toàn bộ nghiệp vụ bền vững nếu không định nghĩa rõ ACK |

### Khi nào được dùng `sync()`?

Trong code bootstrap/test ở **thread ngoài event loop**, `sync()` có thể đơn giản hóa việc khởi động và tắt ứng dụng. Trong handler Netty, dùng listener/callback hoặc các cơ chế bất đồng bộ khác. Gọi `sync()` trên future chưa hoàn tất từ chính event loop có thể làm chết tiến trình xử lý sự kiện hoặc bị Netty phát hiện deadlock.

## 11. Channel, EventLoop và an toàn khi xử lý đồng thời

Với transport NIO:

```text
EventLoop thread #1:  Channel A, Channel C, Channel F
EventLoop thread #2:  Channel B, Channel D
EventLoop thread #3:  Channel E

Mỗi channel được gán một EventLoop trong suốt thời gian đăng ký thông thường.
Một EventLoop phục vụ nhiều channel, không sinh thread riêng cho từng kết nối.
```

**Thao tác bất đồng bộ không có nghĩa là miễn phí.** Nếu một handler cần nén một tệp lớn hoặc gọi hệ thống ngoài mất vài giây, sự kiện của nhiều channel trên cùng event loop có thể bị trì hoãn.

Một số nguyên tắc:

- Giữ callback `channelRead` và `channelActive` ngắn; decode và validate theo giới hạn hợp lý.
- Nếu công việc có thể chặn, đưa ra executor phù hợp, quản lý giới hạn task/queue, rồi đưa kết quả trở lại event loop khi cần thao tác state của channel.
- Có thể gửi yêu cầu ghi channel từ thread ngoài; tuy vậy, logic truy cập state riêng của handler nên được tuần tự hóa qua `channel.eventLoop().execute(...)` nếu cần bảo đảm thứ tự và không có race.
- Không gọi `channel.eventLoop()` trước khi channel được đăng ký rồi giả định nó luôn sẵn sàng.
- Không chia sẻ mutable state giữa handler của nhiều channel nếu chưa có cơ chế đồng bộ. `@Sharable` là cam kết của người viết handler, không tự làm code trở nên thread-safe.

Ví dụ đặt một tác vụ ngắn vào đúng event loop của channel đang registered:

```java
channel.eventLoop().execute(() -> {
    if (channel.isActive()) {
        System.out.println("On channel's event loop: " + channel.id());
    }
});
```

Với tác vụ cần hẹn giờ, dùng `eventLoop().schedule(...)` thay cho `Thread.sleep(...)` trong handler. Tác vụ hẹn giờ cũng chạy trên event loop, nên nội dung tác vụ vẫn phải ngắn và không blocking.

## 12. Channel và quản lý ByteBuf/reference counting

Netty dùng `ByteBuf` để đọc/ghi byte hiệu quả. Một `ByteBuf` có thể dùng bộ nhớ ngoài heap (direct memory) và cơ chế **reference counting**. Khi thấy `Channel.writeAndFlush(msg)`, hãy hỏi: **ai đang sở hữu message này trước và sau lời gọi?**

Tình huống điển hình:

```java
// Tạo message mới rồi chuyển quyền sở hữu cho outbound pipeline.
ByteBuf payload = channel.alloc().buffer();
payload.writeBytes(new byte[] { 1, 2, 3, 4 });

channel.writeAndFlush(payload).addListener(
    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
);
// Không tự release payload ở đây: pipeline đang chịu trách nhiệm.
```

Nếu vẫn cần giữ nội dung để xử lý tiếp sau khi ghi, đừng tùy tiện dùng lại một tham chiếu có thể đã bị release. Hãy tạo bản copy hoặc `retain()` trước khi chuyển quyền sở hữu, sau đó `release()` cân bằng khi việc dùng thêm kết thúc.

Với inbound:

- `ChannelInboundHandlerAdapter` **không tự release** inbound message trong `channelRead`. Handler phải chuyển tiếp bằng `ctx.fireChannelRead(msg)`, chuyển quyền sở hữu tới nơi khác đúng cách, hoặc `ReferenceCountUtil.release(msg)` nếu xử lý và tiêu thụ xong.
- `SimpleChannelInboundHandler<ByteBuf>` mặc định **tự release** message đã được xử lý ở cuối `channelRead0`. Nếu chuyển dữ liệu đó sang tác vụ bất đồng bộ, cần `retain` hoặc copy trước khi callback trả về.
- Một số codec chuyển `ByteBuf` thành message cấp cao. Quyền sở hữu và quy tắc release phụ thuộc codec/handler cụ thể.

Các lỗi như `IllegalReferenceCountException` thường xuất hiện khi một message bị release quá sớm hoặc hai lần. Ngược lại, thiếu release làm **rò rỉ direct memory** dù đối tượng Java nhỏ.

## 13. Channel và backpressure: vì sao không thể ghi vô hạn?

Khi client đọc chậm hoặc mạng nghẽn, dữ liệu outbound có thể tích tụ. Netty cung cấp trạng thái `isWritable()` và sự kiện `channelWritabilityChanged` để ứng dụng điều tiết **tốc độ sản xuất dữ liệu**, tránh tạo hàng đợi không giới hạn.

Cấu hình watermark ví dụ cho **child TCP channel**:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Khi lượng pending outbound vượt ngưỡng cao, channel có thể chuyển sang không writable; khi lượng pending hạ xuống dưới ngưỡng thấp, writable trở lại. Đây là **ngưỡng điều tiết**, không phải giới hạn bộ nhớ cứng: `write(...)` không tự bị chặn nếu code bỏ qua `isWritable()`, và vẫn có các lớp buffer khác trong pipeline, TLS, ứng dụng, kernel.

Ví dụ handler chỉ minh họa tín hiệu:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        // Báo cho producer đang tạm dừng rằng nó có thể thử gửi tiếp.
        resumeProducerIfPaused();
    } else {
        // Dừng/giảm việc sinh message mới cho channel này.
        pauseProducer();
    }
    ctx.fireChannelWritabilityChanged();
}
```

Hai hàm `resumeProducerIfPaused()` và `pauseProducer()` là **pseudocode** dành cho producer thực tế; bạn phải tự cài đặt cách dừng nguồn đọc hoặc demand. Không gọi một vòng `while` vô hạn trong handler để “đợi channel writable” vì event loop cần chạy để tiếp tục đẩy dữ liệu và nhận sự kiện writable.

Với TCP proxy, khi **downstream channel** không writable, thường cần giảm hoặc tạm ngừng **inbound reads của upstream channel**; `setAutoRead(false)` tác động đến chiều đọc của chính channel được cấu hình. Tránh nhầm tắt `AUTO_READ` của downstream sẽ tự ngừng producer outbound.

## 14. DatagramChannel: cùng là Channel nhưng không có TCP stream

Đối với UDP, `NioDatagramChannel` cho một endpoint local và trao đổi **datagram**. Mỗi gói được biểu diễn bằng `DatagramPacket` (chứa `ByteBuf` và địa chỉ người gửi/người nhận). Một UDP channel đã bind **không nhất thiết có remote peer cố định**.

Ví dụ trích đoạn cấu hình UDP Netty:

```java
EventLoopGroup udpGroup = new NioEventLoopGroup(1);

Bootstrap udp = new Bootstrap()
    .group(udpGroup)
    .channel(NioDatagramChannel.class)
    .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    DatagramPacket packet) {
            System.out.println("UDP channel local = " +
                ctx.channel().localAddress());
            System.out.println("Packet sender = " + packet.sender());

            ByteBuf reply = Unpooled.copiedBuffer(
                "ack", CharsetUtil.UTF_8
            );
            ctx.writeAndFlush(new DatagramPacket(reply, packet.sender()));
            // packet inbound được tự release sau channelRead0.
        }
    });

// Gọi từ thread khởi động, không phải handler event loop.
Channel udpChannel = udp.bind("127.0.0.1", 0).sync().channel();

// ... đóng udpChannel và udpGroup khi dừng ứng dụng.
```

Ví dụ là **trích đoạn**: cần imports cho `Bootstrap`, `ByteBuf`, `Channel`, `ChannelHandlerContext`, `DatagramPacket`, `NioDatagramChannel`, `EventLoopGroup`, `NioEventLoopGroup`, `Unpooled`, `CharsetUtil` và `SimpleChannelInboundHandler`, cùng logic xử lý lỗi/đóng tài nguyên khi triển khai thật.

Khác biệt quan trọng:

- **TCP:** một accepted child channel ứng với một kết nối byte stream; cần framing nếu muốn ranh giới message.
- **UDP:** một channel có thể nhận datagram từ nhiều sender; message giữ ranh giới datagram nhưng UDP không tự bảo đảm phân phối, thứ tự hay truyền lại.
- Gọi `connect` với UDP có thể đặt default peer cho socket UDP; **không** biến UDP thành TCP hoặc thực hiện handshake tương đương.
- `ChannelFuture` ghi UDP thành công không chứng minh datagram đã được peer nhận.

## 15. Channel không nhất thiết gắn với socket TCP/UDP thật

Netty có nhiều hiện thực transport. Chúng cùng áp dụng khái niệm `Channel` nhưng khác khả năng và điều kiện chạy.

| Hiện thực / họ transport | Dùng khi nào | Điểm cần lưu ý |
|---|---|---|
| `NioServerSocketChannel` / `NioSocketChannel` | TCP server/client dùng Java NIO | Phổ biến, chạy đa nền tảng được Java NIO hỗ trợ |
| `NioDatagramChannel` | UDP datagram | Mỗi gói có sender/recipient riêng |
| Native epoll/kqueue channels | Tận dụng transport native trên nền tảng hỗ trợ | Cần dependency/native runtime phù hợp; API và tính năng khả dụng phụ thuộc nền tảng |
| `LocalChannel` / `LocalServerChannel` | Giao tiếp nội bộ trong một JVM theo local transport Netty | Không phải socket TCP công khai qua mạng |
| `EmbeddedChannel` | Unit test handler/pipeline mà không mở TCP socket | Không tự mô phỏng đầy đủ kernel network, RTT, lỗi TCP |

`EmbeddedChannel` đặc biệt hữu ích khi kiểm thử decoder, encoder, handler và việc release message:

```java
EmbeddedChannel channel = new EmbeddedChannel(new LineBasedFrameDecoder(128));

try {
    boolean produced = channel.writeInbound(
        Unpooled.copiedBuffer("a\n", CharsetUtil.UTF_8)
    );
    if (!produced) {
        throw new AssertionError("Expected a decoded line");
    }

    ByteBuf frame = channel.readInbound();
    try {
        System.out.println(frame.toString(CharsetUtil.UTF_8)); // "a"
    } finally {
        frame.release();
    }
} finally {
    channel.finishAndReleaseAll();
}
```

Đoạn kiểm thử cần import `EmbeddedChannel`, `LineBasedFrameDecoder`, `Unpooled`, `ByteBuf` và `CharsetUtil`. `writeInbound(...)` mô phỏng gửi message **vào đầu inbound pipeline**; `readInbound()` lấy message phía cuối pipeline. Đây không phải `SocketChannel` kết nối với máy khác, nên không thể dùng nó để xác minh TCP handshake, bộ đệm kernel hay hiệu ứng mạng chậm.

## 16. Chẩn đoán theo đúng Channel

Khi xử lý lỗi, hãy log **channel đang liên quan** thay vì chỉ log tên dịch vụ. Bộ thông tin tối thiểu:

```text
channel.id()
channel.getClass().getSimpleName()
channel.parent()        // nếu có
channel.isOpen()
channel.isRegistered()
channel.isActive()
channel.isWritable()
channel.localAddress()
channel.remoteAddress()
Thread.currentThread().getName()
```

Trong hệ thống thực, bổ sung mã request/trace, thời điểm, exception, thời gian chờ và queue metrics; tránh log payload hoặc thông tin nhạy cảm. Một số triệu chứng có thể được định hướng như sau:

| Triệu chứng | Kiểm tra đúng đối tượng | Hướng phân tích |
|---|---|---|
| `remoteAddress() == null` tại server | Có đang log **listening channel** không? | Log trong accepted child ở `channelActive` |
| Một client lỗi nhưng các client khác vẫn chạy | `id` và `parent` của child nào? | Cô lập state và pipeline theo child |
| `isRegistered() == true` nhưng không nhận dữ liệu | `isActive()`, quá trình bind/connect và handler inbound | Registered chưa đảm bảo transport active |
| `writeAndFlush` không ra bytes mong muốn | Vị trí outbound handler, codec và kiểu message | Phân biệt `channel.write` với `ctx.write` |
| Server bị treo khi một handler xử lý lâu | EventLoop thread và tác vụ blocking | Chuyển việc blocking sang executor có giới hạn |
| Direct memory tăng | Reference count của inbound/outbound `ByteBuf` | Tìm leak, double release, queue giữ message |
| Bị tràn buffer khi client chậm | `isWritable()`, watermark, queue producer | Dừng/giảm tốc nguồn dữ liệu |
| UDP không có remote address | Channel chưa chọn peer mặc định | Đọc `DatagramPacket.sender()` |
| Một handler có state lẫn giữa các client | Handler instance có bị chia sẻ sai? | Mỗi channel tạo handler riêng hoặc dùng `@Sharable` đúng cách |

Khi nhận lỗi qua `exceptionCaught` hoặc `ChannelFuture.cause()`, ghi nhận **loại Channel và thời điểm vòng đời** giúp tìm nguyên nhân nhanh hơn chỉ ghi dòng “connection error”.

## 17. Thực hành và câu hỏi tự kiểm tra

### Bài thực hành A — Khám phá server/child/client

Chạy `ChannelArchitectureDemo`; đánh dấu ba channel trong log. Trả lời:

1. Listening channel có `remoteAddress()` không? Vì sao?
2. `parent()` của server child trỏ về đâu, và có giống `parent()` của TCP client không?
3. Server listener và accepted child có cùng `localAddress()` không? Chúng có cùng `id()` không?
4. Vì sao log trong `main` và log trong callback event loop có thể xuất hiện khác thứ tự?
5. Điều gì sẽ xảy ra nếu chuyển `.sync()` vào `channelRead(...)` và chờ chính write future của cùng event loop?

### Bài thực hành B — Quan sát pipeline

Thêm `LoggingHandler` vào pipeline của client và server child. Đặt một outbound encoder trước/ sau handler nghiệp vụ và so sánh lời gọi `ctx.writeAndFlush(...)` với `ctx.channel().writeAndFlush(...)`. Hãy tự giải thích **những outbound handler nào được đi qua** từ mỗi điểm bắt đầu. Sau đó đưa vào `LineBasedFrameDecoder` hoặc codec độ dài để đọc thông điệp có ranh giới rõ ràng.

### Bài thực hành C — So sánh transport

Tạo `NioDatagramChannel` trên loopback rồi gửi hai datagram từ hai peer khác nhau. Đọc `packet.sender()` của mỗi gói; kiểm tra vì sao `channel.remoteAddress()` có thể là `null`. Viết một test `EmbeddedChannel` cho một decoder, giải phóng `ByteBuf` đọc ra và so sánh những điều test **không thể** chứng minh so với thử nghiệm TCP thật.

### Câu hỏi nhanh kèm định hướng trả lời

- **Channel có phải luôn là một kết nối TCP?** Không. Listener, UDP endpoint và `EmbeddedChannel` đều là Channel.
- **Một EventLoop có thể phục vụ nhiều channel không?** Có. Vì vậy không chặn callback trên event loop.
- **Mỗi accepted TCP client có pipeline riêng không?** Có, pipeline thuộc child channel tương ứng.
- **`writeFuture.isSuccess()` chứng minh điều gì?** Netty hoàn tất thao tác ghi theo transport, chưa chứng minh peer xử lý nghiệp vụ.
- **`isWritable() == false` có tự cấm mọi `write` không?** Không. Producer phải tuân thủ backpressure.
- **Ai release inbound `ByteBuf` trong `SimpleChannelInboundHandler`?** Mặc định handler tự release sau `channelRead0` với message được nó nhận xử lý.

## 18. Tổng kết kiến trúc

**`Channel` đại diện cho một đầu mối truyền tải có danh tính, trạng thái, địa chỉ, cấu hình, pipeline và ngữ cảnh thực thi.** Ý nghĩa vật lý của đầu mối đó phụ thuộc transport: TCP listener, TCP connection, UDP endpoint hoặc channel kiểm thử.

Trong Netty, hãy suy nghĩ theo đường đi **Channel → EventLoop + ChannelPipeline → handlers → transport**, và luôn hỏi: **Đây là loại channel nào? Nó đã active chưa? Sự kiện chạy trên event loop nào? Message thuộc quyền sở hữu của ai?** Trả lời được bốn câu đó sẽ giúp thiết kế client/server bất đồng bộ, gắn codec/TLS, xử lý `ByteBuf`, điều tiết backpressure và kiểm thử chính xác mà không làm nghẽn event loop.
