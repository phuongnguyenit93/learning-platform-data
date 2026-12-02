# Phân biệt luồng EventLoop với luồng gọi API từ bên ngoài

> **Chương:** EventLoop  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY

Trong Netty, mã ứng dụng có thể gọi **Channel.writeAndFlush(...)** từ một luồng bên ngoài, trong khi callback của Channel thường chạy trên **EventLoop** được gắn với Channel đó. Cần phân biệt **luồng gọi API** (caller thread) và **luồng thực thi sự kiện** (execution thread). Hai luồng này có thể là một hoặc khác nhau, tùy ngữ cảnh.

Bài thuộc module **RUNTIME_NETWORK_ENGINE_NETTY**, hướng tới xây dựng client/server bất đồng bộ, sử dụng Channel, pipeline, codec, TCP/UDP, ByteBuf, reference counting, backpressure, TLS và EmbeddedChannel. Trọng tâm của bài là quy tắc sở hữu trạng thái và điều phối công việc qua EventLoop.

**Mục tiêu học tập:** phân biệt caller thread, Channel EventLoop và handler executor; sử dụng đúng **inEventLoop/execute/schedule**; giải thích tương tác giữa ChannelFuture và thread; offload việc blocking; giữ an toàn ByteBuf và thứ tự phản hồi.

## 1. Ba loại luồng trong một ứng dụng Netty

| Vai trò | Nguồn gốc | Công việc |
| --- | --- | --- |
| **Caller thread bên ngoài** | main, scheduler, worker nghiệp vụ, callback bên ngoài Netty | Gọi Bootstrap hoặc Channel API, gửi công việc vào EventLoop |
| **Channel EventLoop thread** | NioEventLoopGroup, EpollEventLoopGroup, KQueueEventLoopGroup | Theo dõi socket, dispatch I/O, chạy task và timer đã đăng ký |
| **Handler executor thread** | Executor riêng gắn vào một ChannelHandlerContext | Chạy callback của handler khi được offload, có thể khác I/O EventLoop |

~~~mermaid
flowchart LR
    A["Luồng caller bên ngoài"] -->|"writeAndFlush"| E["Channel EventLoop"]
    E --> P["ChannelPipeline"]
    P --> S["Socket TCP/UDP"]
    P --> W["Executor nghiệp vụ"]
    W -->|"execute(task)"| E
~~~

**Luồng gọi API không mặc nhiên là luồng xử lý callback.** Khi muốn biết mình đang ở đúng executor hay chưa, kiểm tra **channel.eventLoop().inEventLoop()** hoặc **ctx.executor().inEventLoop()** tùy quy tắc sở hữu trạng thái.

## 2. Một EventLoop phục vụ nhiều Channel

**EventLoopGroup** chứa nhiều EventLoop. Mỗi Channel khi đăng ký thường được gắn với một EventLoop ổn định trong suốt vòng đời; một EventLoop có thể phục vụ nhiều Channel.

~~~text
EventLoopGroup
  |-- EventLoop A (I/O thread 1)
  |     |-- Channel 1 -> Pipeline 1
  |     |-- Channel 2 -> Pipeline 2
  |     +-- Channel 3 -> Pipeline 3
  +-- EventLoop B (I/O thread 2)
        |-- Channel 4 -> Pipeline 4
        +-- Channel 5 -> Pipeline 5
~~~

Với pipeline mặc định, các callback của Channel thường được thực hiện tuần tự trên EventLoop của Channel. Điều này giúp thiết kế **thread confinement**: những biến trạng thái chỉ được handler truy cập trên EventLoop không cần chịu truy cập đồng thời của nhiều luồng. Tuy nhiên, điều kiện quan trọng là **không có thread ngoài tự ý đọc/ghi cùng trạng thái**, và handler không được gắn một executor khác mà người viết quên xét đến.

