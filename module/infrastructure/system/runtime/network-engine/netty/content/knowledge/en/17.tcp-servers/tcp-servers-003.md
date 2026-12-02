# Gửi lời chào và khởi tạo trạng thái kết nối

Khi TCP server chấp nhận một client mới, Netty tạo một **child Channel** đại diện cho kết nối đó. Đây là thời điểm thích hợp để khởi tạo trạng thái riêng cho connection, chuẩn bị metadata cần thiết và gửi một lời chào theo giao thức ứng dụng. Nếu làm đúng ở lifecycle event, server có thể bảo đảm mỗi connection có một trạng thái rõ ràng, greeting được gửi đúng thứ tự và tài nguyên được dọn khi kết nối kết thúc.

Trong Netty, sự kiện thường dùng để bắt đầu công việc này là `channelActive`. Nó báo rằng Channel đã active ở tầng transport; với TCP server, handler của child Channel có thể nhận sự kiện này sau khi socket được chấp nhận và kết nối đã sẵn sàng. Handler có thể lưu state vào `Channel.attr`, sau đó gọi `writeAndFlush` để gửi greeting. Khi connection đóng, `channelInactive` là nơi thích hợp để ghi nhận kết thúc phiên và xóa state gắn với Channel.

Bài thuộc chương **TCP server** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Module tập trung xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Trọng tâm bài là **gửi lời chào và khởi tạo trạng thái kết nối**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Channel của server listener với child Channel đại diện cho từng TCP client.
2. Giải thích vai trò của `channelRegistered`, `channelActive`, `channelInactive` và `channelUnregistered`.
3. Khởi tạo state riêng cho mỗi connection trong `channelActive`.
4. Lưu state bằng `AttributeKey`/`Channel.attr` và hiểu lifetime của dữ liệu.
5. Gửi greeting bằng `writeAndFlush`, xử lý `ChannelFuture` và đóng Channel khi write thất bại.
6. Sắp xếp pipeline đúng để greeting String đi qua encoder trước khi tới socket.
7. Hiểu rằng outbound event đi ngược pipeline và chọn đúng `ChannelHandlerContext` khi write.
8. Giữ mutable connection state trên EventLoop của Channel, tránh race khi thread khác truy cập.
9. Dọn state ở `channelInactive` và không giữ ByteBuf/tài nguyên ngoài vòng đời connection.
10. Xử lý trường hợp greeting phải chờ TLS handshake.
11. Kiểm thử greeting, state isolation và cleanup bằng `EmbeddedChannel`.

**Tiền đề:** Java căn bản, `ServerBootstrap`, `EventLoopGroup`, `ChannelPipeline`, inbound/outbound handler và `ChannelFuture`. Ví dụ sử dụng Netty 4.x và JUnit 5.

## 2. Server listener và child Channel

TCP server thường có hai nhóm Channel khác nhau:

- **Server Channel** (parent/listener): bind địa chỉ và port, nhận yêu cầu kết nối mới.
- **Child Channel**: đại diện cho một kết nối TCP cụ thể sau khi server accept client.

~~~mermaid
flowchart TD
    ClientA["TCP client A"] --> Listener["Server Channel<br/>bind host:port"]
    ClientB["TCP client B"] --> Listener
    Listener --> ChildA["Child Channel A<br/>EventLoop + Pipeline A"]
    Listener --> ChildB["Child Channel B<br/>EventLoop + Pipeline B"]
    ChildA --> StateA["ConnectionState A"]
    ChildB --> StateB["ConnectionState B"]
~~~

Trong `ServerBootstrap`, `childHandler` cấu hình pipeline cho mỗi child Channel. Vì vậy, greeting và trạng thái phiên thường được cài trong handler của child Channel, không phải handler của parent listener.

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            // Pipeline riêng cho từng kết nối TCP được accept.
        }
    });
~~~

`ChannelInitializer` được Netty sử dụng để cấu hình pipeline cho Channel mới. Mỗi child Channel có pipeline riêng, do đó có thể tạo một handler instance riêng cho mỗi kết nối nếu handler giữ state cục bộ.

### 2.1. Không lưu trạng thái client trong một field dùng chung

Ví dụ sai:

~~~java
final class BadConnectionHandler extends ChannelInboundHandlerAdapter {
    private String currentClientId;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        currentClientId = ctx.channel().id().asLongText();
    }
}
~~~

Nếu handler này được chia sẻ giữa nhiều Channel, giá trị `currentClientId` của client này có thể ghi đè client khác. Ngay cả khi một handler instance được tạo riêng mỗi Channel, việc dùng field handler vẫn buộc lifecycle state phụ thuộc vào lifecycle của handler instance. Với state gắn với connection, `Channel.attr` thể hiện quan hệ rõ hơn.

**Không gắn `@Sharable` cho một handler có mutable field theo connection.** Một sharable handler phải an toàn khi nhiều Channel gọi đồng thời; không được đặt session state của từng client trong field của handler dùng chung.

## 3. Lifecycle events cần biết

Một TCP child Channel đi qua một chuỗi sự kiện lifecycle. Thứ tự chính xác có thể phụ thuộc transport và trạng thái đăng ký, nhưng các ý nghĩa sau cần phân biệt:

