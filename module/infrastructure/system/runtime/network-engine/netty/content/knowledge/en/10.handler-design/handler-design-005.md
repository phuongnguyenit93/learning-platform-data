# handlerAdded, handlerRemoved và vòng đời tài nguyên

> **Chương:** Thiết kế Handler  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Khởi tạo, bàn giao và thu hồi tài nguyên của ChannelHandler trong Netty khi thêm/xóa handler, kết nối đóng hoặc pipeline thay đổi.

Một handler của Netty không chỉ nhận **channelRead** hoặc gọi **writeAndFlush**. Nó còn được **gắn vào một vị trí trong ChannelPipeline**, có thể sở hữu bộ nhớ, timer, trạng thái phiên hoặc đăng ký với một thành phần khác; sau đó handler có thể được **gỡ khỏi pipeline** ngay cả khi Channel vẫn hoạt động. Hai callback **handlerAdded(...)** và **handlerRemoved(...)** là điểm móc vòng đời cho việc này.

Sai lầm phổ biến là chỉ dọn tài nguyên trong **channelInactive(...)**, hoặc chỉ dọn trong **handlerRemoved(...)**, rồi giả định chúng luôn xuất hiện cùng lúc. Trên thực tế, một handler có thể bị thay thế khi kết nối vẫn active; một kết nối có thể inactive trước khi pipeline hoàn tất tháo gỡ; quá trình khởi tạo có thể thất bại ngay giữa **handlerAdded**. Nếu không quy định rõ quyền sở hữu tài nguyên, kết quả có thể là timer chạy sau khi handler đã bị gỡ, ByteBuf bị dùng sau release, rò rỉ bộ nhớ hoặc callback chạm vào phiên đã đóng.

Bài này thuộc **RUNTIME_NETWORK_ENGINE_NETTY**, phục vụ việc xây dựng client/server mạng bất đồng bộ với EventLoop, Channel, pipeline handler, codec và TCP/UDP. Nguyên tắc được áp dụng trực tiếp cho quản lý **ByteBuf và reference counting**, **backpressure**, **TLS**, kiểm thử **EmbeddedChannel** và yêu cầu **không chặn EventLoop**.

**Mục tiêu học tập:**

1. Phân biệt vòng đời **context/handler** với vòng đời **Channel và phiên TCP/UDP**.
2. Hiểu thời điểm và tác dụng của **handlerAdded**, **handlerRemoved**, **channelActive** và **channelInactive**.
3. Gắn từng tài nguyên với đúng chủ sở hữu và viết **cleanup idempotent**.
4. Xử lý trường hợp thêm handler động, xóa handler trước khi Channel đóng và khởi tạo thất bại một phần.
5. Thực hiện ví dụ Java Netty có buffer/timer được dọn đúng, và kiểm tra bằng **EmbeddedChannel**.

## 1. Bốn callback có tên gần nhau nhưng ý nghĩa khác nhau

| Callback | Gắn với cái gì? | Khi thường được gọi? | Công việc phù hợp |
| --- | --- | --- | --- |
| **handlerAdded(ctx)** | Handler/context | Handler được thêm vào pipeline và trở nên sẵn sàng xử lý sự kiện theo quy tắc Netty | Tạo state theo context, đăng ký tài nguyên phục vụ handler, thiết lập bookkeeping |
| **handlerRemoved(ctx)** | Handler/context | Handler bị gỡ khỏi pipeline, kể cả do thay thế hoặc teardown | Hủy timer, gỡ listener, giải phóng tài nguyên handler còn giữ |
| **channelActive(ctx)** | Trạng thái Channel | Channel chuyển sang active và sự kiện được phát tới inbound handler | Bắt đầu logic phiên, heartbeat/deadline, handshake ứng dụng |
| **channelInactive(ctx)** | Trạng thái Channel | Channel chuyển sang inactive và sự kiện được phát tới inbound handler | Hủy request pending, đóng phiên, ngừng công việc phụ thuộc kết nối |

**Điểm mấu chốt:** **handlerAdded không đồng nghĩa kết nối TCP đã thiết lập**, còn **handlerRemoved không đồng nghĩa kết nối đã đóng**.

Ví dụ một server dùng pipeline:

~~~text
HEAD -> SslHandler -> FrameDecoder -> AuthHandler -> BusinessHandler -> TAIL
~~~

Sau khi xác thực, ứng dụng có thể thực hiện:

~~~java
// Minh họa thay đổi pipeline sau giai đoạn đăng nhập:
ctx.pipeline().remove("auth");
~~~

Nếu AuthHandler được remove khi Channel vẫn active, **AuthHandler.handlerRemoved(...)** là nơi phù hợp để thu hồi state và timer riêng của giai đoạn xác thực. Đừng đợi **AuthHandler.channelInactive(...)**: handler đã rời pipeline nên nó có thể không còn nhận sự kiện inactive về sau.

Ngược lại, khi Channel mất kết nối, **channelInactive** cho phép hủy công việc của phiên ngay lúc đó. Việc tháo các handler còn lại khỏi pipeline có thể diễn ra sau đó trong quá trình kết thúc vòng đời Channel. Không nên buộc logic cleanup phụ thuộc vào việc hai callback xảy ra đồng thời hoặc theo một mốc thời gian tuyệt đối trong mọi trường hợp.

## 2. Thứ tự sự kiện trong một pipeline

### 2.1. Khởi tạo thông thường của server TCP

Một server thường cài handler trong **ChannelInitializer.initChannel(...)** khi tạo Channel mới:

~~~mermaid
flowchart TD
    A["Tạo Channel con"] --> B["ChannelInitializer lắp pipeline"]
    B --> C["handlerAdded cho các handler"]
    C --> D["Channel đăng ký / trở nên active"]
    D --> E["channelActive đi qua pipeline"]
    E --> F["channelRead, write, user events ..."]
    F --> G["Kết nối trở nên inactive"]
    G --> H["channelInactive và cleanup theo phiên"]
    H --> I["Teardown / remove các handler còn lại"]
    I --> J["handlerRemoved nếu được gỡ"]