Một handler của Channel 1 dùng **Thread.sleep(2000)**, gọi JDBC đồng bộ hoặc chờ Future có thể làm chậm Channel 2 và 3 cùng EventLoop. Không nên dùng EventLoop như pool chạy nghiệp vụ blocking.

## 3. Gọi Channel API từ thread bên ngoài

Netty hỗ trợ gọi các phương thức công khai của Channel như **writeAndFlush**, **close**, **connect** theo mô hình bất đồng bộ. Lời gọi từ thread ngoài có thể được Netty điều phối qua executor của Channel hoặc context để thực hiện khi tới lượt.

~~~java
// channel đã kết nối, outbound pipeline có StringEncoder.
ChannelFuture future = channel.writeAndFlush("PING\n");
future.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        System.err.println("Write failed: " + f.cause());
    }
});
~~~

**ChannelFuture** biểu diễn kết quả thao tác outbound của Netty; nó **không chứng minh peer đã đọc hoặc commit dữ liệu**. Caller nhận future trước khi nhất thiết có kết quả. Listener thường được xử lý theo executor tương ứng của future/channel; không được giả định listener luôn chạy ở luồng caller.

Nếu nhiều caller cùng ghi, thứ tự thao tác được dispatch tùy thời điểm cạnh tranh giữa các caller. Muốn đảm bảo nghiệp vụ phát A trước B, hãy điều phối lệnh ghi từ cùng một executor hoặc gắn sequence ID.

~~~java
ExecutorService appExecutor = Executors.newSingleThreadExecutor();
appExecutor.execute(() -> {
    System.out.println("Caller: " + Thread.currentThread().getName());
    channel.writeAndFlush("HELLO\n").addListener(
        (ChannelFutureListener) f -> {
            System.out.println(
                "Future listener: " + Thread.currentThread().getName());
            if (!f.isSuccess()) f.cause().printStackTrace();
        });
});
// Đóng appExecutor theo vòng đời ứng dụng, không ngay sau enqueue.
~~~

Ví dụ này giả định biến **channel** trỏ đến Channel đã kết nối. Có thể dùng để quan sát thread name trong quá trình chạy, nhưng ứng dụng không nên phụ thuộc vào một tên luồng cố định.

## 4. Thay đổi trạng thái trên đúng executor

Giả sử một handler có đối tượng **SessionState** chứa bộ đếm request và map các phản hồi đang chờ. Nếu state được thiết kế **chỉ do Channel EventLoop truy cập**, callback từ worker nghiệp vụ phải chuyển thao tác cập nhật về EventLoop thay vì sửa trực tiếp.

~~~java
// state là object riêng của Channel, do EventLoop sở hữu.
EventLoop loop = channel.eventLoop();
Runnable updateState = () -> state.incrementRequestCount();

if (loop.inEventLoop()) {
    updateState.run();
} else {
    loop.execute(updateState);
}
~~~

Đoạn này minh họa quy tắc, **state** là đối tượng do ứng dụng định nghĩa. **inEventLoop()** chỉ kiểm tra thread hiện tại có thuộc EventLoop này hay không, không tự chuyển thread hay giữ Channel ở trạng thái active.

### channel.eventLoop() và ctx.executor() khác nhau thế nào?

| API | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| **channel.eventLoop()** | EventLoop I/O đã đăng ký Channel | Điều phối state được sở hữu bởi I/O EventLoop |
| **ctx.executor()** | Executor gắn với context của handler hiện tại | Điều phối state của handler, kể cả khi handler đã offload |
| **loop.inEventLoop()** | Kiểm tra thread hiện tại của executor | Tránh enqueue không cần thiết khi đã ở đúng thread |
| **loop.execute(task)** | Enqueue task để chạy trên EventLoop | Trả kết quả từ thread ngoài về EventLoop |
| **loop.schedule(task, delay, unit)** | Lên lịch một task sau một khoảng chờ | Deadline, heartbeat, timeout nghiệp vụ |