| Event | Ý nghĩa | Dùng cho greeting/state? |
| --- | --- | --- |
| `channelRegistered` | Channel đã đăng ký với EventLoop | Thường chưa phải lúc gửi greeting; socket có thể chưa active |
| `channelActive` | Channel đã active ở transport | Thời điểm phổ biến để khởi tạo connection state và bắt đầu protocol |
| `channelRead` | Có inbound data | Xử lý request/message sau khi framing/decoding |
| `channelWritabilityChanged` | Trạng thái writable thay đổi theo outbound watermarks | Điều tiết producer/backpressure |
| `channelInactive` | Channel không còn active | Kết thúc phiên, cleanup state |
| `channelUnregistered` | Channel không còn đăng ký với EventLoop | Lifecycle registration kết thúc; không thay cho cleanup logic |

### 3.1. Vì sao không gửi greeting trong channelRegistered?

`channelRegistered` báo rằng Channel đã gắn với một EventLoop. Nó không đồng nghĩa socket đã active và có thể truyền dữ liệu ứng dụng. Với TCP, `channelActive` là tín hiệu phù hợp hơn để bắt đầu giao tiếp.

### 3.2. channelActive không đồng nghĩa TLS handshake hoàn tất

Khi dùng TLS, TCP socket có thể active trước khi TLS handshake hoàn tất. Nếu gửi greeting plaintext hoặc gửi application data trước handshake, pipeline có thể mã hóa/đệm theo cách không phù hợp với protocol mong muốn. Với TLS, cần chờ `SslHandler.handshakeFuture()` thành công rồi mới gửi greeting ứng dụng; phần 12 trình bày cách làm.

### 3.3. channelInactive là ranh giới kết thúc connection

Khi peer đóng kết nối hoặc server chủ động close, Channel phát `channelInactive` nếu trước đó đã active. Đây là lúc ghi nhận thời lượng phiên, số request, lý do kết thúc nếu có và xóa state gắn với Channel. `channelUnregistered` có thể đến sau đó; đừng dựa vào nó để giữ state cho một connection đã inactive.

## 4. Lưu trạng thái riêng bằng Channel.attr

Netty cung cấp `AttributeKey<T>` và `Channel.attr(key)` để gắn một giá trị vào từng Channel. Key nên được khai báo `static final`, còn value được tạo riêng cho mỗi connection.

~~~java
import io.netty.util.AttributeKey;

static final AttributeKey<ConnectionState> CONNECTION_STATE =
    AttributeKey.valueOf("runtime.netty.connectionState");
~~~

Mỗi Channel có một attribute map. Cùng một key được dùng cho nhiều Channel nhưng value của mỗi Channel độc lập:

~~~text
AttributeKey CONNECTION_STATE (một key dùng chung)
       |
       +---- Channel A.attr(key) -> ConnectionState A
       |
       +---- Channel B.attr(key) -> ConnectionState B
       |
       +---- Channel C.attr(key) -> ConnectionState C
~~~

### 4.1. Một ConnectionState nhỏ

~~~java
final class ConnectionState {
    final long connectionId;
    final long openedAtNanos;

    long lastActivityNanos;
    long requestsReceived;

    boolean greetingQueued;
    boolean greetingWriteSucceeded;

    ConnectionState(long connectionId, long nowNanos) {
        this.connectionId = connectionId;
        this.openedAtNanos = nowNanos;
        this.lastActivityNanos = nowNanos;
    }
}
~~~

Trong ví dụ:

- `connectionId` là ID nội bộ để correlation/log; nó **không phải credential** và không xác thực client.
- `openedAtNanos` dùng đồng hồ monotonic để tính thời lượng.
- `lastActivityNanos` và `requestsReceived` là metrics theo connection.
- `greetingQueued` ngăn gửi greeting lặp lại.
- `greetingWriteSucceeded` ghi nhận kết quả write local.

Dùng `System.nanoTime()` để đo thời lượng vì đồng hồ monotonic không bị điều chỉnh theo giờ hệ thống. Nếu cần timestamp để log, lưu thêm `Instant.now()`; không dùng wall clock để đo elapsed time.

### 4.2. AttributeKey phải được tạo một lần

Không tạo key mới ở mỗi request:

~~~java
// Không nên: tạo key động theo mỗi message.
AttributeKey<ConnectionState> key =
    AttributeKey.valueOf("connection-" + requestId);
~~~

Dùng một `static final AttributeKey` cho loại state và value riêng cho từng Channel. Điều này giúp tránh tạo key động không cần thiết và giữ schema attribute dễ kiểm soát.

### 4.3. Channel.attr không làm mutable object tự thread-safe

Attribute map là nơi gắn dữ liệu với Channel; điều đó **không làm mọi field bên trong ConnectionState tự an toàn khi nhiều thread cùng sửa**. Quy ước đơn giản là:

- Handler của một Channel xử lý các event tuần tự trên EventLoop gắn với Channel.
- Mutable state chỉ được đọc/ghi trên EventLoop đó.
- Nếu thread ngoài cần thay đổi state hoặc gửi command, chuyển công việc về EventLoop bằng `ctx.executor().execute(...)`.
- Nếu cần chia sẻ metrics ra ngoài, xuất immutable snapshot hoặc dùng cơ chế đồng bộ/atomic phù hợp.

Không đưa `ByteBuf` vào ConnectionState nếu không có nhu cầu và ownership rõ ràng; một buffer bị giữ lâu trong attribute có thể làm memory sống vượt thời gian cần thiết.

## 5. Gửi greeting trong channelActive

Handler có thể tạo state rồi gửi một greeting cho client:

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;

import java.util.concurrent.atomic.AtomicLong;

final class GreetingHandler extends ChannelInboundHandlerAdapter {