~~~

Đây là **sơ đồ khái niệm**, không phải cam kết rằng mọi handlerAdded đều diễn ra trước mọi callback đăng ký trên mọi đường tạo Channel. Netty có thể **hoãn callback handlerAdded cho đến khi Channel được đăng ký** nếu handler được thêm khi pipeline chưa ở trạng thái registered. Hãy dựa vào ý nghĩa sự kiện, không dựa vào một thứ tự duy nhất áp dụng cho mọi transport/đường bootstrap.

**Tình trạng Channel khác tình trạng handler**: handler có thể được thêm trước lúc đăng ký, khi đang active, hoặc bị thay thế giữa phiên. Các callback lifecycle được Netty điều phối theo executor liên quan; nếu thêm/xóa từ một thread ngoài, không được tự giả định callback xử lý state đã chạy ngay trong thread caller.

### 2.2. Thêm handler vào Channel đã active

~~~text
Channel đã active
    |
pipeline.addLast("metrics", new MetricsHandler())
    |
handlerAdded(metrics)
    |
Các sự kiện phát sinh sau đó có thể đi qua metrics
    |
pipeline.remove("metrics")
    |
handlerRemoved(metrics), Channel vẫn active
~~~

**Netty không tự phát lại channelActive cho một handler vừa được thêm vào Channel đã active** chỉ vì handler đó mới được cài. Nếu một handler cần bắt đầu timer ngay khi được cài vào kết nối đang chạy, nó có thể kiểm tra **ctx.channel().isActive() trong handlerAdded** và dùng một phương thức **startIfNeeded(...)** dùng chung với channelActive. Phương thức đó phải chống khởi chạy hai lần.

### 2.3. Gỡ hoặc thay thế một handler

Các API thường gặp:

~~~java
ChannelPipeline pipeline = ctx.pipeline();

// Thêm handler sau một handler đã biết tên.
pipeline.addAfter("frame", "trace", new TraceHandler());

// Thay bằng instance mới.
pipeline.replace("trace", "traceV2", new TraceHandler());

// Gỡ một handler riêng.
pipeline.remove("traceV2");
~~~

**TraceHandler** là class minh họa cần được ứng dụng định nghĩa. Việc thay thế thường làm handler cũ nhận callback **handlerRemoved**, handler mới nhận **handlerAdded**, với sự điều phối của pipeline. Tài nguyên do handler cũ giữ **không tự chuyển sang handler mới**. Nếu muốn tái sử dụng state, cần quy trình bàn giao có kiểm soát, tránh release trước khi bên nhận giữ được quyền sở hữu.

## 3. Quyền sở hữu tài nguyên quan trọng hơn tên callback

Trước khi viết một dòng cleanup, phân loại tài nguyên theo **phạm vi và chủ sở hữu**:

| Tài nguyên | Chủ sở hữu điển hình | Acquire khi nào? | Release khi nào? |
| --- | --- | --- | --- |
| Bộ đệm ByteBuf chỉ dùng bởi một handler | Handler instance/context | handlerAdded hoặc khi phát sinh thông điệp | handlerRemoved, khi kết nối mất hoặc ngay khi xử lý xong, tùy thời gian sống |
| Timer đăng ký cho handler | Handler/context | handlerAdded hoặc channelActive | handlerRemoved **và/hoặc** channelInactive; hủy idempotent |
| Map pending request của một kết nối | Session/Channel | Khi khởi động phiên hoặc nhận request | channelInactive, timeout, close hoặc theo lifecycle manager |
| Trạng thái xác thực trong handler | Handler phiên đăng nhập | handlerAdded/auth begin | handlerRemoved, auth success/failure hoặc session end |
| Socket TCP/UDP / Channel | Bootstrap/session manager | bind/connect/accept | close() do thành phần quản lý Channel |
| EventLoopGroup và executor dùng chung | Server/application lifecycle | Khi tạo server | Shutdown theo lifecycle owner, **không** tùy tiện trong handlerRemoved |
| SslContext dùng chung | TLS manager | Startup server | Sau khi những phiên dùng nó đã ngừng, theo hợp đồng provider |
| SslHandler dành cho một Channel | Pipeline/phiên | Cài vào pipeline | Teardown handler/Channel theo Netty và provider |
| Listener vào service bên ngoài | Handler hoặc lifecycle manager | Khi subscribe | Unsubscribe ở đúng vòng đời, tránh callback tới state cũ |
| ByteBuf đã chuyển cho outbound | Đường ghi/outbound sau khi bàn giao | Khi write | Theo hợp đồng outbound, không release lại từ handler gửi |

**Owned / borrowed / shared** là ba khái niệm cần tách bạch. Handler chỉ được release tài nguyên nó **sở hữu**. Nếu dùng một executor chia sẻ cho toàn server, một handler bị remove không được **shutdown()** executor đó. Nếu nhận một ByteBuf từ upstream và chỉ chuyển tiếp bằng **ctx.fireChannelRead(msg)**, handler không được tự release chính tham chiếu vừa bàn giao.

### Ma trận theo callback

| Hành vi | handlerAdded | channelActive | channelInactive | handlerRemoved |
| --- | --- | --- | --- | --- |
| Tạo state per-context cần tồn tại khi handler cài đặt | Thường phù hợp | Có thể quá muộn | Không | Không |
| Gửi lời chào khi socket sẵn sàng | Không mặc định | Thường phù hợp | Không | Không |
| Bắt đầu timeout tính từ khi phiên active | Không mặc định | Thường phù hợp | Không | Không |
| Hủy timeout phiên khi kết nối đóng | Không | Không | Có | Dự phòng khi handler bị gỡ trước |
| Release ByteBuf cache do handler giữ | Không | Không | Có thể, nếu phiên không còn dùng | Bắt buộc khi handler rời pipeline nếu vẫn giữ |
| Shutdown EventLoopGroup chung | Không | Không | Không | Không |