Mặc định **ctx.executor()** thường trùng **channel.eventLoop()**. Nhưng khi thêm handler qua **pipeline.addLast(offloadGroup, "business", handler)**, executor của handler đó có thể là một executor thuộc **DefaultEventExecutorGroup**, khác I/O EventLoop. Nếu state thuộc handler đó, cần điều phối về **ctx.executor()**, trừ khi chủ động chọn mô hình state chỉ do EventLoop sở hữu.

### Task và timer cũng có thể bị chậm

~~~java
EventLoop loop = channel.eventLoop();

loop.execute(() -> {
    // Xử lý trạng thái phiên trên EventLoop.
});

ScheduledFuture<?> timeout = loop.schedule(() -> {
    // Đánh dấu một request đã quá hạn nếu vẫn chưa nhận phản hồi.
}, 2, TimeUnit.SECONDS);

// Hủy timer nếu request hoàn tất trước thời hạn:
timeout.cancel(false);
~~~

**schedule** không bảo đảm task chạy đúng từng mili giây. Nếu EventLoop bị một handler khóa 5 giây, một timeout dự kiến sau 2 giây có thể chạy muộn. Nếu executor đang shutdown hoặc không nhận thêm công việc, **execute/schedule** có thể ném **RejectedExecutionException**; ứng dụng phải xử lý giai đoạn đóng và dọn trạng thái pending.

### Khi nào cần đồng bộ dữ liệu?

Nếu thread ngoài chỉ đưa **Runnable** tới đúng executor, các thay đổi state trong Runnable được thực hiện theo quy tắc ownership đã chọn. Nếu chủ động chia sẻ dữ liệu giữa nhiều thread, có thể cần **AtomicInteger**, **ConcurrentHashMap**, khóa hoặc cấu trúc immutable; nhưng một collection concurrent không thay thế giao thức thứ tự và tính nguyên tử của toàn bộ nghiệp vụ.

## 5. Ví dụ hoàn chỉnh: offload công việc blocking rồi quay về EventLoop

Server TCP dưới đây nhận một dòng UTF-8 và trả kết quả viết hoa. Tác vụ chậm được mô phỏng bằng **Thread.sleep(200)**, nhưng chỉ chạy trong **ThreadPoolExecutor** bên ngoài EventLoop. Executor này có **4 thread** và queue tối đa **64** công việc; khi đầy sẽ từ chối thêm thay vì tích lũy vô hạn.