    private static final AtomicLong NEXT_ID = new AtomicLong();

    static final AttributeKey<ConnectionState> STATE_KEY =
        AttributeKey.valueOf("runtime.netty.connectionState");

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        ConnectionState state = ctx.channel().attr(STATE_KEY).get();

        if (state == null) {
            state = new ConnectionState(
                NEXT_ID.incrementAndGet(),
                System.nanoTime());
            ctx.channel().attr(STATE_KEY).set(state);
        }

        if (!state.greetingQueued) {
            state.greetingQueued = true;

            ConnectionState capturedState = state;
            ctx.writeAndFlush(
                    "WELCOME " + state.connectionId + "\r\n")
                .addListener((ChannelFutureListener) future -> {
                    capturedState.greetingWriteSucceeded =
                        future.isSuccess();

                    if (!future.isSuccess()) {
                        // Có thể ghi metric/log cause đã được lọc.
                        ctx.close();
                    }
                });
        }

        // Handler phía sau nhận channelActive sau khi state đã sẵn sàng
        // và greeting đã được đưa vào outbound pipeline.
        ctx.fireChannelActive();
    }
}
~~~

### 5.1. Tại sao khởi tạo state trước khi gửi?

Thứ tự có chủ đích:

1. Đọc attribute để xem state đã tồn tại chưa.
2. Tạo state nếu chưa có.
3. Đánh dấu greeting đã được đưa vào outbound pipeline.
4. Gọi `writeAndFlush`.
5. Đăng ký listener để xử lý kết quả ghi.
6. Propagate `channelActive` cho handler phía sau.

Nhờ đó, handler sau nhận lifecycle event có thể đọc state đã khởi tạo. Cờ `greetingQueued` cũng giúp handler tránh enqueue greeting lần nữa nếu logic bị gọi lại trong một tình huống đặc biệt hoặc test phát lại event.

### 5.2. WriteFuture báo điều gì?

`writeAndFlush` trả về `ChannelFuture`. Khi future hoàn tất thành công, thao tác ghi đã hoàn tất theo hợp đồng local của Netty/transport. Điều đó **không chứng minh ứng dụng client đã đọc greeting hoặc xử lý nó**. Nếu protocol cần xác nhận client nhận và sẵn sàng, hãy định nghĩa một message ACK ở tầng ứng dụng.

### 5.3. Không gọi sync/await trong EventLoop

Không viết:

~~~java
ctx.writeAndFlush("WELCOME\r\n").sync();
~~~

`channelActive` chạy trên EventLoop. Gọi `sync()`/`await()` ở đây có thể chặn EventLoop, trì hoãn xử lý các Channel khác được gắn với cùng loop và có nguy cơ deadlock. Dùng listener để xử lý thành công/thất bại bất đồng bộ.

## 6. Outbound pipeline đi theo chiều ngược

Pipeline có thứ tự handler:

~~~text
HEAD
  |
  v
LineBasedFrameDecoder
StringDecoder
StringEncoder
GreetingHandler
CommandHandler
ProtocolErrorHandler
  |
TAIL
~~~

Inbound event đi từ HEAD về TAIL. Outbound write đi từ context hiện tại ngược về HEAD:

~~~mermaid
flowchart TD
    App["GreetingHandler / CommandHandler"] --> Enc["StringEncoder"]
    Enc --> Frame["Các outbound handler trước đó"]
    Frame --> Socket["Socket transport"]
~~~

Trong pipeline ở trên, `StringEncoder` đứng **trước** `GreetingHandler`. Khi GreetingHandler gọi `ctx.writeAndFlush(String)`, outbound traversal đi về HEAD và gặp StringEncoder để chuyển String thành ByteBuf.

Nếu encoder đặt sau GreetingHandler, lệnh `ctx.writeAndFlush` từ context của GreetingHandler sẽ không đi ngược qua encoder đó. Đây là nguyên nhân phổ biến khiến một String outbound không được encode như mong đợi.

### 6.1. ctx.write và channel.write bắt đầu ở đâu?

- `ctx.write(msg)` bắt đầu outbound traversal từ handler context hiện tại, đi về HEAD.
- `ctx.channel().write(msg)` bắt đầu từ cuối pipeline (TAIL), đi ngược về HEAD.
- `ctx.writeAndFlush(msg)` kết hợp write và flush từ context hiện tại.
- `channel.writeAndFlush(msg)` bắt đầu từ Channel pipeline.

Chọn đúng API giúp kiểm soát handler nào được đi qua. Trong ví dụ GreetingHandler, encoder nằm trước handler nên `ctx.writeAndFlush` là lựa chọn phù hợp.

## 7. Pipeline TCP server hoàn chỉnh

Ta dùng một protocol dòng đơn giản:

- Client kết nối.
- Server gửi `WELCOME <connectionId>\r\n`.
- Client gửi `PING\r\n`.
- Server trả `PONG\r\n`.
- Client gửi `QUIT\r\n`.
- Server trả `BYE\r\n` rồi đóng Channel.

Pipeline dùng `LineBasedFrameDecoder` để tách dòng, `StringDecoder` để giải mã inbound bytes và `StringEncoder` để encode outbound String.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.AttributeKey;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;

public final class GreetingTcpServer {

    static final AttributeKey<ConnectionState> STATE_KEY =
        AttributeKey.valueOf("runtime.netty.connectionState");

    private static final AtomicLong NEXT_ID = new AtomicLong();

