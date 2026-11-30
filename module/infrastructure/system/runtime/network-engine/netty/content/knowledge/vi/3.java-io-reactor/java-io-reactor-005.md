# Mẫu Reactor và phân tách tiếp nhận với xử lý kết nối

## 1. Tại sao cần phân tách tiếp nhận và xử lý kết nối?

Hãy xét một TCP server có 30.000 thiết bị duy trì kết nối. Phần lớn thiết bị chờ dữ liệu; một số gửi thông điệp ngắn, một số gửi chậm và một số yêu cầu xử lý nghiệp vụ. Nếu server dành một luồng Java chỉ để chờ từng kết nối, chi phí thread, stack, chuyển ngữ cảnh và quản lý tài nguyên sẽ tăng theo số kết nối. Nếu một luồng vừa **accept** kết nối mới vừa trực tiếp chạy tác vụ nghiệp vụ lâu, việc tiếp nhận các kết nối tiếp theo có thể bị trì hoãn.

**Reactor** giải quyết bài toán điều phối I/O bằng cách **chờ tín hiệu một thao tác I/O đã sẵn sàng**, sau đó **phân phối sự kiện** cho handler thích hợp. Một luồng chạy vòng lặp sự kiện (*event loop*) có thể theo dõi nhiều socket. Với kiến trúc nhiều Reactor, ta có thể tách rõ:

- **Tiếp nhận kết nối (accept):** chờ trên socket lắng nghe, nhận các TCP socket mới.
- **Xử lý I/O của kết nối đã nhận:** theo dõi khả năng đọc/ghi của các socket đó, xử lý thông điệp qua pipeline.
- **Xử lý nghiệp vụ tốn thời gian:** khi cần, chuyển sang một executor riêng có kiểm soát tài nguyên để không chặn luồng I/O.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, đây là nền tảng để hiểu tại sao **ServerBootstrap** thường có hai **EventLoopGroup**, cách **Channel** được gán cho **EventLoop**, lý do **ChannelPipeline** nhận các sự kiện tuần tự trên một Channel, và vì sao việc chặn EventLoop làm tăng độ trễ của nhiều kết nối.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích mẫu Reactor dựa trên **I/O readiness** và vai trò của Java NIO **Selector**.
2. Vẽ luồng từ **listening socket → acceptor → worker EventLoop → ChannelPipeline → handler**.
3. Phân biệt **single Reactor**, **Reactor với nhóm xử lý nghiệp vụ**, và **nhiều Reactor với boss/worker**.
4. Cấu hình TCP server Netty có nhóm tiếp nhận và nhóm xử lý I/O; kiểm thử một pipeline bằng **EmbeddedChannel**.
5. Nhận diện lỗi chặn EventLoop, không giới hạn queue, đăng ký sai luồng, rò rỉ **ByteBuf** và thiếu backpressure.

## 2. Reactor hoạt động ở tầng nào?

### 2.1. Reactor nhận tín hiệu sẵn sàng, không nhận một kết quả nghiệp vụ hoàn tất

Trong Java NIO, **Selector** theo dõi các **SelectableChannel** đã được cấu hình non-blocking và đăng ký với nó. Mỗi đăng ký có **SelectionKey** chứa các thao tác quan tâm (*interest operations*) và các sự kiện đang sẵn sàng (*ready operations*).

Đối với TCP, các sự kiện quan trọng gồm:

| Tín hiệu Java NIO | Diễn giải | Phản ứng thường gặp |
| --- | --- | --- |
| **OP_ACCEPT** | ServerSocketChannel có kết nối chờ được chấp nhận | Gọi **accept()**, cấu hình socket mới và đăng ký xử lý I/O |
| **OP_CONNECT** | SocketChannel non-blocking sẵn sàng hoàn tất kết nối | Gọi **finishConnect()** theo đúng trạng thái |
| **OP_READ** | Socket có thể đọc mà không phải đợi theo cách blocking thông thường | Gọi **read()**, xử lý số byte thực nhận và trạng thái EOF |
| **OP_WRITE** | Socket có khả năng nhận thêm dữ liệu vào bộ đệm gửi | Thử ghi dữ liệu còn tồn; bỏ quan tâm OP_WRITE nếu không có gì cần ghi |

**Sẵn sàng đọc không có nghĩa đã có một thông điệp ứng dụng hoàn chỉnh.** TCP cung cấp dòng byte; một lần **read()** có thể nhận một phần frame, nhiều frame hoặc báo đóng kết nối. **Sẵn sàng ghi** cũng không có nghĩa bên kia đã nhận hay xử lý dữ liệu; nó chỉ cho phép thử đẩy thêm byte vào đường gửi.