**Không có một callback “đóng mọi thứ” phù hợp cho mọi resource.** Điều đúng là xác định sự kiện kết thúc vòng đời của **chính resource đó**, rồi đảm bảo mọi đường kết thúc có thể gọi cùng một hàm cleanup an toàn.

## 4. Cleanup idempotent và xử lý khởi tạo thất bại một phần

**Idempotent cleanup** nghĩa là gọi cleanup lần thứ hai không release thêm một buffer đã release, không hủy một timer không tồn tại, không báo lỗi vì trạng thái đã được xóa. Ví dụ:

~~~java
private ByteBuf ownedBuffer;
private ScheduledFuture<?> timeoutTask;

private void cleanup() {
    if (timeoutTask != null) {
        timeoutTask.cancel(false);
        timeoutTask = null;
    }
    if (ownedBuffer != null) {
        ByteBuf toRelease = ownedBuffer;
        ownedBuffer = null;
        toRelease.release(); // Chỉ release tham chiếu handler còn sở hữu.
    }
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    cleanup();
    ctx.fireChannelInactive();
}

@Override
public void handlerRemoved(ChannelHandlerContext ctx) {
    cleanup(); // Nếu đã gọi từ channelInactive thì không release lần hai.
}
~~~

Đoạn này là **một phần class handler minh họa**, với kiểu/import Netty và **java.util.concurrent.ScheduledFuture** tương ứng. Nó giả định mọi thao tác trên các field được **tuần tự hóa trên executor sở hữu handler**. Nếu các thread khác truy cập các field đó, chỉ đặt null không tự giải quyết race; cần điều phối về **ctx.executor()** hoặc đồng bộ rõ ràng.

### Lỗi ngay trong handlerAdded

**handlerAdded** cũng có thể thất bại khi tạo buffer, đăng ký listener hoặc đọc metadata. Không nên giả định **handlerRemoved luôn kịp thu hồi mọi thứ** nếu một thao tác đã acquire được resource rồi ném exception giữa chừng.

Mẫu acquire an toàn:

~~~java
@Override
public void handlerAdded(ChannelHandlerContext ctx) {
    ByteBuf candidate = ctx.alloc().buffer(32);
    try {
        candidate.writeBytes("WELCOME\n".getBytes(StandardCharsets.UTF_8));
        ownedBuffer = candidate; // Chuyển quyền sở hữu sau khi tạo thành công.
    } catch (RuntimeException | Error failure) {
        candidate.release(); // Cleanup resource vừa acquire thất bại.
        throw failure;
    }
}
~~~

Nếu một handler sở hữu **nhiều tài nguyên**, phải dọn cả những tài nguyên acquire thành công trước khi bước sau thất bại. Có thể dùng try/finally, hàm cleanup theo trạng thái, hoặc một danh sách cleanup actions theo thứ tự ngược acquire. Đừng giữ trạng thái “khởi tạo nửa chừng” rồi tiếp tục phục vụ request.

### Tránh double release khi hai callback cùng gọi cleanup

~~~text
channelInactive --> cleanup() --> release ownedBuffer; ownedBuffer = null
         |
         v
handlerRemoved --> cleanup() --> ownedBuffer == null --> không release lại
~~~

Ngược lại, nếu handler bị remove **trước khi Channel inactive**, **handlerRemoved** vẫn thực hiện cleanup ngay, không cần chờ kết nối đóng.

**Hạn chế của cleanup trong callback:** Không nên thực hiện việc chặn lâu, chẳng hạn **future.sync()**, **Thread.sleep()**, gọi DB đồng bộ hoặc chờ executor shutdown trong handlerRemoved/channelInactive. Các callback này có thể chạy trên EventLoop của Channel. Nếu cần đóng dịch vụ ngoài Netty có thời gian dài, giao cho lifecycle manager/executor khác; tài nguyên nào phải release ngay vẫn cần được xử lý có kiểm soát.

## 5. Ví dụ Java Netty: một handler sở hữu ByteBuf và deadline của phiên

Ví dụ dưới đây dùng **Netty 4.1.x** và TCP theo giao thức dòng UTF-8. Khi một kết nối active, **SessionLifecycleHandler** gửi lời chào **WELCOME** và đặt timer giới hạn thời gian tồn tại của phiên là 60 giây. **EchoHandler** trả lại những dòng client gửi vào.