    static final class ConnectionState {
        final long connectionId;
        final long openedAtNanos;

        long lastActivityNanos;
        long requestsReceived;
        boolean greetingQueued;
        boolean greetingWriteSucceeded;

        ConnectionState(long connectionId, long nowNanos) {
            this.connectionId = connectionId;
            this.openedAtNanos = nowNanos;
            this.lastActivityNanos = nowNanos;
        }
    }

    static final class GreetingHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            ConnectionState state =
                ctx.channel().attr(STATE_KEY).get();

            if (state == null) {
                state = new ConnectionState(
                    NEXT_ID.incrementAndGet(),
                    System.nanoTime());
                ctx.channel().attr(STATE_KEY).set(state);
            }

            if (!state.greetingQueued) {
                state.greetingQueued = true;
                ConnectionState captured = state;

                ctx.writeAndFlush(
                        "WELCOME " + state.connectionId + "\r\n")
                    .addListener((ChannelFutureListener) future -> {
                        captured.greetingWriteSucceeded =
                            future.isSuccess();

                        if (!future.isSuccess()) {
                            ctx.close();
                        }
                    });
            }

            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            // Cho handler phía sau quan sát event trước khi state bị xóa.
            ctx.fireChannelInactive();

            ConnectionState state =
                ctx.channel().attr(STATE_KEY).getAndSet(null);

            if (state != null) {
                long lifetimeNanos =
                    System.nanoTime() - state.openedAtNanos;

                // Ghi metrics: requestsReceived, lifetimeNanos,
                // greetingWriteSucceeded. Không log payload/secret.
            }
        }
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {

            ConnectionState state =
                ctx.channel().attr(STATE_KEY).get();

            if (state == null) {
                // Không có state nghĩa là lifecycle chưa sẵn sàng.
                ctx.close();
                return;
            }

            state.lastActivityNanos = System.nanoTime();
            state.requestsReceived++;

            String command = line.trim();

            if ("PING".equalsIgnoreCase(command)) {
                ctx.writeAndFlush("PONG\r\n");
            } else if ("QUIT".equalsIgnoreCase(command)) {
                ctx.writeAndFlush("BYE\r\n")
                    .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.writeAndFlush("ERR unknown command\r\n");
            }
        }
    }

    static final class ProtocolErrorHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Phân loại/ghi metric có giới hạn trong ứng dụng thật.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("lineFrame",
                                new LineBasedFrameDecoder(
                                    1024, true, true))
                            .addLast("stringDecoder",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("stringEncoder",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("greeting",
                                new GreetingHandler())
                            .addLast("commands",
                                new CommandHandler())
                            .addLast("errors",
                                new ProtocolErrorHandler());
                    }
                });

            // Chờ bind trên main thread, không phải EventLoop.
            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync()
                .channel();

            System.out.println(
                "Greeting TCP server listening on 127.0.0.1:9000");

            server.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.1. Đường đi của một connection

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server listener
    participant H as GreetingHandler
    participant A as Channel attributes
    participant B as CommandHandler

    C->>S: TCP connect
    S->>H: child Channel channelActive
    H->>A: tạo ConnectionState
    H->>C: WELCOME id
    H->>B: fireChannelActive
    C->>B: PING
    B->>A: lấy state, tăng request count
    B->>C: PONG
    C->>B: QUIT
    B->>C: BYE
    B->>S: close Channel
    S->>A: channelInactive, xóa state
~~~

### 7.2. Vì sao đặt GreetingHandler trước CommandHandler?

Inbound event đi từ HEAD đến TAIL, nên GreetingHandler nhận `channelActive` trước CommandHandler. Nó khởi tạo state và đưa greeting vào outbound trước khi propagate active event. Khi CommandHandler nhận event hoặc request sau đó, state đã tồn tại.

Outbound event đi ngược. Từ GreetingHandler hoặc CommandHandler, write đi qua `StringEncoder` nằm trước chúng rồi tới transport.

### 7.3. Giới hạn của ví dụ line protocol

Ví dụ dùng `LineBasedFrameDecoder(1024, true, true)` để giới hạn một dòng ở 1024 byte và bỏ delimiter. `StringDecoder` minh họa UTF-8 tiện dụng; protocol production có yêu cầu strict malformed UTF-8 nên dùng decoder có chính sách `CodingErrorAction.REPORT`. Server cũng cần idle timeout, giới hạn connection/request và backpressure khi chạy dưới tải thật.

## 8. Khởi tạo state đúng một lần

`channelActive` thông thường chỉ phát một lần trong lifecycle của Channel. Dù vậy, handler nên có logic idempotent nếu nó có thể được tái sử dụng, test phát event lại hoặc nhiều thành phần cùng tham gia khởi tạo.

Một cách là kiểm tra attribute trước khi tạo:

~~~java
ConnectionState state = channel.attr(STATE_KEY).get();

if (state == null) {
    state = new ConnectionState(nextId(), System.nanoTime());
    channel.attr(STATE_KEY).set(state);
}
~~~

Một lựa chọn khác là `Attribute.setIfAbsent`:

~~~java
ConnectionState candidate =
    new ConnectionState(nextId(), System.nanoTime());

ConnectionState existing =
    channel.attr(STATE_KEY).setIfAbsent(candidate);

ConnectionState state =
    existing == null ? candidate : existing;
~~~