Reactor là mẫu **readiness notification + event dispatch**. Trong mô hình **Proactor** theo nghĩa hẹp, chương trình thường đăng ký thao tác I/O bất đồng bộ và nhận **thông báo hoàn tất** khi thao tác đó xong. Không nên gọi mọi API trả về future là Proactor: Netty có **ChannelFuture** cho kết quả thao tác bất đồng bộ nhưng hạ tầng NIO điển hình của nó vẫn dùng EventLoop và thông báo readiness.

### 2.2. Các thành phần của mẫu Reactor

~~~mermaid
flowchart LR
    Socket["Một hoặc nhiều socket"] -->|Sự kiện sẵn sàng| Demux["Demultiplexer: Selector"]
    Demux --> Loop["Reactor / EventLoop"]
    Loop --> Dispatcher["Phân phối theo Channel và sự kiện"]
    Dispatcher --> Accept["Acceptor"]
    Dispatcher --> Read["Read / Decode handler"]
    Dispatcher --> Write["Write / Flush handler"]
~~~

**Event demultiplexer** theo dõi nhiều nguồn sự kiện; **Reactor/EventLoop** lấy các sự kiện đã sẵn sàng và phân phối; **handler** thực hiện thao tác ngắn cần thiết. Sau mỗi vòng, EventLoop tiếp tục quan sát các socket khác.

Một vòng lặp tối giản minh họa Java NIO (mã giả, lược bỏ xử lý lỗi và đóng tài nguyên):

~~~java
while (running) {
    selector.select(); // Chờ ít nhất một sự kiện hoặc được đánh thức.
    Iterator<SelectionKey> keys =
        selector.selectedKeys().iterator();
    while (keys.hasNext()) {
        SelectionKey key = keys.next();
        keys.remove(); // Tránh xử lý lặp selected key cũ.

        if (!key.isValid()) {
            continue;
        }
        if (key.isAcceptable()) {
            acceptNewConnections(key);
        } else {
            if (key.isConnectable()) {
                completeConnection(key);
            }
            if (key.isReadable()) {
                readAvailableBytes(key);
            }
            if (key.isValid() && key.isWritable()) {
                flushPendingWrites(key);
            }
        }
    }
}
~~~

Ở đây **acceptNewConnections**, **readAvailableBytes** và **flushPendingWrites** đại diện cho các thao tác non-blocking có kiểm tra kết quả, không phải lời mời gọi thực hiện truy vấn database, đọc file lớn hoặc ngủ trong handler. Với Netty, framework đã cung cấp vòng lặp và cơ chế đăng ký/dispatch, nên ứng dụng thường **không tự viết selector loop**.

## 3. Vì sao acceptor và worker nên có trách nhiệm riêng?

Đối với TCP server, **ServerSocketChannel** là socket lắng nghe. Nó không nhận payload của một client đã kết nối; nó nhận các socket mới thông qua **accept()**. Mỗi socket được chấp nhận có một **SocketChannel** riêng để đọc/ghi byte. Phân biệt hai loại Channel này là chìa khóa để hiểu kiến trúc Netty.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant B as Boss EventLoop
    participant S as Listening Channel
    participant W as Worker EventLoop
    participant P as Child ChannelPipeline
    C->>S: TCP connection request
    S-->>B: OP_ACCEPT ready
    B->>S: accept()
    S-->>B: Accepted SocketChannel
    B->>W: Register child Channel
    Note over W,P: Worker tiếp tục phục vụ Channel này
    C->>W: TCP bytes
    W->>P: channelRead -> decoder -> handler
    P->>W: writeAndFlush(response)
    W-->>C: Ghi phản hồi qua TCP
~~~

Các trách nhiệm:

1. **Boss/acceptor** phụ trách readiness của listening Channel và tiếp nhận socket mới, rồi bàn giao Channel đó cho worker. Nó cần trả về vòng accept nhanh.
2. **Worker EventLoop** đăng ký child Channel, quan sát sự kiện đọc/ghi và chạy callback xử lý pipeline cho các Channel mình quản lý.
3. **ChannelPipeline** chuyển byte thành thông điệp ứng dụng và chuyển thao tác outbound về transport.
4. **Business executor (nếu cần)** nhận các tác vụ thực sự chặn hoặc tiêu tốn CPU, rồi trả kết quả để gửi từ Channel một cách an toàn.

**Bàn giao kết nối không đồng nghĩa tạo một thread riêng cho kết nối đó.** Một worker EventLoop có thể xử lý hàng trăm, hàng nghìn hoặc nhiều hơn các Channel tùy workload và giới hạn tài nguyên. Channel đã đăng ký thường gắn với một EventLoop trong vòng đời đăng ký, giúp việc xử lý sự kiện của cùng một Channel có tính tuần tự thuận tiện.

### Điểm phân tách chính xác

~~~text
Port 9000
  |
  v