Sau khi xử lý, worker dùng **ctx.executor().execute** để đưa việc gửi phản hồi về executor của handler. Trong ví dụ này handler không được gắn executor riêng, nên **ctx.executor() chính là Channel EventLoop**.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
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
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class EventLoopVsCallerServer {
    private static final ThreadPoolExecutor BLOCKING_WORKERS =
        new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(64),
            new ThreadPoolExecutor.AbortPolicy());

    static final class LineRequestHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            System.out.println("I/O thread = "
                + Thread.currentThread().getName());

            try {
                // Việc blocking phải chuyển sang pool riêng.
                BLOCKING_WORKERS.execute(() -> {
                    System.out.println("Worker thread = "
                        + Thread.currentThread().getName());

                    final String response;
                    try {
                        // Chỉ mô phỏng API blocking trong worker.
                        Thread.sleep(200);
                        response = "OK: "
                            + line.toUpperCase(Locale.ROOT) + "\n";
                    } catch (InterruptedException stop) {
                        Thread.currentThread().interrupt();
                        return;
                    }

                    try {
                        // Handler mặc định => ctx.executor là Channel EventLoop.
                        ctx.executor().execute(() -> {
                            System.out.println("Back on EventLoop = "
                                + ctx.executor().inEventLoop());

                            if (ctx.channel().isActive()) {
                                ctx.writeAndFlush(response)
                                   .addListener((ChannelFutureListener) f -> {
                                       if (!f.isSuccess()) {
                                           f.cause().printStackTrace();
                                           f.channel().close();
                                       }
                                   });
                            }
                        });
                    } catch (RejectedExecutionException shuttingDown) {
                        // EventLoop đang ngừng nhận công việc.
                        // response là String, không giữ ByteBuf cần release.
                    }
                });
            } catch (RejectedExecutionException queueFull) {
                ctx.writeAndFlush("BUSY\n");
            }
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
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
                            .addLast(new LineBasedFrameDecoder(4096))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new LineRequestHandler());
                    }
                });

            // Main có thể đợi kết quả bind; không làm vậy trong I/O callback.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync().channel();
            System.out.println("Listening at 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            // Chỉ main quản lý shutdown; không block EventLoop.
            BLOCKING_WORKERS.shutdown();
            if (!BLOCKING_WORKERS.awaitTermination(3, TimeUnit.SECONDS)) {
                BLOCKING_WORKERS.shutdownNow();
            }
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Ví dụ dùng API Netty nhánh **4.1.x**; với bài thực hành, có thể thêm dependency **io.netty:netty-all** cùng phiên bản 4.1.x được bảo trì. Chạy server, sau đó từ một terminal khác thử **nc 127.0.0.1 8080** (nếu có netcat), gõ **xin chao** rồi Enter. Phản hồi dự kiến: **OK: XIN CHAO**.

Log giúp kiểm chứng ba mốc:

1. **I/O thread:** handler được Netty gọi khi có dòng dữ liệu inbound.
2. **Worker thread:** công việc chặn đang nằm trong pool bên ngoài.
3. **Back on EventLoop = true:** worker đã trả kết quả về đúng executor trước khi gửi phản hồi.

Lời gọi **ctx.writeAndFlush** vẫn là bất đồng bộ và có **ChannelFutureListener** để phát hiện lỗi. Các lời gọi **sync()** khi bind và chờ đóng server được gọi trong **main**; không có **sync/await/get** trong callback của Channel.

**Giới hạn ví dụ:** Queue worker được giới hạn trên toàn server nhưng chưa có giới hạn *in-flight* theo Channel; worker có thể hoàn tất khác thứ tự, chưa có hủy tác vụ khi client đóng, và log đồng bộ có thể làm chậm ứng dụng dưới tải lớn. Hệ thống sản xuất cần bổ sung timeout, quota, chính sách overload và đảm bảo thứ tự theo giao thức.

## 6. EventLoop tuần tự, nhưng response từ worker có thể đảo thứ tự

Giả sử server nhận request A rồi B qua cùng Channel và đưa chúng sang hai worker. A mất 200 ms, B mất 10 ms. Dù **channelRead** nhận A trước B, worker B có thể báo hoàn tất trước và **Response B** được ghi trước A.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant E as EventLoop
    participant A as Worker A
    participant B as Worker B
    C->>E: Request A
    E->>A: Xử lý A, chậm
    C->>E: Request B
    E->>B: Xử lý B, nhanh
    B-->>E: Result B
    E-->>C: Response B
    A-->>E: Result A
    E-->>C: Response A
~~~

EventLoop tuần tự hóa các task **được thực thi trên EventLoop đó**; nó không thể buộc những tác vụ độc lập trong pool khác hoàn tất theo thứ tự nhận.

Tùy giao thức, chọn một chính sách:

- **Chỉ một request đồng thời trên mỗi Channel**, nhận request tiếp sau khi hoàn thành request trước.
- **Correlation ID** để client ghép response với request tương ứng dù đến không theo thứ tự.
- **Reorder buffer có giới hạn** giữ response hoàn tất sớm, chỉ phát khi các response trước cũng đã hoàn tất.

Không khắc phục vấn đề bằng **Future.get()** hoặc **Thread.sleep** trong EventLoop: việc chờ có thể khóa mọi Channel dùng chung EventLoop. Tương tự, nhiều external thread cùng gọi **writeAndFlush** cần điều phối thứ tự phát lệnh nếu giao thức yêu cầu.

## 7. Các API có thể gọi từ ngoài và trạng thái cần bảo vệ

| Tác vụ | Có thể gọi từ external thread? | Điều kiện quan trọng |
| --- | --- | --- |
| **Channel.writeAndFlush**, **Channel.close** | Có, API Netty hỗ trợ mô hình bất đồng bộ | Theo dõi Future, quản lý message ownership và lỗi |
| **Channel.isActive**, **Channel.isWritable** | Có thể quan sát | Giá trị chỉ phản ánh trạng thái thời điểm đọc |
| **channel.eventLoop().execute(task)** | Có | Chuyển thay đổi state về I/O EventLoop |
| **ctx.executor().execute(task)** | Có | Đưa task về executor đúng của handler context |
| **channel.pipeline().addLast/remove/replace** | Netty hỗ trợ thay đổi pipeline và điều phối callback theo executor liên quan | Phải hiểu vòng đời handler, thứ tự pending event và ownership |
| **Sửa HashMap/int/ArrayList thuộc handler** | Không an toàn khi các thread khác cũng truy cập | Dùng thread confinement, immutable message hoặc đồng bộ có chủ đích |
| **ByteBuf.retain/release/read/write** | Cần quản lý quyền sở hữu và an toàn khi chia sẻ | Reference counting không bảo đảm thao tác đồng thời an toàn |
| **Future.sync()/await()** | Dùng ở main/test khi có lý do chờ | Tránh chờ trong callback EventLoop, đặc biệt khi Future phụ thuộc cùng EventLoop |

**Không đồng nhất “API thread-safe” với “tất cả trạng thái ứng dụng thread-safe”.** Netty có cơ chế đưa nhiều thao tác public vào đúng executor, nhưng một trường như **HashMap** trong handler vẫn là cấu trúc của ứng dụng. Nếu luồng ngoài sửa trực tiếp, race condition vẫn có thể xảy ra.

### Context là điểm điều phối, không phải thread cố định

Một **ChannelHandlerContext** gắn với một handler trong pipeline. Lệnh **ctx.writeAndFlush(msg)** bắt đầu duyệt outbound từ vị trí của context về phía Head, còn **channel.writeAndFlush(msg)** bắt đầu từ Tail của pipeline. Dù lệnh được gọi trên thread nào, thứ tự **handler inbound/outbound** vẫn phụ thuộc vị trí và loại handler.

Đừng gọi **ctx.fireChannelRead(msg)** rồi tiếp tục sử dụng và release cùng một ByteBuf nếu đã bàn giao quyền sở hữu cho downstream. Cũng đừng gọi **ctx.writeAndFlush(msg)** rồi tự release cùng tham chiếu đã giao cho đường outbound.

### ByteBuf đi qua ranh giới thread

**SimpleChannelInboundHandler<ByteBuf>** mặc định tự release thông điệp sau khi **channelRead0** hoàn tất. Ví dụ **sai**:

~~~java
// SAI: worker có thể đọc ByteBuf đã được auto-release.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    blockingExecutor.execute(() -> consume(msg));
}
~~~