Đặc điểm quan trọng: **SessionLifecycleHandler được tạo riêng cho mỗi Channel**, sở hữu một **ByteBuf mẫu** và một **ScheduledFuture**. Cleanup được gọi từ **cả channelInactive và handlerRemoved**, có thể gọi lặp mà không release buffer hai lần. Để hỗ trợ handler có thể được thêm động vào một Channel đã active, hàm **startIfNeeded** được gọi từ cả handlerAdded và channelActive.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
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
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class HandlerLifecycleServer {
    static final class SessionLifecycleHandler
            extends ChannelInboundHandlerAdapter {

        private ByteBuf welcomeTemplate;
        private ScheduledFuture<?> lifetimeTimer;
        private boolean started;

        @Override
        public void handlerAdded(ChannelHandlerContext ctx) {
            // Mỗi handler instance sở hữu một ByteBuf riêng.
            // Nếu tạo dữ liệu hoặc bắt đầu phiên thất bại,
            // dọn mọi tài nguyên vừa acquire ngay tại chỗ.
            ByteBuf candidate = ctx.alloc().buffer(32);
            boolean adopted = false;
            try {
                candidate.writeBytes(
                    "WELCOME\n".getBytes(StandardCharsets.UTF_8));
                welcomeTemplate = candidate;
                adopted = true;

                // Cho trường hợp handler được thêm vào Channel đã active.
                if (ctx.channel().isActive()) {
                    startIfNeeded(ctx);
                }
            } catch (RuntimeException | Error failure) {
                // Không phụ thuộc handlerRemoved có kịp chạy khi
                // chính handlerAdded báo lỗi hay không.
                if (adopted) {
                    cleanup();
                } else {
                    candidate.release();
                }
                throw failure;
            }
        }

        private void startIfNeeded(ChannelHandlerContext ctx) {
            if (started) return;

            // Đây là lifetime deadline, KHÔNG phải idle timeout.
            lifetimeTimer = ctx.executor().schedule(
                () -> {
                    if (ctx.channel().isActive()) {
                        ctx.close();
                    }
                },
                60, TimeUnit.SECONDS);
            started = true;

            // retainedDuplicate() giữ một reference cho outbound;
            // template vẫn thuộc quyền sở hữu của handler.
            ctx.writeAndFlush(welcomeTemplate.retainedDuplicate())
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println(
                           "Không gửi được lời chào: " + future.cause());
                       future.channel().close();
                   }
               });
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            startIfNeeded(ctx);
            ctx.fireChannelActive(); // Cho handler inbound phía sau.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            cleanup();
            ctx.fireChannelInactive();
        }

        @Override
        public void handlerRemoved(ChannelHandlerContext ctx) {
            cleanup(); // Cũng xử lý khi remove trên Channel vẫn active.
        }

        private void cleanup() {
            if (lifetimeTimer != null) {
                lifetimeTimer.cancel(false);
                lifetimeTimer = null;
            }

            if (welcomeTemplate != null) {
                ByteBuf owned = welcomeTemplate;
                welcomeTemplate = null;
                owned.release();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Session error: " + cause);
            ctx.close(); // Dẫn tới cleanup ở đường đóng kết nối.
        }

        // Chỉ để minh họa cách test lifecycle trong cùng package:
        ByteBuf ownedTemplateForTest() {
            return welcomeTemplate;
        }

        ScheduledFuture<?> deadlineForTest() {
            return lifetimeTimer;
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("echo: " + line + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println(
                           "Không ghi được phản hồi: " + future.cause());
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Echo error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("session",
                                new SessionLifecycleHandler())
                            .addLast("frame",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("echo", new EchoHandler());
                    }
                });

            // Chỉ main chờ bind/close; EventLoop không bị sync() chặn.
            Channel listening = bootstrap.bind("127.0.0.1", 8080)
                                         .sync().channel();
            System.out.println("Listening on 127.0.0.1:8080");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Chương trình minh họa có thể dùng các module Netty tương ứng hoặc dependency **io.netty:netty-all** cùng một phiên bản được bảo trì thuộc nhánh 4.1.x. Nếu có **netcat**, sau khi chạy server, mở một terminal khác và dùng **nc 127.0.0.1 8080**. Client nhận một dòng **WELCOME**, rồi gửi **xin chao** và nhận lại **echo: xin chao**.

### Tại sao code này không bị double release?

**welcomeTemplate** là ByteBuf gốc do handler sở hữu. Khi gửi lời chào, mã tạo một **retainedDuplicate()**. Tại thời điểm tạo duplicate, reference count của vùng nhớ chia sẻ tăng lên. Tham chiếu outbound do đường ghi sở hữu; template gốc vẫn do handler sở hữu.

~~~text
handlerAdded:
  welcomeTemplate                refCnt = 1  (sở hữu bởi handler)

startIfNeeded:
  outbound = retainedDuplicate() refCnt = 2  (cùng vùng nhớ)

write hoàn tất:
  outbound được transport quản lý / release theo hợp đồng
                                 refCnt thường trở về 1

channelInactive hoặc handlerRemoved:
  release welcomeTemplate         refCnt về 0 nếu không còn owner khác

cleanup lần hai:
  welcomeTemplate == null         không release thêm
~~~

Các con số ở trên minh họa trường hợp một lượt gửi và không có owner ngoài; **thời điểm release outbound phụ thuộc transport và đường xử lý thực tế**. Không viết code dựa vào giả định write Future thành công đồng nghĩa peer đã nhận dữ liệu. Nếu handler bị remove trong khi outbound đang giữ duplicate, release tham chiếu của handler vẫn an toàn vì outbound giữ tham chiếu độc lập.

**Vì sao không sử dụng StringEncoder cho lời chào?** Lệnh ghi lời chào xuất phát từ context của **SessionLifecycleHandler**, nằm **trước StringEncoder** trong pipeline. Outbound từ ctx đi về Head và sẽ bỏ qua encoder ở phía sau. Điều này **có chủ đích** vì lời chào đã được tạo thành **ByteBuf UTF-8**. Trong khi đó, lệnh ghi từ **EchoHandler** đi ngược về Head **qua StringEncoder**, nên EchoHandler có thể ghi String.

**Đồng hồ của deadline:** Timer ở đây là giới hạn **60 giây tính từ khi bắt đầu phiên**. Nó không reset khi nhận dữ liệu; đừng nhầm với idle timeout. Nếu muốn đóng khi Channel không có hoạt động đọc/ghi trong một khoảng thời gian, nên cân nhắc **IdleStateHandler** hoặc tự reset timer có kiểm soát.

### Trách nhiệm cleanup vẫn áp dụng khi không có channelInactive

Nếu một thành phần khác gọi:

~~~java
channel.pipeline().remove("session");
~~~

trong khi TCP Channel vẫn active, **handlerRemoved** sẽ chạy và hủy timer, release template. EchoHandler còn lại vẫn có thể xử lý thông điệp vì Channel chưa đóng. Nếu sau đó Channel inactive, handler session đã bị gỡ sẽ không còn là nơi nhận callback; cleanup không bị bỏ sót do đã chạy ở handlerRemoved.

Ngược lại, khi kết nối đóng, **channelInactive** thực hiện cleanup sớm. Khi pipeline tháo handler ở giai đoạn sau, **handlerRemoved** gọi cleanup lần nữa nhưng không giải phóng thêm.

**Giới hạn ví dụ:** Bộ nhớ dùng cho template rất nhỏ và không có state phục hồi, timer là deadline tuyệt đối, và server chưa xử lý drain phiên đang chạy. Với nhiều kết nối, cần giới hạn số kết nối, byte buffer và các task đang chờ. Mẫu không đại diện cho tất cả tình huống lỗi JNI/TLS hoặc process bị kill (khi process chết đột ngột sẽ không có Java callback cleanup để bạn chủ động chạy).

## 6. Quy tắc cleanup với buffer đang được forward hoặc consume

Trong Netty, các đối tượng như **ByteBuf** và một số wrapper (ví dụ **DatagramPacket**) có reference counting. Vòng đời handler và vòng đời message là **hai phạm vi khác nhau**:

- Buffer lưu trong field của handler và còn được handler giữ đến lúc remove → cleanup theo handler.
- Buffer nhận từ **channelRead(...)** rồi chuyển tiếp cho downstream → downstream tiếp nhận ownership theo hợp đồng, handler không release thêm.
- Buffer nhận và tiêu thụ trong một callback → release ngay sau khi xử lý, không đợi handlerRemoved.
- Buffer được retain để xử lý async → nhánh async phải release khi xong, hủy hoặc lỗi; handlerRemoved cần phối hợp hủy các công việc đang giữ buffer.
- Buffer đã bàn giao cho outbound write → không release lại từ mã phát write trừ khi một API quy định rõ caller còn giữ ownership.

### Mẫu xử lý ByteBuf inbound

~~~java
// Trường hợp 1: chỉ quan sát rồi chuyển tiếp cho handler phía sau.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Ghi metric nhẹ, không giữ msg sau callback.
    ctx.fireChannelRead(msg);
}
~~~