[NioServerSocketChannel]  --- Boss EventLoop --- accept() ---> SocketChannel A
                                                    |          SocketChannel B
                                                    |          SocketChannel C
                                                    v
                                           Worker EventLoopGroup
                                              |            |
                                         EventLoop 1   EventLoop 2
                                         Channel A     Channel B
                                         Channel C     ...
                                              |
                                         Child pipelines
~~~

Đây là **phân công trách nhiệm giữa các EventLoop**. Từ “worker” trong **worker EventLoopGroup** nói về xử lý I/O của các kết nối đã accept; nó **không mặc nhiên là pool cho JDBC, truy vấn HTTP đồng bộ hoặc CPU computation nặng**. Một tác vụ chặn dài trên worker EventLoop vẫn có thể làm chậm các kết nối khác gắn với cùng EventLoop.

## 4. Ba biến thể Reactor thường gặp

| Biến thể | Cách tổ chức | Lợi ích | Giới hạn chính |
| --- | --- | --- | --- |
| **Single Reactor, single thread** | Một EventLoop vừa accept, vừa đọc/ghi, vừa chạy handler | Đơn giản, ít chuyển giao giữa thread | Tác vụ dài ảnh hưởng accept và mọi kết nối |
| **Single Reactor + business workers** | Một Reactor thực hiện accept/I/O, đẩy công việc tốn thời gian sang pool khác | I/O loop ít phải chạy tác vụ nghiệp vụ chặn | Reactor I/O vẫn là điểm tập trung; cần kiểm soát queue và thứ tự phản hồi |
| **Multi-Reactor, multi-thread** | Boss Reactor nhận kết nối; nhóm worker Reactor nhận read/write | Có thể phân phối nhiều child Channel sang nhiều I/O loop | Cần bàn giao Channel, quản lý bộ nhớ, quá tải và phối hợp luồng |

Đây là **mẫu kiến trúc**, không phải ba API Java riêng biệt. Trong Netty, **ServerBootstrap.group(bossGroup, workerGroup)** thường biểu diễn biến thể thứ ba. Số lượng thread và worker group phải được chọn dựa trên mục tiêu, khối lượng công việc và phép đo; một nhóm nhiều thread không bảo đảm độ trễ tốt hơn.

### Single Reactor có vô dụng không?

Không. Với một công cụ nội bộ nhẹ, số kết nối nhỏ hoặc tác vụ handler rất ngắn, một event loop vẫn có thể là lựa chọn tốt. Mục tiêu của việc tách boss/worker là **cách ly nhịp tiếp nhận và phân phối tải I/O**, không phải một công thức bắt buộc cho mọi socket.

### Business worker khác I/O worker thế nào?

Một **I/O worker** vẫn cần xử lý sự kiện đều đặn. Nếu gọi hàm **Thread.sleep(2_000)** hoặc truy vấn database đồng bộ trong I/O worker, tất cả Channel chia sẻ EventLoop đó có thể chờ thêm gần 2 giây trước khi được phục vụ. Muốn xử lý tác vụ chặn, hãy giao việc cho executor riêng với **số thread, queue, timeout và chính sách từ chối có giới hạn**. Trên một giao thức yêu cầu phản hồi theo đúng thứ tự, phải thiết kế cách khôi phục thứ tự trước khi ghi.

## 5. Java NIO cung cấp nguyên liệu; Netty đóng gói cơ chế

Java NIO dùng **ServerSocketChannel**, **SocketChannel**, **Selector**, **SelectionKey** và **ByteBuffer** để người lập trình xây dựng Reactor. Muốn hệ thống ổn định, ứng dụng còn phải xử lý đăng ký Channel từ luồng khác, đánh thức Selector, close/cancel key, partial read/write, framing, hàng đợi ghi, lỗi socket và tài nguyên.

Netty tổ chức những phần đó thành API cấp cao hơn:

| Java NIO / ý tưởng Reactor | Tương ứng thường thấy trong Netty |
| --- | --- |
| Listening ServerSocketChannel | **NioServerSocketChannel** |
| Accepted SocketChannel | **NioSocketChannel** |
| Selector và vòng lặp sự kiện | **NioEventLoop** trong **NioEventLoopGroup** |
| Đăng ký Channel với Selector | Đăng ký child Channel vào worker **EventLoopGroup** |
| Dispatch theo socket và sự kiện | **ChannelPipeline**, **ChannelHandlerContext**, handler callbacks |
| ByteBuffer cho I/O | **ByteBuf** và các decoder/encoder |
| Hàng đợi ghi và hoàn tất thao tác | **write/flush**, **ChannelFuture**, writable state |
| Xử lý kết nối, đóng socket, báo lỗi | **Channel** lifecycle và callbacks |