Các cách xử lý phù hợp:

1. **Sao chép sang byte[] hoặc immutable DTO** trong callback rồi đưa bản sao cho worker. Dữ liệu không còn phụ thuộc vòng đời của ByteBuf gốc.
2. **Gọi retain() hoặc retainedDuplicate()** trước khi bàn giao; worker phải **release()** đúng tham chiếu được giữ khi hoàn tất. Không dùng đồng thời cùng vùng dữ liệu đang thay đổi từ nhiều thread.
3. Nếu chỉ muốn chuyển ByteBuf vào đường ghi Netty, xác định rõ khi nào đã bàn giao quyền sở hữu outbound. Với handler có auto-release, một đường echo điển hình có thể sử dụng **msg.retainedDuplicate()**.

Ví dụ sao chép trước khi offload:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        blockingExecutor.execute(() -> processBytes(snapshot));
    } catch (RejectedExecutionException overload) {
        // Chính sách overload: metric, trả lỗi hoặc đóng kết nối.
    }
}
~~~

Đoạn minh họa giả định **blockingExecutor** và **processBytes** do ứng dụng định nghĩa; ví dụ server đầy đủ ở mục 5 có ThreadPoolExecutor cụ thể. Sao chép giúp rõ quyền sở hữu nhưng làm tăng chi phí cấp phát khi message lớn. Hãy luôn giới hạn kích thước frame, số request và queue.