`setIfAbsent` trả về value cũ nếu đã tồn tại; nếu chưa có thì cài candidate và trả `null`. Cần lưu ý candidate có thể được tạo nhưng không được dùng trong race; trong thiết kế per-Channel EventLoop bình thường, initialization handler thường tuần tự, nhưng API này hữu ích khi nhiều nguồn có thể khởi tạo cùng attribute.

**Không tạo nhiều state khác nhau cho cùng một connection** vì mỗi handler nghĩ mình đang sở hữu một session riêng. Hãy có một key, một lifecycle owner và một quy ước cập nhật.

## 9. State thuộc Channel hay thuộc handler?

Có hai cách phổ biến:

| Cách lưu | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- |
| Field trong handler instance riêng cho mỗi Channel | Code ngắn, state gần logic xử lý | Dễ vô tình share handler; cleanup phụ thuộc handler instance |
| `Channel.attr` | State gắn trực tiếp với Channel, nhiều handler cùng truy cập được | Cần quản lý type/key và thread confinement |
| Map ngoài theo ChannelId | Dễ tích hợp hệ thống quản lý tập trung | Phải xóa map ở mọi đường inactive/close; dễ leak key/value |
| Session store theo user ID | Phù hợp nghiệp vụ đã xác thực | Một user có thể có nhiều Channel; cần policy multi-session |

Với state connection-level mà nhiều handler trong pipeline cần dùng, `Channel.attr` thường là lựa chọn rõ ràng. Với state nghiệp vụ như user profile, quyền hạn hoặc session đã xác thực, nên dùng service/session store phù hợp và chỉ lưu reference/ID cần thiết trong Channel attribute.

### 9.1. Không đồng nhất connection state và authenticated session

TCP connection active chỉ chứng minh socket đã kết nối. Nó **không chứng minh client đã đăng nhập hoặc được phép thực hiện nghiệp vụ**. Có thể mô hình hóa hai giai đoạn:

~~~text
CONNECTED
   |
   v
GREETING_SENT
   |
   v
AUTHENTICATING
   |
   +---- failure ----> CLOSING
   |
   v
AUTHENTICATED
   |
   v
CLOSING
~~~

Không gửi user ID, role hoặc quyền truy cập đáng tin cậy vào state trước khi authentication hoàn tất. Connection ID do server tạo chỉ là correlation metadata, không phải danh tính.

## 10. EventLoop confinement và truy cập state từ thread khác

Netty đảm bảo các event của một Channel được xử lý tuần tự trên EventLoop của Channel đó trong mô hình thông thường. Vì vậy, các field mutable như `requestsReceived` có thể được cập nhật trực tiếp trong handler nếu mọi truy cập đều nằm trên EventLoop.

Nếu worker thread ngoài muốn cập nhật state, hãy gửi công việc về đúng executor:

~~~java
ctx.executor().execute(() -> {
    ConnectionState state =
        ctx.channel().attr(STATE_KEY).get();

    if (state != null && ctx.channel().isActive()) {
        state.lastActivityNanos = System.nanoTime();
        ctx.writeAndFlush("ASYNC-RESULT\r\n");
    }
});
~~~

Đừng đọc rồi sửa các field mutable từ thread pool tùy tiện. Nếu cần đọc từ metrics thread, tạo snapshot bất biến trên EventLoop hoặc dùng counters/atomic phù hợp.

### 10.1. Tránh giữ state sau khi Channel đóng

Task async có thể chạy sau khi Channel đã inactive. Trước khi ghi response, kiểm tra Channel còn active và xử lý kết quả stale:

~~~java
ctx.executor().execute(() -> {
    if (!ctx.channel().isActive()) {
        return;
    }

    ConnectionState state =
        ctx.channel().attr(STATE_KEY).get();

    if (state == null) {
        return;
    }

    ctx.writeAndFlush("RESULT\r\n");
});
~~~

Đối với task có tài nguyên riêng (ByteBuf retained, file handle, DB cursor), kiểm tra Channel active **không thay thế cleanup**. Task vẫn phải giải phóng tài nguyên nó đang sở hữu khi bị cancel, timeout hoặc không còn nơi nhận kết quả.

## 11. Dọn state trong channelInactive

Handler có thể ghi nhận metrics và xóa attribute:

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    ctx.fireChannelInactive();

    ConnectionState state =
        ctx.channel().attr(STATE_KEY).getAndSet(null);

    if (state != null) {
        long durationNanos =
            System.nanoTime() - state.openedAtNanos;

        // Ghi metrics:
        // connection lifetime, requestsReceived,
        // greetingWriteSucceeded.
    }
}
~~~

`getAndSet(null)` lấy state hiện tại rồi xóa attribute trong một thao tác. Gọi lại cleanup không có state sẽ không tạo thêm side effect. Trong ví dụ, `fireChannelInactive` được gọi trước khi xóa để handler phía sau còn có thể quan sát state đồng bộ trong callback inactive.

### 11.1. Những gì cần cleanup?

- Attribute chứa state connection.
- Timer/scheduled task gắn với connection.
- Subscription/listener mà connection đăng ký.
- Queue request đang chờ và task cần cancel/drain.
- Retained ByteBuf hoặc resource reference-counted do ứng dụng giữ.
- Mapping trong registry bên ngoài nếu ứng dụng đã đăng ký Channel.

Không chỉ close socket rồi giả định mọi state ứng dụng tự biến mất. Đặc biệt, Netty không thể release thay một `ByteBuf` mà code của bạn đã retain và giữ trong collection riêng.

### 11.2. Cleanup có nên nằm trong channelUnregistered?