Những tương ứng này giúp hiểu luồng xử lý, **không có nghĩa mỗi API Netty là một bản sao một-một của API NIO**. Chẳng hạn Netty có transport native (epoll, kqueue tùy nền tảng) và hỗ trợ UDP, TLS, codec, pipeline mà lớp trừu tượng ứng dụng trực tiếp không bị buộc vào một Selector cụ thể.

### Một Channel thường gắn với một EventLoop

Sau khi đăng ký, một Channel có thể được phục vụ lặp đi lặp lại bởi cùng EventLoop. Nhờ đó các callback mặc định của một Channel thường chạy theo thứ tự trong ngữ cảnh EventLoop đã gắn. Điều này **không làm mọi biến dùng chung trong server tự động thread-safe**: hai Channel khác nhau có thể thuộc hai EventLoop khác nhau, và business executor có thể chạy trên thread khác.

Khi code ở thread ngoài EventLoop cần thao tác với Channel, nên dùng API bất đồng bộ và cơ chế điều phối của Netty (ví dụ **channel.eventLoop().execute(...)** khi cần thao tác logic theo đúng EventLoop), không tự ý truy cập trạng thái handler không đồng bộ hóa.

## 6. Ví dụ: Netty TCP server với boss và worker rõ ràng

Ví dụ sau tạo server lắng nghe trên **127.0.0.1:9000**. Client gửi **mỗi dòng UTF-8 kết thúc bằng newline**; server trả về **OK** kèm nội dung dòng. Một dòng là một message ứng dụng nhờ **LineBasedFrameDecoder**. Ví dụ dùng API **Netty 4.1.x** và Java phiên bản tương thích; dependency Netty cần được thêm vào project (trong bài thực hành nhỏ có thể dùng artifact **io.netty:netty-all** cùng một phiên bản nhất quán).

**ReactorLineServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class ReactorLineServer {
    static final int MAX_LINE_BYTES = 8_192;

    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Không thực hiện I/O chặn hay CPU task dài trong EventLoop.
            ctx.writeAndFlush("OK " + line + "\n");
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap();
            server
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("lineFrame",
                            new LineBasedFrameDecoder(MAX_LINE_BYTES));
                        p.addLast("decodeUtf8",
                            new StringDecoder(StandardCharsets.UTF_8));
                        p.addLast("encodeUtf8",
                            new StringEncoder(StandardCharsets.UTF_8));
                        p.addLast("reply", new ReplyHandler());
                    }
                });

            Channel listeningChannel = server
                .bind(new InetSocketAddress("127.0.0.1", 9000))
                .sync()
                .channel();
            System.out.println("Server nghe 127.0.0.1:9000");
            listeningChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }
}
~~~

### Theo dõi từng bước trong ví dụ

**Bước 1 — Khởi tạo hai EventLoopGroup.** **bossGroup** được cấu hình một thread cho phần accept. **workerGroup** dùng số thread mặc định của Netty theo cấu hình/runtime, chịu trách nhiệm I/O trên các child Channel. Không tạo một workerGroup mới mỗi khi client kết nối.

**Bước 2 — ServerBootstrap tạo listening Channel.** **NioServerSocketChannel** lắng nghe ở cổng 9000 và được boss EventLoop quản lý. **option(SO_BACKLOG, 128)** là tùy chọn liên quan đến hàng đợi kết nối ở socket lắng nghe; mức áp dụng thực tế còn phụ thuộc hệ điều hành và cấu hình mạng.

**Bước 3 — Boss accept và bàn giao.** Khi có kết nối, Netty chấp nhận socket, tạo/khởi tạo child **SocketChannel**, chọn worker EventLoop và đăng ký child Channel với EventLoop đó. **childOption(TCP_NODELAY, true)** áp dụng cho các child socket chứ không phải ServerSocketChannel.

**Bước 4 — Child pipeline xử lý byte.** **LineBasedFrameDecoder** đệm byte đến khi gặp newline và tách message, với giới hạn độ dài. **StringDecoder** biến payload thành **String** UTF-8; **ReplyHandler** chỉ xử lý chuỗi đã giải mã. Không cần tự viết vòng **read()** trong handler.

**Bước 5 — Gửi phản hồi qua outbound.** **ctx.writeAndFlush("OK ...\n")** chuyển thông điệp qua **StringEncoder** thành ByteBuf rồi yêu cầu transport ghi. Outbound handler được tìm theo hướng từ vị trí context ghi về đầu pipeline; vị trí **StringEncoder** trong ví dụ bảo đảm phản hồi được mã hóa.

**Bước 6 — Kết thúc.** **bind(...).sync()** và **closeFuture().sync()** ở **main thread** giúp chờ khởi động và chờ server đóng. Đây **không phải** lời gọi blocking trong callback EventLoop. **shutdownGracefully()** đóng các nhóm EventLoop khi server dừng.