### Offload handler bằng DefaultEventExecutorGroup

~~~java
// Tạo group ở cấp server và shutdown theo vòng đời server.
// DefaultEventExecutorGroup offload = new DefaultEventExecutorGroup(8);
// pipeline.addLast(offload, "business", new BusinessHandler());
~~~

Handler **BusinessHandler** có thể chạy trên executor từ group này; **ctx.executor()** xác định executor gắn với context, còn **channel.eventLoop()** xác định EventLoop I/O của Channel. Nếu handler có state riêng, đừng tự ý chuyển một phần update sang Channel EventLoop và phần khác sang handler executor mà thiếu cơ chế nhất quán.

**Offload không xóa bài toán quá tải:** Dù đã chuyển việc blocking sang pool, vẫn cần giới hạn queue, số yêu cầu đang xử lý, timeout và khả năng phục hồi khi worker bị dừng.

## 8. Future, lỗi, timeout và shutdown

**ChannelFuture** cho biết kết quả của thao tác như connect/write/close. Thực hành thông thường là đăng ký listener:

~~~java
channel.writeAndFlush("data\n").addListener(
    (ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            // Hoàn tất theo hợp đồng outbound của Netty.
        } else {
            System.err.println("Write error: " + future.cause());
        }
    });
~~~

**Không thay Future listener bằng lời gọi Future.get/sync chặn trong EventLoop.** Nếu Future phụ thuộc EventLoop đang bị chặn để hoàn thành, ứng dụng có thể deadlock. Các phép chờ có thể phù hợp ở main của một chương trình ví dụ hoặc trong test, miễn không khóa I/O EventLoop.

| Tình huống | Nơi quan sát | Cách xử lý |
| --- | --- | --- |
| Connect thất bại | Listener của connect future | Phân loại lỗi, retry kết nối có giới hạn |
| Write thất bại | Listener của write future | Ghi nguyên nhân, dọn pending và đánh giá trạng thái nghiệp vụ |
| Decoder hoặc handler gặp lỗi | exceptionCaught nếu lỗi được chuyển qua pipeline | Xử lý giao thức, log, quyết định close |
| Channel đóng | channelInactive và closeFuture | Hủy/dọn request đang chờ, buffer và timer |
| Task bị từ chối | RejectedExecutionException ở nơi submit | Ngừng nhận việc mới, xử lý overload/shutdown |
| Request hết deadline | Timer theo requestId | Timeout không chứng minh request chưa được server xử lý |

### Timeout không quyết định kết quả nghiệp vụ

Ví dụ client gửi yêu cầu tạo đơn hàng rồi bị mất kết nối trước khi nhận response. Dù **ChannelFuture** của lệnh ghi thành công hay timeout đọc xảy ra, client chưa chắc biết server đã commit hay chưa. Cần correlation ID, idempotency key và API tra cứu trạng thái. Đừng retry thao tác có tác dụng phụ vô điều kiện.

### Trình tự shutdown có chủ đích

Một chương trình Netty điển hình cần:

1. Ngừng nhận kết nối và request mới.
2. Dừng/từ chối tác vụ mới cho executor ngoài.
3. Hoàn tất có giới hạn hoặc hủy tác vụ đang chạy, kết thúc future/pending request.
4. Đóng Channel, giải phóng tài nguyên handler/ByteBuf và shutdown EventLoopGroup.
5. Quan sát lỗi khi worker hoàn tất sau thời điểm Channel đã đóng hoặc EventLoop từ chối task.