Thông thường, cleanup session gắn với connection nên thực hiện ở `channelInactive` vì đây là event biểu thị Channel không còn active. `channelUnregistered` biểu thị lifecycle đăng ký EventLoop kết thúc và có thể hữu ích cho resource phụ thuộc registration. Nếu ứng dụng cần xử lý cả trường hợp Channel chưa từng active, hãy bổ sung cleanup idempotent ở lifecycle phù hợp thay vì chuyển mọi cleanup sang một event duy nhất.

## 12. Gửi greeting sau TLS handshake

Với pipeline TLS, `SslHandler` thường đặt trước frame decoder và application codec:

~~~text
Inbound:
Socket ciphertext
  -> SslHandler decrypt
  -> frame decoder
  -> String decoder
  -> greeting/business handlers

Outbound:
Greeting/business handlers
  -> String encoder
  -> frame encoder
  -> SslHandler encrypt
  -> Socket ciphertext
~~~

`channelActive` vẫn là event của TCP Channel; nó có thể xảy ra trước khi TLS handshake hoàn tất. Nếu greeting là application plaintext cần được bảo vệ bởi TLS, chờ `handshakeFuture` thành công:

~~~java
import io.netty.handler.ssl.SslHandler;

private void startGreeting(
        ChannelHandlerContext ctx, ConnectionState state) {

    SslHandler sslHandler =
        ctx.pipeline().get(SslHandler.class);

    if (sslHandler == null) {
        sendGreeting(ctx, state);
        return;
    }

    sslHandler.handshakeFuture().addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
            return;
        }

        // Đưa callback về EventLoop của Channel.
        ctx.executor().execute(() -> {
            if (ctx.channel().isActive()) {
                sendGreeting(ctx, state);
            }
        });
    });
}
~~~

`sendGreeting` vẫn cần kiểm tra `greetingQueued` và Channel active, giống handler trước. Nếu handshake thất bại, đóng connection và cleanup state qua lifecycle.

**Không chỉ trì hoãn greeting mà bỏ qua các application writes khác.** Business handlers cũng phải chờ trạng thái TLS/protocol negotiation sẵn sàng trước khi gửi dữ liệu ứng dụng. Nếu downstream gửi dữ liệu trong `channelActive` trước handshake, nó có thể được SslHandler giữ lại và mã hóa khi handshake hoàn tất theo cơ chế pipeline; nhưng protocol vẫn nên có một trạng thái readiness rõ ràng để kiểm soát thứ tự và policy.

## 13. Greeting failure, close và backpressure

Greeting thường nhỏ, nhưng vẫn là một outbound write. Có thể thất bại do Channel đã đóng, transport lỗi hoặc outbound buffer gặp vấn đề. Luôn quan sát `ChannelFuture` nếu bước tiếp theo phụ thuộc kết quả ghi.

~~~java
ChannelFuture future =
    ctx.writeAndFlush("WELCOME\r\n");

future.addListener(result -> {
    if (result.isSuccess()) {
        // Greeting đã được ghi theo local transport contract.
    } else {
        // Ghi metric/lỗi đã lọc và đóng Channel.
        ctx.close();
    }
});
~~~

Không giữ state ở trạng thái “đã gửi thành công” trước khi future thành công. Có thể tách các trạng thái:

| State flag | Ý nghĩa |
| --- | --- |
| `greetingQueued` | Đã đưa greeting vào outbound pipeline |
| `greetingWriteSucceeded` | Future của write hoàn tất thành công ở local transport |
| `clientReady` | Chỉ true sau khi nhận ACK/ready message theo protocol |
| `authenticated` | Chỉ true sau khi authentication thành công |

### 13.1. Write success không phải application ACK

`ChannelFuture.isSuccess()` không chứng minh peer application đã parse greeting. Nếu server cần biết client đã sẵn sàng, protocol cần message phản hồi như `READY <version>` và timeout tương ứng. TCP ACK cũng là thông tin ở tầng transport, không thay thế xác nhận nghiệp vụ.

### 13.2. Greeting không được tạo hàng đợi vô hạn

Greeting một lần trên mỗi connection thường nhỏ, nhưng nếu server còn gửi metadata/configuration lớn thì cần giới hạn kích thước và xem `Channel.isWritable()`. Không enqueue nhiều message khởi tạo khi Channel không writable. Dùng `WriteBufferWaterMark`, bounded queue và timeout theo thiết kế tải.

## 14. Idle timeout và vòng đời connection

Một server có thể dùng `IdleStateHandler` để phát event khi connection không có inbound/outbound activity trong khoảng thời gian xác định:

~~~java
import io.netty.handler.timeout.IdleStateHandler;
import io.netty.handler.timeout.IdleState;
import java.util.concurrent.TimeUnit;

ch.pipeline()
    .addLast("idle",
        new IdleStateHandler(60, 0, 0, TimeUnit.SECONDS))
    .addLast("greeting", new GreetingHandler());
~~~

Trong ví dụ, 60 giây reader idle sẽ phát `IdleStateEvent`. Handler có thể override `userEventTriggered` để đóng Channel hoặc gửi ping theo protocol:

~~~java
import io.netty.handler.timeout.IdleStateEvent;

@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object event) {
    if (event instanceof IdleStateEvent idle
            && idle.state() == IdleState.READER_IDLE) {
        ctx.close();
        return;
    }
    ctx.fireUserEventTriggered(event);
}
~~~