Server minh họa trên không tự cung cấp xác thực, TLS, hạn chế tổng số client, idle timeout hoặc chính sách chống quá tải. Việc bind vào **127.0.0.1** giúp thực hành trên máy cục bộ. Khi triển khai thật cần cấu hình các cơ chế đó theo yêu cầu hệ thống.

### Đừng nhầm handler của listening Channel với handler của child Channel

Trong **ServerBootstrap**:

- **handler(...)** (nếu dùng) lắp handler vào pipeline của **parent/listening Channel**. Nó không tự áp dụng cho dữ liệu của từng TCP client.
- **childHandler(...)** khởi tạo pipeline cho **mỗi SocketChannel đã được accept**. Đây là nơi lắp framing decoder, TLS handler, codec và business handler của các kết nối client.
- **option(...)** áp dụng cho listening Channel; **childOption(...)** áp dụng cho child Channel.

Trong ví dụ, mỗi child Channel được gắn một **ReplyHandler** mới. Handler giữ trạng thái riêng theo kết nối có thể đặt ở đây. Nếu cố chia sẻ một handler có mutable state giữa các Channel, phải cân nhắc **@Sharable**, concurrency và cách đồng bộ dữ liệu phù hợp.

## 7. Kiểm thử pipeline độc lập với acceptor bằng EmbeddedChannel

Điểm mạnh của cách phân tách trách nhiệm là ta có thể kiểm thử **codec + handler** mà không cần dựng TCP server hay tạo socket thật. **EmbeddedChannel** chạy pipeline trong bộ nhớ, hữu ích để kiểm tra byte stream bị chia thành các đoạn không trùng với message boundary.

Ví dụ JUnit 5 sau đặt cùng package với **ReactorLineServer** để truy cập nested **ReplyHandler**:

**ReactorLineServerTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ReactorLineServerTest {
    @Test
    void repliesToTwoLinesEvenWhenReadsSplitAndMerge() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(ReactorLineServer.MAX_LINE_BYTES),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ReactorLineServer.ReplyHandler()
        );

        ByteBuf firstReply = null;
        ByteBuf secondReply = null;
        try {
            // Đây mới là một phần dòng nên chưa có phản hồi.
            channel.writeInbound(
                Unpooled.copiedBuffer("pi", StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());

            // Đủ dòng thứ nhất và thêm trọn dòng thứ hai trong cùng lần đọc.
            channel.writeInbound(
                Unpooled.copiedBuffer("ng\nhello\n",
                    StandardCharsets.UTF_8));

            firstReply = channel.readOutbound();
            secondReply = channel.readOutbound();
            assertNotNull(firstReply);
            assertNotNull(secondReply);
            assertEquals("OK ping\n",
                firstReply.toString(StandardCharsets.UTF_8));
            assertEquals("OK hello\n",
                secondReply.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (firstReply != null) {
                firstReply.release();
            }
            if (secondReply != null) {
                secondReply.release();
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này xác minh **framing và xử lý pipeline**: một dòng bị tách thành hai lần đọc vẫn được ghép chính xác, còn hai dòng cùng xuất hiện trong một lần đọc vẫn tạo ra hai phản hồi. Test không chứng minh hiệu suất acceptor/worker, cơ chế socket của hệ điều hành, TLS handshake hay tình trạng dưới tải; các thuộc tính đó cần kiểm thử tích hợp và đo thực tế.

## 8. Tách nghiệp vụ blocking ra khỏi I/O worker

Giả sử **ReplyHandler** phải gọi một truy vấn JDBC đồng bộ kéo dài 400 ms trước khi trả kết quả. Nếu gọi trực tiếp trong **channelRead0**, một worker EventLoop không thể kịp thời xử lý các sự kiện khác được gán cho nó trong khoảng thời gian ấy. Boss vẫn có thể accept kết nối mới, nhưng các Channel của worker bị nghẽn; kết quả là p95/p99 latency tăng, timeout hoặc bộ đệm chờ đọc/ghi tích tụ.

**Tách boss khỏi worker không khắc phục hiện tượng này.** Cần tách thêm **I/O worker** khỏi công việc blocking. Quy trình đề xuất:

~~~mermaid
flowchart LR
    I["Worker EventLoop nhận message"] --> V["Kiểm tra nhanh / giới hạn payload"]
    V --> Q{"Bounded business queue còn chỗ?"}
    Q -->|Không| R["Từ chối / giảm tốc / đóng theo chính sách"]
    Q -->|Có| B["Business executor xử lý blocking"]
    B --> C["Đưa kết quả trở về Channel EventLoop"]
    C --> O["Encode + writeAndFlush"]
~~~

Đoạn mã mô tả phần cốt lõi của một handler **đã nhận được String**. **businessPool** là **ThreadPoolExecutor có hàng đợi giới hạn**, được tạo và quản lý bên ngoài handler. **queryBlocking** là hàm nghiệp vụ riêng:

~~~java
// Ví dụ logic trong channelRead0(ctx, request):
try {
    businessPool.execute(() -> {
        String response;
        try {
            response = queryBlocking(request);
        } catch (Exception ex) {
            response = "ERROR";
        }

        final String result = response;
        ctx.executor().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(result + "\n");
            }
        });
    });
} catch (java.util.concurrent.RejectedExecutionException full) {
    // Pool/queue đầy: phản hồi ngắn hoặc đóng theo chính sách giao thức.
    ctx.writeAndFlush("BUSY\n");
}
~~~

Đây là **mảnh code minh họa luồng chuyển giao**, không phải lớp Java chạy độc lập. Trong triển khai production còn cần timeout, hủy tác vụ, giám sát queue, chiến lược xử lý thất bại, shutdown executor, giới hạn số yêu cầu mỗi Channel và cơ chế tránh hàng đợi phản hồi vô hạn.

Các hệ quả cần thiết kế rõ:

1. **Không block I/O EventLoop:** tác vụ chậm chạy ở businessPool thay vì event loop thread.
2. **Giới hạn tài nguyên:** executor có giới hạn thread và queue, từ chối khi quá tải; queue vô hạn chỉ dời vấn đề khỏi EventLoop sang bộ nhớ.
3. **Thứ tự phản hồi:** hai công việc trên cùng một Channel có thể hoàn tất ngược thứ tự đầu vào. Nếu protocol yêu cầu thứ tự, cần request ID, hàng đợi theo Channel hoặc bộ điều phối thứ tự.
4. **Quyền sở hữu dữ liệu:** ví dụ truyền **String** bất biến nên dễ an toàn. Nếu truyền **ByteBuf** qua thread/task bất đồng bộ phải quản lý **retain/release** rõ ràng, đặc biệt khi handler inbound tự release dữ liệu.
5. **Vòng đời kết nối:** Channel có thể đã đóng trước khi kết quả trả về; cần kiểm tra **isActive()**, timeout và chính sách hủy, tránh ghi vô nghĩa.

**DefaultEventExecutorGroup** của Netty cũng cho phép đăng ký handler xử lý trong executor riêng bằng **pipeline.addLast(group, handler)**. Đây là lựa chọn cho một số tình huống nhưng vẫn phải tính đến độ dài queue, blocking, thứ tự và shutdown. Không nên dùng **workerGroup.execute(...)** cho công việc chặn rồi cho rằng đã tách khỏi I/O: workerGroup chính là nhóm EventLoop phải giữ khả năng phục vụ socket.

## 9. Thread-safety, thứ tự và vòng đời Channel

### 9.1. Một EventLoop xử lý nhiều Channel, nhưng không khóa cả ứng dụng

Callback của một Channel trong cấu hình mặc định thường chạy tuần tự ở EventLoop của Channel. Tuy nhiên, một **singleton service** chia sẻ mutable state giữa nhiều handler vẫn có thể bị truy cập từ nhiều EventLoop. Cần chọn cấu trúc dữ liệu thread-safe, đồng bộ hóa phù hợp hoặc gom thay đổi vào một executor cụ thể.

Tương tự, nếu gắn một **EventExecutorGroup** riêng cho handler, callback của handler đó có thể không chạy trên I/O EventLoop. Luôn xác định **executor nào đang sở hữu công việc** trước khi giả định về thứ tự và thread-safety.

### 9.2. Chấp nhận một kết nối mới chưa có nghĩa xử lý xong

Phân biệt các thời điểm:

~~~text
Kết nối đến
    |
    v
Socket được accept
    |
    v
Child Channel được đăng ký và kích hoạt
    |
    v
Nhận một hoặc nhiều đoạn byte (channelRead)
    |
    v
Framing / decode thành message
    |
    v
Handler hoàn tất công việc và xếp dữ liệu ghi
    |
    v
Transport ghi các byte theo khả năng của socket
~~~

Đây là **các giai đoạn khác nhau**. **ChannelFuture** của **writeAndFlush** phản ánh kết quả thao tác ghi theo ngữ nghĩa Netty; nó **không tự chứng minh** peer đã nhận dữ liệu hoặc ứng dụng phía kia xử lý xong. Nếu nghiệp vụ cần xác nhận, giao thức ứng dụng phải có acknowledgment.

### 9.3. Tránh vòng lặp CPU khi chờ ghi

Trong Java NIO thuần, nếu luôn quan tâm **OP_WRITE** dù không có dữ liệu chờ, selector có thể liên tục trả về socket writable, dẫn tới vòng lặp bận (*busy spin*). Chỉ quan tâm sự kiện ghi khi thực sự có pending write và bỏ quan tâm sau khi ghi hết.

Netty giúp quản lý outbound queue và flush, nhưng ứng dụng vẫn phải quan sát **Channel.isWritable()**, **WriteBufferWaterMark** và lượng dữ liệu tự tích lũy. **Writability** là tín hiệu điều tiết phía gửi, **không phải** bảo đảm rằng client đang tiêu thụ kịp hoặc đã xử lý phản hồi.

### 9.4. Handoff giữa boss và worker phải đúng thread

Trong Java NIO thuần, khi một thread đăng ký Channel với Selector do thread khác vận hành, cần phối hợp đúng cơ chế đăng ký và đánh thức selector (**wakeup()**) khi cần, cùng các quy tắc thread-safety. Netty đã quản lý phần lớn thao tác đăng ký/handoff. Ứng dụng thông thường không nên trực tiếp gọi **Selector** bên dưới Netty hay tự chuyển Channel từ EventLoop này sang EventLoop khác bằng cách sửa đối tượng NIO bên trong.

## 10. Backpressure, framing, TLS và quan sát vận hành

Mẫu Reactor hỗ trợ nhiều kết nối bằng cơ chế readiness, nhưng **không tự bảo đảm hệ thống chịu tải vô hạn**. Khi client đọc chậm, outbound buffer tăng; khi nghiệp vụ chậm, inbound task queue tăng; khi nhiều client kết nối cùng lúc, tài nguyên socket và CPU đều có giới hạn.

| Khu vực | Tín hiệu cần quan sát | Cách kiểm soát |
| --- | --- | --- |
| **Accept** | Kết nối mới/giây, kết nối thất bại, child Channel đang mở | Connection limit, timeout, socket backlog có cơ sở |
| **Worker EventLoop** | Độ trễ xử lý callback, tải CPU, số Channel/loop | Handler ngắn, chia tải, tránh công việc blocking |
| **Inbound decoder** | Kích thước frame, frame sai, dữ liệu đến nhanh hơn xử lý | Giới hạn frame, validate, điều tiết đọc nếu cần |
| **Business executor** | Queue length, thời gian chờ, rejection, timeout | Bounded queue, deadline, load shedding |
| **Outbound** | Pending bytes, writability, client chậm | WriteBufferWaterMark, hạn chế sinh dữ liệu, chiến lược backpressure |
| **ByteBuf** | Memory usage, leak detector, refCnt lỗi | Tuân thủ sở hữu **retain/release**, giới hạn buffer |
| **TLS** | Handshake latency/failure, chứng chỉ, cấu hình mã hóa | **SslHandler**, timeout, xác thực phù hợp |

Với **TCP**, một lần đọc có thể chứa nửa message hoặc nhiều message. **LineBasedFrameDecoder** trong ví dụ chỉ là một phương án; giao thức nhị phân thường dùng **LengthFieldBasedFrameDecoder** hoặc định dạng riêng có giới hạn kích thước. Với **UDP**, một datagram được nhận có ranh giới riêng và Netty thường đưa vào pipeline dưới dạng **DatagramPacket**; UDP không có bước **accept** TCP và không tạo child Channel cho từng datagram.

Trong server TLS, thường đặt **SslHandler** gần đầu pipeline để giải mã TLS trước khi codec/handler nghiệp vụ phân tích payload. TLS không làm biến mất nhu cầu giữ callback nhanh, kiểm soát frame và quản lý backpressure.

**Quan trọng:** Nếu app tạm ngừng đọc với **AUTO_READ=false** để giảm áp lực, cần có cơ chế đọc lại khi năng lực xử lý hồi phục. Không có kế hoạch khôi phục có thể khiến Channel đứng yên vô thời hạn. Mọi queue và giới hạn phải đi kèm metric, cảnh báo và kiểm thử khi hệ thống quá tải.

## 11. Những nhầm lẫn thường gặp

**“Một client TCP ứng với một thread worker.”** Sai. Một worker EventLoop thường quản lý **nhiều** SocketChannel; số EventLoop thread và số kết nối là hai đại lượng khác nhau.

**“Boss EventLoop xử lý request của client.”** Trong bố cục Netty boss/worker điển hình, boss quản lý **listening Channel** và tiếp nhận child Channel. I/O của child Channel đi qua **worker EventLoop** và **child pipeline**.

**“Chia boss/worker là đủ để dùng JDBC đồng bộ thoải mái.”** Sai. JDBC đồng bộ đặt trong child handler sẽ chặn **I/O worker**, làm chậm các Channel chung EventLoop.

**“OP_READ nghĩa là đã nhận đủ một yêu cầu.”** Sai. Với TCP, readiness chỉ chỉ ra **khả năng đọc**, còn framing phải xử lý byte stream độc lập với các lần đọc.

**“Có ChannelFuture thì mọi thao tác đều tự động được xác nhận ở đầu nhận.”** Sai. Future báo trạng thái thao tác trong hệ thống Netty/transport, không xác nhận thực thi nghiệp vụ của peer.

**“Một handler không cần thread-safe vì Netty có EventLoop.”** Sai khi handler hoặc service dùng chung giữa **nhiều Channel/EventLoop** hoặc có executor riêng.

**“Đã dùng Netty thì ByteBuf tự do dùng sau callback.”** Sai. Nhiều handler tự release inbound ByteBuf; dữ liệu chuyển sang xử lý bất đồng bộ cần chính sách reference counting rõ ràng.

**“Tăng số EventLoop thread luôn tăng throughput.”** Sai. Quá nhiều thread có thể tăng chi phí scheduling, cache contention và tài nguyên; phải chọn theo workload và benchmark có đối chứng.

## 12. Bài tập và câu hỏi tự đánh giá

### Bài tập A — Vẽ luồng accept/handoff

Cho server một **boss EventLoop**, bốn **worker EventLoop**, có 10.000 TCP client đang kết nối. Vẽ đường đi của client thứ 10.001 qua listening Channel, accept, đăng ký child Channel và pipeline. Giải thích vì sao bài toán **không đòi 10.001 I/O thread** và không khẳng định được chính xác mỗi worker có bao nhiêu client nếu thiếu thông tin cân bằng tải.

### Bài tập B — Phát hiện nơi đang blocking

Handler gọi đồng bộ một HTTP API mất 1,5 giây rồi ghi kết quả. Giải thích tác động tới worker EventLoop và các Channel còn lại. Đề xuất chuyển công việc sang bounded executor, mô tả cách timeout và xử lý khi queue đầy, và trình bày hậu quả nếu hai yêu cầu của cùng client hoàn tất đảo thứ tự.

### Bài tập C — Framing và backpressure

Thay **LineBasedFrameDecoder** bằng framing **4 byte length + payload**. Thiết kế giới hạn message; thử gửi một frame bị chia qua ba lần TCP write; mô tả cách theo dõi **isWritable()** khi client ngừng đọc. Chỉ ra nơi giải mã, nơi xử lý nghiệp vụ và nơi gửi phản hồi trong pipeline.

### Bài tập D — Kiểm thử

Mở rộng test **EmbeddedChannel** để gửi byte từng phần và nhiều dòng nối liền trong một ByteBuf; kiểm tra decoder không tạo message khi chưa có newline. Tạo tình huống dòng vượt giới hạn và quan sát exception/close policy phù hợp. Sau đó kiểm thử tích hợp server với socket thật để xác minh accept và worker.

### Câu hỏi tự kiểm tra

1. **Selector** thông báo readiness; điều đó khác gì với một thao tác I/O đã hoàn tất ở mô hình Proactor?
2. Vì sao Netty dùng **childHandler** để lắp codec của TCP client, thay vì chỉ dùng **handler** của listening Channel?
3. Một **EventLoopGroup** có tám thread và 8.000 Channel có nghĩa mỗi Channel được tạo một thread riêng không?
4. Tại sao không nên dùng **workerGroup.execute(...)** cho tác vụ database blocking?
5. Vì sao **writeAndFlush** thành công vẫn chưa đủ để kết luận peer đã xử lý thông điệp?
6. Hai tác vụ offload trên cùng một Channel có thể trả kết quả ngược thứ tự không, và cách xử lý khi protocol yêu cầu thứ tự là gì?
7. **ByteBuf**, **WriteBufferWaterMark** và **AUTO_READ** liên quan ra sao tới bài toán giữ bộ nhớ ổn định?

**Tiêu chí hoàn thành:** Người học phân biệt đúng **listening Channel** với **accepted child Channel**, giải thích Reactor dispatch theo readiness và các biến thể triển khai, triển khai được **ServerBootstrap.group(bossGroup, workerGroup)** cùng child pipeline, và biết bảo vệ **EventLoop** khỏi blocking, queue không giới hạn và sai vòng đời buffer.

### Tài liệu tra cứu thêm

- **Java SE NIO**: **Selector**, **SelectionKey**, **ServerSocketChannel**, **SocketChannel**.
- **Netty 4.1 API**: **ServerBootstrap**, **EventLoopGroup**, **NioServerSocketChannel**, **ChannelPipeline** và **EmbeddedChannel**.
- **Netty 4.1 API**: **ChannelFuture**, **ByteBuf**, **WriteBufferWaterMark**, **LineBasedFrameDecoder** và **SslHandler**.