Nếu callback CompletableFuture hoặc worker ngoài hoàn tất sau khi EventLoop đã shutdown, một lệnh **eventLoop.execute** có thể bị từ chối. Cần xử lý ngoại lệ ở chính luồng submit và giải phóng tài nguyên mà task chưa bàn giao.

## 9. TCP, UDP, TLS và backpressure dưới góc độ EventLoop

**TCP:** Một TCP Channel có pipeline và EventLoop. TCP truyền **dòng byte**, nên phải có frame decoder trước khi coi dữ liệu là thông điệp ứng dụng. Việc offload business sang pool không thay thế framing; nhiều request có thể đến trong một lần đọc hoặc một request bị chia thành nhiều lần đọc.

**UDP:** Một DatagramChannel được đăng ký vào EventLoop và nhận các **DatagramPacket**. UDP bảo toàn ranh giới datagram nhưng không bảo đảm gói đến, thứ tự hoặc không trùng lặp. Worker ngoài có thể làm kết quả xử lý đảo thứ tự hơn nữa; ứng dụng phải định nghĩa sequencing khi cần.

**TLS:** **SslHandler** thường đứng gần đầu pipeline. Sự kiện socket **channelActive** không có nghĩa handshake TLS đã hoàn tất. Dùng **handshakeFuture** và timeout phù hợp; không gọi API blocking trong callback handshake, decoder hay handler nghiệp vụ.

**Backpressure:** **writeAndFlush** không chặn caller nhưng outbound buffer vẫn có thể tăng khi client đọc chậm. Theo dõi **Channel.isWritable()**, **channelWritabilityChanged** và **WriteBufferWaterMark**, đồng thời hạn chế số request đang xử lý và queue trong pool ngoài. Nếu dùng **AUTO_READ=false** để giảm tải inbound, phải có đường bật lại hoặc gọi read phù hợp.

**Native transport:** NIO, epoll và kqueue khác nhau về cách theo dõi readiness của socket, nhưng đều dùng mô hình EventLoop/Channel. Chuyển sang epoll/kqueue không làm truy vấn SQL blocking trong handler trở thành bất đồng bộ.

## 10. Kiểm thử task được lên lịch bằng EmbeddedChannel