Idle timeout bảo vệ connection giữ state quá lâu mà không hoạt động, nhưng cần chọn giá trị theo latency/network thực tế. Không dùng timeout quá ngắn khiến client hợp lệ bị ngắt. Nếu protocol có heartbeat, cần phân biệt idle ở tầng TCP với heartbeat/ACK ở tầng ứng dụng.

## 15. Kiểm thử greeting và connection state bằng EmbeddedChannel

`EmbeddedChannel` có thể kích hoạt lifecycle events và cho phép kiểm tra outbound greeting mà không cần mở TCP socket thật. Đặt `StringEncoder` trước GreetingHandler để String outbound được encode thành ByteBuf như pipeline production.

### 15.1. Test greeting được gửi khi Channel active

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GreetingHandlerTest {

    @Test
    void sendsGreetingAndCreatesConnectionState() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new GreetingTcpServer.GreetingHandler());

        try {
            GreetingTcpServer.ConnectionState state =
                ch.attr(GreetingTcpServer.STATE_KEY).get();

            assertNotNull(state);
            assertTrue(state.connectionId > 0);
            assertTrue(state.greetingQueued);

            ch.runPendingTasks();

            ByteBuf greeting = ch.readOutbound();
            assertNotNull(greeting);
            try {
                String text = greeting.toString(
                    StandardCharsets.UTF_8);
                assertTrue(text.startsWith("WELCOME "));
                assertTrue(text.endsWith("\r\n"));
            } finally {
                greeting.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 15.2. Test state được cô lập giữa hai Channel

Các method test từ mục này trở đi đặt trong cùng class `GreetingHandlerTest` ở cùng package với `GreetingTcpServer`, để có thể truy cập các nested types và field package-private trong ví dụ.

~~~java
@Test
void eachChannelGetsItsOwnConnectionState() {
    EmbeddedChannel first = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.GreetingHandler());
    EmbeddedChannel second = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.GreetingHandler());

    try {
        GreetingTcpServer.ConnectionState a =
            first.attr(GreetingTcpServer.STATE_KEY).get();
        GreetingTcpServer.ConnectionState b =
            second.attr(GreetingTcpServer.STATE_KEY).get();

        assertNotNull(a);
        assertNotNull(b);
        assertNotSame(a, b);
        assertNotEquals(a.connectionId, b.connectionId);
    } finally {
        first.finishAndReleaseAll();
        second.finishAndReleaseAll();
    }
}
~~~

### 15.3. Test channelInactive xóa state