~~~java
// Trường hợp 2: adapter tự tiêu thụ một ByteBuf.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        ByteBuf bytes = (ByteBuf) msg;
        consumeSynchronously(bytes);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

~~~java
// Trường hợp 3: SimpleChannelInboundHandler<ByteBuf> auto-release.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] copy = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), copy);
    // Worker có thể nhận bản sao riêng, không giữ msg đã auto-release.
    submitBoundedWork(copy);
}
~~~

Các tên **consumeSynchronously** và **submitBoundedWork** ở hai đoạn ngắn là các hàm nghiệp vụ minh họa; cần triển khai chính sách từ chối tải và lỗi khi đưa vào hệ thống thật. Không thực thi **cả hai đường chuyển tiếp và release cùng một tham chiếu**.

### Retain cho công việc bất đồng bộ

Nếu nhất thiết phải đưa ByteBuf gốc sang executor khác:

~~~java
// Giả định handler dùng autoRelease và có worker executor giới hạn.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf retained = msg.retainedDuplicate();
    try {
        workerExecutor.execute(() -> {
            try {
                processReadOnly(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException full) {
        retained.release(); // Task chưa nhận ownership.
        // Trả lỗi hoặc đóng phiên theo chính sách backpressure.
    }
}
~~~

Mẫu này chỉ an toàn khi **processReadOnly không đồng thời đụng vùng dữ liệu đang bị luồng khác sửa**, và worker có trách nhiệm release đúng một lần. **retainedDuplicate không tạo bản sao độc lập**; nếu cần bộ nhớ độc lập, dùng **copy()** (sau đó release bản sao theo ownership riêng). Trong handlerRemoved, không tự release những buffer đã được worker tiếp nhận trừ khi thiết kế hủy tác vụ có cơ chế xác nhận ownership rõ ràng, tránh worker release lần hai.

## 7. Kiểm thử vòng đời với EmbeddedChannel và JUnit 5

**EmbeddedChannel** cho phép cài pipeline, nhận outbound, kích hoạt việc close hoặc remove handler và kiểm tra reference count mà không mở socket thật. Nó đặc biệt hữu ích vì các lỗi **handlerRemoved** thường chỉ lộ ra khi thay pipeline giữa chừng, trong khi một test echo bình thường có thể không chạm tới đường cleanup.

Test dưới đây dùng đúng **SessionLifecycleHandler** và **EchoHandler** từ ví dụ ở mục 5; đặt test cùng package với class **HandlerLifecycleServer** để truy cập các nested class và accessor minh họa.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledFuture;

import static org.junit.jupiter.api.Assertions.*;

class HandlerLifecycleTest {

    @Test
    void removingHandlerReleasesResourcesWithoutClosingChannel() {
        HandlerLifecycleServer.SessionLifecycleHandler session =
            new HandlerLifecycleServer.SessionLifecycleHandler();

        EmbeddedChannel channel = new EmbeddedChannel(
            session,
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new HandlerLifecycleServer.EchoHandler()
        );

        try {
            // Khi EmbeddedChannel active, handler gửi WELCOME một lần.
            ByteBuf template = session.ownedTemplateForTest();
            ScheduledFuture<?> timer = session.deadlineForTest();
            assertNotNull(template);
            assertNotNull(timer);

            ByteBuf greeting = channel.readOutbound();
            assertNotNull(greeting);
            try {
                assertEquals("WELCOME\n",
                    greeting.toString(StandardCharsets.UTF_8));
            } finally {
                greeting.release();
            }

            // Khi không còn outbound duplicate, handler giữ 1 reference.
            assertEquals(1, template.refCnt());

            // Remove khi Channel vẫn active: handlerRemoved phải dọn tài nguyên.
            channel.pipeline().remove(session);
            channel.runPendingTasks();

            assertTrue(timer.isCancelled());
            assertEquals(0, template.refCnt());
            assertTrue(channel.isActive());

            // Các handler còn lại vẫn xử lý request bình thường.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("xin chao\n",
                    StandardCharsets.UTF_8)));

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("echo: xin chao\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void channelCloseCancelsTimerAndReleasesOwnedBuffer() {
        HandlerLifecycleServer.SessionLifecycleHandler session =
            new HandlerLifecycleServer.SessionLifecycleHandler();
        EmbeddedChannel channel = new EmbeddedChannel(session);

        try {
            ByteBuf template = session.ownedTemplateForTest();
            ScheduledFuture<?> timer = session.deadlineForTest();
            assertNotNull(template);
            assertNotNull(timer);

            // Dọn outbound message do EmbeddedChannel đang giữ.
            ByteBuf greeting = channel.readOutbound();
            assertNotNull(greeting);
            greeting.release();

            channel.close();
            channel.runPendingTasks();

            // channelInactive/teardown đều có thể gọi cleanup;
            // kết quả vẫn là release đúng một lần.
            assertTrue(timer.isCancelled());
            assertEquals(0, template.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Những điều test chứng minh

1. **handlerAdded** đã cấp phát template trước khi handler sử dụng.
2. **channelActive** đã tạo deadline và gửi một bản **retainedDuplicate** outbound.
3. Sau khi test release outbound message, **template gốc** vẫn có reference riêng.
4. **pipeline.remove(session)** làm timer bị hủy và template được release dù Channel vẫn active.
5. Handler nghiệp vụ còn lại tiếp tục hoạt động sau khi session handler bị remove.
6. **channel.close()** cũng kích hoạt đường cleanup mà không double release.

**EmbeddedChannel không mô phỏng mọi đặc điểm EventLoop, native transport hay race condition của socket thật.** Nó giúp xác minh logic vòng đời và ownership; cần bổ sung integration test với TCP/UDP thật cho các tình huống kết nối đóng đột ngột, TLS handshake thất bại, nhiều thread và shutdown giữa lúc có I/O.

### Test với việc thêm handler động

Một test khác nên làm:

~~~java
// Đoạn minh họa: channel đang active rồi mới thêm handler.
EmbeddedChannel channel = new EmbeddedChannel();
try {
    HandlerLifecycleServer.SessionLifecycleHandler session =
        new HandlerLifecycleServer.SessionLifecycleHandler();

    channel.pipeline().addLast("lateSession", session);
    channel.runPendingTasks();

    // Vì handlerAdded thấy Channel active, startIfNeeded chạy tại đây.
    assertNotNull(session.deadlineForTest());

    ByteBuf greeting = channel.readOutbound();
    assertNotNull(greeting);
    greeting.release();
} finally {
    channel.finishAndReleaseAll();
}
~~~

Nếu code chỉ đặt timer trong **channelActive** mà không kiểm tra **isActive()** ở **handlerAdded**, trường hợp thêm handler động này sẽ không có timer, vì Channel không tự phát lại sự kiện active cho handler mới.

## 8. Vòng đời handler và pipeline thay đổi giữa lúc có dữ liệu

Trong môi trường thực tế, pipeline có thể thay đổi khi một giao thức nâng cấp, khi authentication hoàn tất hoặc khi cần thay decoder. Ví dụ:

~~~text
Ban đầu:
  SslHandler -> FrameDecoder -> AuthHandler -> BusinessHandler

Sau khi xác thực:
  SslHandler -> FrameDecoder -> BusinessHandler
~~~

AuthHandler bị remove trong khi business session vẫn sống. Những resource chỉ dùng cho bước xác thực như timeout đăng nhập, buffer challenge hoặc listener đăng nhập phải kết thúc tại **handlerRemoved**, không chờ Channel đóng.

### Không phát lại sự kiện từ context đã bị gỡ

Một lỗi tinh vi xảy ra khi handler giữ một **ChannelHandlerContext** rồi đăng ký callback ở hệ thống khác. Sau đó handler bị remove, nhưng callback đến muộn và cố gọi:

~~~java
// Minh họa hành vi cần tránh khi handler đã bị remove.
ctx.writeAndFlush("response\n");
~~~

Context cũ không còn là điểm neo hợp lệ mà ứng dụng nên dựa vào để định tuyến thông điệp như trước; thao tác có thể bỏ qua các handler được thay mới hoặc đi sai hợp đồng nghiệp vụ. Thay vào đó, ở **handlerRemoved** cần hủy subscription, đánh dấu session đã đóng và từ chối/hủy kết quả đến muộn. Nếu một kết quả vẫn cần gửi qua Channel sau khi đổi pipeline, **lifecycle manager** phải chọn điểm gửi còn hợp lệ, kiểm tra trạng thái kết nối và giao thức hiện tại.

### Bàn giao state khi replace

Nếu cần chuyển state từ handler cũ sang handler mới:

1. Tạm ngừng nhận thêm công việc liên quan đến state đó.
2. Xác định tài nguyên nào cần **copy**, tài nguyên nào có thể **chuyển quyền sở hữu**, tài nguyên nào phải giữ ở manager chung.
3. Đảm bảo handler mới đã nhận state thành công trước khi handler cũ release nó.
4. Cập nhật đường phát dữ liệu/pending callback sang handler mới.
5. Remove handler cũ và cleanup **chỉ những tài nguyên nó vẫn sở hữu**.

Đặc biệt với ByteBuf, nếu cả handler cũ và mới cần cùng vùng nhớ trong một khoảng bàn giao, phải dùng **retain/release** theo đúng số owner; không chỉ sao chép con trỏ vào field của handler mới rồi để handler cũ release khiến bên mới đọc vùng nhớ đã chết.

## 9. Executor, timer và thao tác chặn trong callback vòng đời

Trong pipeline không gắn executor riêng, **handlerAdded**, **handlerRemoved** và các callback inbound của handler được Netty điều phối theo executor gắn với context, thường là Channel EventLoop. Một EventLoop có thể phục vụ nhiều Channel; dừng luồng này để chờ database/HTTP hoặc future sẽ làm giảm tiến độ của các kết nối khác.

| Việc cần làm | Nơi thực hiện phù hợp |
| --- | --- |
| Tạo một cấu trúc nhỏ, thiết lập field của handler | handlerAdded/context executor |
| Tạo timer nhẹ trên executor của context | ctx.executor().schedule(...) |
| Hủy timer, release ByteBuf đang sở hữu | cleanup trong handlerRemoved/channelInactive |
| Truy vấn DB blocking để nạp phiên | Worker executor có giới hạn; trả kết quả về đúng executor |
| Chờ một Future trong quá trình shutdown | Lifecycle coordinator hoặc main, không nằm trong EventLoop callback |
| Shutdown EventLoopGroup và executor chung | Server/application lifecycle manager, không phải handler đơn lẻ |

### Dùng ctx.executor() hay channel.eventLoop()?

**ctx.executor()** biểu diễn executor của **context hiện tại**. Nếu handler được thêm bằng **pipeline.addLast(DefaultEventExecutorGroup, name, handler)**, nó có thể chạy trên executor riêng, không phải I/O EventLoop của Channel. Nếu resource là state riêng do handler sở hữu, nên đưa mọi thao tác cập nhật/cleanup về **cùng executor của handler**.

~~~java
// Từ một callback ngoài Netty muốn yêu cầu cleanup riêng của handler:
if (ctx.executor().inEventLoop()) {
    cleanup();
} else {
    ctx.executor().execute(this::cleanup);
}
~~~

Đây là đoạn nằm trong method của handler có **cleanup()**. Khi executor đang shutdown, **execute** có thể ném **RejectedExecutionException**; cần thiết kế teardown sao cho không mất tài nguyên vì một task cleanup bị từ chối. Không dùng đoạn ngắn này để cho phép external thread gọi cleanup trực tiếp khi chưa đồng bộ trạng thái.

### Timer là tài nguyên, không chỉ một callback

Khi dùng **schedule** hoặc **scheduleAtFixedRate**, nếu không giữ và hủy ScheduledFuture, task có thể:

- Tiếp tục chạy sau khi handler đã bị remove.
- Giữ tham chiếu tới ctx, handler, request hoặc ByteBuf lâu hơn dự kiến.
- Gửi dữ liệu vào Channel đã đóng, tạo log lỗi liên tục.
- Làm tăng số task trong executor, gây áp lực bộ nhớ và độ trễ.

Vì vậy hãy lưu reference timer trong field thuộc owner, hủy ở **cả** đường đóng phiên và đường remove. Nếu muốn *idle timeout*, dùng **IdleStateHandler** hoặc thay đổi deadline khi nhận dữ liệu theo hợp đồng cụ thể, thay vì gọi **scheduleAtFixedRate** rồi quên hủy.

**Lưu ý về đồng hồ:** Task hẹn giờ được EventLoop thực thi khi đến hạn và tới lượt; EventLoop bị chặn có thể làm timer chạy muộn. Không lấy việc timer chưa chạy làm bằng chứng phiên còn khỏe.

## 10. Liên hệ với TLS, backpressure và các transport

### TLS: tách tài nguyên theo phiên và tài nguyên dùng chung

Với Netty dùng TLS:

~~~text
HEAD -> SslHandler -> FrameDecoder -> Decoder -> BusinessHandler -> TAIL
~~~

**SslHandler** thường có state handshake theo Channel; nó không nên được dùng chung tùy ý giữa các kết nối. **SslContext** có thể dùng chung ở cấp server, tùy provider và cách xây dựng. Nếu một handler phiên bị remove hoặc handshake thất bại, cần dọn **state của phiên đó**, không tự shutdown EventLoopGroup hoặc giải phóng SslContext vẫn được các Channel khác dùng.

Một số SSL provider/native context có vòng đời reference-counted; khi bạn sở hữu loại tài nguyên đó, cần giải phóng theo API của provider ở **lifecycle manager phù hợp**, sau khi các phiên sử dụng đã dừng. Không đặt một lệnh release SslContext chia sẻ vào **handlerRemoved của mỗi Channel**.

**channelActive không chứng minh TLS handshake thành công.** Khi yêu cầu handshake trước khi phục vụ ứng dụng, quan sát **SslHandler.handshakeFuture()**, timeout và lỗi chứng chỉ. Timer/auth handler của giai đoạn handshake cần dọn khi thất bại hoặc handler bị remove.

### Backpressure: timer/buffer có thể phình to nếu không giới hạn

Một handler có thể có reference counting đúng nhưng vẫn gây cạn bộ nhớ nếu mỗi request được lưu trong map pending hoặc có một timer riêng mà không giới hạn số in-flight. Theo dõi **Channel.isWritable()**, **channelWritabilityChanged** và **WriteBufferWaterMark** để giảm tốc độ phát outbound.

Nếu điều chỉnh **AUTO_READ=false**, cần cơ chế bật lại hoặc gọi **read()** phù hợp. Nếu đóng Channel, cancel toàn bộ timer pending và giải phóng các buffer còn do handler sở hữu. **handlerRemoved** cũng phải xử lý trường hợp pipeline thay đổi khi request chưa kết thúc.

### TCP, UDP, epoll/kqueue

Với TCP, mỗi kết nối thường là một Channel riêng và một pipeline riêng; handlerAdded/handlerRemoved vì thế dễ gắn với lifecycle của từng phiên. Với UDP, một **DatagramChannel** có thể nhận nhiều peer trên cùng một Channel. Một handler gắn với UDP Channel **không đồng nghĩa một phiên riêng của mỗi peer**: nếu cần state per-peer, hãy quản lý thêm map theo địa chỉ/ID và quy tắc timeout/dọn từng peer.

Dù Channel chạy trên NIO, epoll hay kqueue, ý nghĩa **handlerAdded/handlerRemoved** và quyền sở hữu tài nguyên của ứng dụng vẫn giữ nguyên. Native transport không giải quyết lỗi double release hoặc handler blocking.

## 11. Ma trận kiểm thử và dấu hiệu lỗi

| Tình huống | Điều cần xác minh |
| --- | --- |
| Handler được thêm trước khi Channel active | handlerAdded tạo state; channelActive bắt đầu logic phiên một lần |
| Handler được thêm sau khi Channel active | handlerAdded phát hiện active và startIfNeeded, không chờ active event được phát lại |
| Gỡ handler khi Channel vẫn active | handlerRemoved dọn timer/ByteBuf; Channel vẫn xử lý được các handler khác |
| Channel đóng bình thường | channelInactive dọn state; handlerRemoved về sau không double release |
| Lỗi trong handlerAdded sau khi allocate | Candidate resource được release ngay trong đường exception |
| Hủy phiên khi có task pending | Timer được cancel; worker còn giữ dữ liệu phải giải phóng đúng owner |
| Write lời chào vẫn đang pending khi handler remove | Template gốc được release; outbound retained duplicate vẫn có reference của nó |
| Handler có executor riêng | Các field nội bộ không bị truy cập đồng thời trái ownership |
| Handler chia sẻ sai state giữa hai Channel | Test phát hiện lẫn dữ liệu hoặc race; sửa bằng per-Channel handler |
| TLS handshake lỗi | Dọn resource phiên mà không phá hủy context/server được chia sẻ |
| UDP nhận nhiều peer | Cleanup per-peer không nhầm với handlerRemoved của một UDP Channel |
| EventLoopGroup đang shutdown | Task mới bị từ chối được xử lý; không để resource chờ cleanup mãi |

### Những lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Timer vẫn chạy sau khi gỡ handler | Chỉ hủy ở channelInactive | Hủy trong handlerRemoved |
| Buffer bị release hai lần | Cả channelInactive và handlerRemoved đều release không có guard | Dùng cleanup idempotent, gán null sau khi nhận quyền sở hữu release |
| ByteBuf leak sau mỗi lần đổi handler | Không release buffer mà handler vẫn giữ | Theo dõi owner, cleanup ở handlerRemoved và lỗi khởi tạo |
| Không thấy lời chào khi thêm handler muộn | Chỉ bắt đầu trong channelActive | Kiểm tra channel.isActive trong handlerAdded và startIfNeeded |
| Server khác bị ngắt khi một Channel đóng | handlerRemoved shutdown group dùng chung | Chuyển shutdown lên server/application manager |
| Cả EventLoop bị chậm khi đóng một phiên | handlerRemoved thực hiện tác vụ blocking | Offload phần chặn, giữ callback cleanup ngắn |
| Callback cũ còn gửi dữ liệu sau replace | Không hủy subscription hoặc task ngoài | Hủy callback, quản lý generation/session token |
| Memory tăng dù mọi ByteBuf đều release | Pending map/timer/task queue tăng không giới hạn | Giới hạn in-flight, timeout, backpressure |
| Lỗi IllegalReferenceCountException | Handler dùng buffer sau auto-release hoặc bỏ retain khi forward | Kiểm tra ownership và reference count |
| Một instance handler có field state được dùng trên nhiều Channel | Chia sẻ handler stateful không đúng | Tạo handler mới theo Channel hoặc thiết kế @Sharable thread-safe |

## 12. Bài tập thực hành và câu hỏi tự đánh giá

1. Phân biệt ý nghĩa của **handlerAdded**, **handlerRemoved**, **channelActive**, **channelInactive** bằng một ví dụ Channel đang active nhưng AuthHandler bị remove.
2. Vì sao **handlerAdded** không phải nơi luôn thích hợp để bắt đầu handshake hoặc gửi message ứng dụng? Có trường hợp nào handlerAdded cần kiểm tra **channel.isActive()** không?
3. Tại sao **channelInactive** có thể không giúp dọn timer của handler đã bị remove? Hãy vẽ timeline.
4. Một handler giữ ByteBuf trong field rồi dùng **retainedDuplicate()** để ghi outbound. Ai sở hữu tham chiếu gốc, ai sở hữu tham chiếu outbound? Khi nào mỗi bên release?
5. Khi handlerAdded đã cấp phát buffer A nhưng bước đăng ký listener B ném exception, bạn sẽ dọn những gì và ở đâu?
6. Trong ví dụ server mục 5, hãy đổi 60 giây thành 5 giây rồi xác minh việc Channel đóng qua timer; sau đó thêm và gỡ handler động trước khi đến hạn.
7. Viết test EmbeddedChannel kiểm tra **handlerRemoved** gọi cleanup khi Channel vẫn active; xác minh refCnt và ScheduledFuture.isCancelled.
8. Hãy thay handler có state per-Channel bằng một instance dùng chung hai Channel; xác định race và giải thích tại sao không nên gắn **@Sharable** một cách tùy tiện.
9. Handler có **DefaultEventExecutorGroup** riêng: việc gọi cleanup từ thread ngoài phải về executor nào? Khi executor đã shutdown cần chiến lược gì?
10. Nếu một handler giữ một subscription đến message bus, listener callback đến sau khi remove có thể gây lỗi gì? Hãy đề xuất cách unsubscribe và vô hiệu hóa kết quả cũ.
11. Với server UDP xử lý nhiều địa chỉ peer trên một DatagramChannel, vì sao **handlerRemoved** không phù hợp để kết thúc từng phiên peer?
12. Lập ma trận tài nguyên cho một Channel có **SslHandler**, FrameDecoder, AuthHandler và BusinessHandler: cái gì thuộc phiên, cái gì thuộc handler, cái gì được chia sẻ ở cấp server?

**Ghi nhớ:** **handlerAdded** và **handlerRemoved** mô tả vòng đời của **handler/context**, còn **channelActive** và **channelInactive** mô tả trạng thái **Channel**. Một handler có thể rời pipeline trước khi Channel đóng; một Channel có thể inactive trước khi mọi cleanup hoàn tất. Vì vậy phải gắn tài nguyên với đúng owner, giữ cleanup **idempotent**, bảo toàn ownership của ByteBuf, hủy timer/task ở mọi đường kết thúc, không chặn EventLoop và kiểm thử cả **dynamic removal** lẫn **connection close**.