**EmbeddedChannel** kiểm tra pipeline trong bộ nhớ mà không cần socket. Ví dụ JUnit 5 sau gửi một String inbound cho handler; handler đưa lệnh tạo phản hồi vào **ctx.executor().execute**, rồi **StringEncoder** chuyển response outbound thành ByteBuf:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class EventLoopTaskTest {
    @Test
    void queuedTaskWritesResponseThroughEncoder() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String msg) {
                    ctx.executor().execute(
                        () -> ctx.writeAndFlush("ACK:" + msg + "\n"));
                }
            });

        try {
            // Handler tiêu thụ String; không còn message trong inbound queue.
            assertFalse(channel.writeInbound("hello"));
            channel.runPendingTasks();

            ByteBuf output = channel.readOutbound();
            assertNotNull(output);
            try {
                assertEquals("ACK:hello\n",
                    output.toString(StandardCharsets.UTF_8));
            } finally {
                output.release();
            }
            assertNull((Object) channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**EmbeddedEventLoop không mô phỏng đầy đủ I/O thread hoặc race condition trên socket thật.** Test trên kiểm tra logic dispatch và đường outbound, còn kiểm thử thread bên ngoài, contention, timeout, shutdown và TLS cần bổ sung integration test trên server Netty thật.

| Tình huống kiểm thử tích hợp | Kỳ vọng |
| --- | --- |
| Nhiều Channel dùng chung EventLoop, handler blocking 2 giây | Độ trễ các Channel cùng EventLoop tăng |
| Cùng công việc được offload sang pool giới hạn | EventLoop tiếp tục xử lý I/O, quá tải có chính sách phản hồi |
| Request A chậm, B nhanh | Response bảo toàn thứ tự hoặc có correlation ID đúng |
| Worker hoàn tất sau khi Channel đóng | Không truy cập state sai quyền sở hữu, không rò rỉ buffer |
| EventLoop từ chối task trong lúc shutdown | RejectedExecutionException được xử lý |
| ByteBuf chuyển sang worker | Không use-after-release hoặc double-release |
| Hai external thread ghi đồng thời | Không giả định thứ tự nghiệp vụ; theo dõi future từng lần ghi |

## 11. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Gọi writeAndFlush ở main nghĩa là ghi socket trên main.” | Netty có cơ chế điều phối I/O bằng executor của Channel/context. |
| “Mỗi Channel sở hữu một OS thread riêng.” | Một EventLoop có thể phục vụ nhiều Channel. |
| “Mọi handler của cùng Channel đều chạy trên I/O EventLoop.” | Handler có thể được gắn EventExecutorGroup riêng. |
| “execute() chạy Runnable ngay lập tức.” | Runnable được enqueue hoặc dispatch theo executor khi đến lượt. |
| “Mọi field của handler đều thread-safe vì dùng Netty.” | Thread confinement chỉ đúng khi các luồng khác tuân thủ ownership. |
| “Offload tự bảo đảm thứ tự phản hồi.” | Các worker có thể hoàn tất khác thứ tự, cần giao thức/điều phối. |
| “ChannelFuture write thành công là peer đã xử lý.” | Future chỉ phản ánh trạng thái thao tác Netty. |
| “retain() làm mọi truy cập ByteBuf đồng thời an toàn.” | Reference counting chỉ quản lý vòng đời, không tự đồng bộ dữ liệu. |
| “Native epoll/kqueue loại bỏ vấn đề handler blocking.” | EventLoop vẫn có thể bị chặn bởi callback. |
| “schedule(2s) luôn chạy chính xác sau 2s.” | Timer có thể chạy muộn khi EventLoop bận hoặc bị chặn. |

## 12. Câu hỏi tự đánh giá và thực hành

1. **server.closeFuture().sync()** ở main khác gì với **Future.sync()** trong **channelRead0**? Trường hợp nào có thể gây deadlock?
2. Một callback **CompletableFuture.whenComplete** trên worker ngoài muốn sửa **HashMap** của handler. Cần dùng API nào để đưa việc sửa về đúng executor?
3. Vì sao **ctx.executor()** không nhất thiết giống **channel.eventLoop()** khi handler có **DefaultEventExecutorGroup**?
4. Ba external thread cùng gọi **writeAndFlush** cho A, B và C. Nếu cần thứ tự A-B-C, thiết kế cơ chế phát lệnh nào?
5. Khi EventLoop bị chặn 5 giây, timer **schedule(..., 2, SECONDS)** có thể bị trễ ra sao? Cần theo dõi metric gì?
6. Vì sao không được đưa **ByteBuf** vào worker sau callback **SimpleChannelInboundHandler<ByteBuf>** mà chưa retain/copy?
7. Chạy server mục 5 với nhiều client. Quan sát thread name, thời gian phản hồi và các kết quả **BUSY** khi queue worker đầy.
8. Thêm correlation ID vào ví dụ để client ghép đúng kết quả nếu worker xử lý B xong trước A.
9. Với TLS, vì sao **channelActive** không có nghĩa **SslHandler.handshakeFuture()** đã hoàn tất?
10. Nêu trình tự shutdown an toàn để worker không gửi task vào EventLoop đã đóng và không làm rò rỉ ByteBuf.

**Ghi nhớ:** **Caller thread** là nơi gọi API; **Channel EventLoop** là nơi xử lý I/O và task của Channel; **executor của handler** có thể riêng biệt. API bất đồng bộ hỗ trợ gọi từ ngoài nhưng không biến state của handler thành thread-safe. Hãy gửi việc về đúng executor, theo dõi kết quả bằng Future/listener, offload thao tác blocking bằng pool có giới hạn và quản lý ownership của ByteBuf khi qua ranh giới thread.