~~~java
@Test
void channelInactiveClearsConnectionState() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.GreetingHandler());

    try {
        assertNotNull(ch.attr(GreetingTcpServer.STATE_KEY).get());

        // Greeting đã được tạo; release outbound trước khi đóng.
        ByteBuf greeting = ch.readOutbound();
        assertNotNull(greeting);
        greeting.release();

        ch.close();

        assertNull(ch.attr(GreetingTcpServer.STATE_KEY).get());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 15.4. Test command handler cập nhật state

~~~java
@Test
void pingUpdatesConnectionStateAndWritesPong() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.CommandHandler());

    try {
        GreetingTcpServer.ConnectionState state =
            new GreetingTcpServer.ConnectionState(99, System.nanoTime());
        ch.attr(GreetingTcpServer.STATE_KEY).set(state);

        assertFalse(ch.writeInbound("PING"));

        assertEquals(1, state.requestsReceived);

        ByteBuf response = ch.readOutbound();
        assertNotNull(response);
        try {
            assertEquals("PONG\r\n",
                response.toString(StandardCharsets.UTF_8));
        } finally {
            response.release();
        }
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 15.5. Test greeting không bị gửi lặp

~~~java
@Test
void repeatedActiveEventDoesNotQueueAnotherGreeting() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.GreetingHandler());

    try {
        ByteBuf first = ch.readOutbound();
        assertNotNull(first);
        first.release();

        // Mô phỏng event lặp để kiểm tra guard idempotent.
        ch.pipeline().fireChannelActive();
        assertNull(ch.readOutbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 15.6. Ownership trong test

- String không phải reference-counted object; nhưng outbound encoder tạo ByteBuf.
- ByteBuf lấy từ `readOutbound` thuộc trách nhiệm test và phải release.
- `finishAndReleaseAll()` dọn message còn trong queue, không thay thế release buffer đã lấy ra.
- `EmbeddedChannel` kiểm tra lifecycle/pipeline logic; nó không chứng minh greeting đã đến client qua NIC hay TLS handshake hoạt động trên socket thật.
- Để test TLS thực tế, cần integration test với client/server TLS và certificate/trust configuration phù hợp.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Không gửi greeting | Cài handler ở parent server Channel thay vì child | Cài qua `childHandler` |
| Greeting gửi trước khi socket active | Gửi trong `channelRegistered` | Gửi ở `channelActive` |
| String outbound không được encode | Encoder nằm sau context gọi `ctx.write` | Đặt encoder trước writer handler |
| Client nhận greeting trùng | Không có cờ idempotent hoặc nhiều handler cùng gửi | Một owner, `greetingQueued` |
| Client A nhận state của B | Mutable field trong shared handler | `Channel.attr` hoặc handler riêng |
| State còn sau khi đóng | Không cleanup ở inactive | `getAndSet(null)` trong cleanup |
| State bị race | Thread pool sửa field cùng EventLoop | Marshal về `ctx.executor()` |
| Greeting TLS bị gửi quá sớm | TCP active nhưng TLS chưa handshake | Chờ `handshakeFuture` |
| Future write lỗi nhưng connection vẫn tồn tại | Không xử lý future failure | Listener và close/policy |
| Nghĩ write success là client đã đọc | Nhầm local write completion với ACK | Định nghĩa application READY/ACK |
| Channel đóng nhưng task vẫn giữ buffer | Async task không có cancellation cleanup | Cancel/drain/release theo ownership |
| Idle client giữ session mãi | Thiếu timeout/quota | IdleStateHandler và connection policy |
| Greeting lớn làm queue tăng | Không giới hạn outbound | Bounded queue và watermarks |

## 17. Checklist review TCP greeting và connection state

- [ ] Greeting được gửi trên child Channel sau khi TCP Channel active.
- [ ] State được tạo trước khi handler phía sau xử lý lifecycle/request.
- [ ] Mỗi Channel có state riêng; không dùng shared mutable field.
- [ ] `AttributeKey` là static final và có kiểu rõ ràng.
- [ ] State có lifetime gắn với connection và được xóa khi inactive.
- [ ] Mutable state chỉ được truy cập trên EventLoop hoặc có đồng bộ rõ.
- [ ] Greeting chỉ enqueue một lần theo protocol.
- [ ] Encoder nằm đúng phía outbound traversal của handler gọi write.
- [ ] Write Future được kiểm tra; failure có cleanup/close policy.
- [ ] Không gọi `sync`/`await`/blocking I/O trong EventLoop.
- [ ] Với TLS, application greeting chờ handshake thành công.
- [ ] Write success không bị nhầm thành application ACK.
- [ ] Connection state không giữ ByteBuf hoặc resource không cần thiết.
- [ ] Async task được cleanup khi Channel đóng/cancel/timeout.
- [ ] Có idle timeout, connection quota và backpressure phù hợp.
- [ ] Test greeting, state isolation, command, inactive cleanup và ByteBuf outbound release.
- [ ] Integration test riêng xác minh socket/TLS khi cần.

## 18. Bài tập thực hành

**Bài A — lifecycle.** Vẽ thứ tự `channelRegistered`, `channelActive`, `channelInactive` và `channelUnregistered` cho child Channel. Vì sao gửi greeting ở `channelActive` hợp lý hơn `channelRegistered`?

**Bài B — state isolation.** Tạo hai EmbeddedChannel, mỗi Channel có một ConnectionState. Chứng minh thay đổi `requestsReceived` của A không ảnh hưởng B.

**Bài C — outbound pipeline.** Đặt `StringEncoder` sau GreetingHandler rồi gọi `ctx.writeAndFlush(String)`. Dự đoán handler nào được gọi và sửa thứ tự để String được encode.

**Bài D — greeting idempotent.** Phát lại channelActive trong test và xác minh chỉ có một greeting. Nêu trường hợp nào một protocol thực sự cần gửi lại greeting.

**Bài E — write failure.** Tạo outbound handler cố tình reject write và fail promise. Xác minh GreetingHandler/connection policy đóng Channel và không đánh dấu greeting thành công.

**Bài F — TLS.** Thay pipeline plaintext bằng `SslHandler`. Viết logic chỉ gửi greeting sau `handshakeFuture` success; test handshake failure dẫn tới close.

**Bài G — async access.** Một worker thread cần cập nhật last activity và gửi response. Chuyển công việc về EventLoop, kiểm tra Channel active và xử lý state đã bị cleanup.

**Bài H — inactive cleanup.** Tạo task/timer gắn với connection rồi đóng Channel. Thiết kế cleanup idempotent cho timer, queue, retained ByteBuf và attribute.

**Bài I — heartbeat.** Dùng `IdleStateHandler` để phát hiện reader idle. Thiết kế heartbeat request/ACK và phân biệt timeout transport với timeout ứng dụng.

## 19. Tài liệu tham khảo

- [Netty ServerBootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html) — parent/child groups và childHandler.
- [Netty Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html) — lifecycle, attributes, write và close.
- [Netty ChannelHandlerContext API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — propagation, executor, outbound operations.
- [Netty ChannelPipeline API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — thứ tự inbound/outbound handlers.
- [Netty AttributeKey API](https://netty.io/4.1/api/io/netty/util/AttributeKey.html) — key gắn metadata vào Channel.
- [Netty Attribute API](https://netty.io/4.1/api/io/netty/util/Attribute.html) — get/set/setIfAbsent/getAndSet.
- [Netty ChannelFuture API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html) — theo dõi kết quả I/O bất đồng bộ.
- [Netty ChannelFutureListener API](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html) — callback khi future hoàn tất.
- [Netty IdleStateHandler API](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html) — idle events.
- [Netty SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS handshake và record processing.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử handler và lifecycle.

**Kết luận:** TCP greeting nên được gửi trên **child Channel khi connection active**, sau khi tạo state riêng cho Channel và trước khi application handler bắt đầu xử lý request. `Channel.attr` giúp nhiều handler chia sẻ connection metadata, còn `channelInactive` là ranh giới để cleanup. Gửi bằng `writeAndFlush` và xử lý `ChannelFuture` bất đồng bộ; với TLS, chờ handshake trước greeting. Giữ state trên EventLoop, không nhầm write success với ACK ứng dụng và kiểm thử lifecycle/state isolation bằng `EmbeddedChannel`. Các ví dụ minh họa API Netty 4.x; Content QA chuyên môn và kiểm thử tích hợp thực tế thuộc bước tiếp theo của quy trình.
