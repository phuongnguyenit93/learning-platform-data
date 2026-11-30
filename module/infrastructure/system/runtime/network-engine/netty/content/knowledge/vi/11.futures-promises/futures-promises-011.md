# Thích nghi với CompletableFuture mà vẫn giữ mô hình luồng rõ ràng

Netty có hệ thống bất đồng bộ riêng gồm `io.netty.util.concurrent.Future`, `Promise`, `ChannelFuture` và `ChannelPromise`. Trong khi đó, nhiều thư viện Java và mã nghiệp vụ lại trả về `CompletableFuture<T>` hoặc `CompletionStage<T>`. Hai mô hình có thể phối hợp tốt, nhưng **chuyển từ kiểu future này sang kiểu future kia không tự động chuyển luồng thực thi, bảo đảm thread-safety hay hủy tác vụ phía sau**.

Sai lầm phổ biến là hoàn tất một `CompletableFuture` trong callback Netty rồi gắn một chuỗi `thenApply(...)` làm việc nặng; các callback ấy có thể chạy ngay trên `EventLoop`. Sai lầm ngược lại là xử lý kết quả `CompletableFuture` trên một worker thread rồi sửa trạng thái session của `Channel` như thể đang ở EventLoop.

Bài thuộc chương **Future và Promise** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu là kết nối Netty với Java `CompletableFuture` mà vẫn xác định rõ **ai sở hữu kết quả, callback chạy ở thread nào, tác vụ nào được phép chặn, lỗi đi qua đâu và dữ liệu `ByteBuf` sống đến khi nào**.

## 1. Mô hình tư duy: Future là kết quả, Executor quyết định luồng

Có ba câu hỏi khác nhau thường bị trộn lẫn:

1. **Kết quả nào sẽ có?** Một future biểu diễn thao tác chưa hoàn thành hoặc đã hoàn thành: thành công, thất bại, bị hủy.
2. **Ai có quyền hoàn tất kết quả?** Một promise hoặc đối tượng `CompletableFuture` có phương thức hoàn tất.
3. **Code tiếp theo chạy ở đâu?** EventLoop, business executor, thread đang hoàn tất future hoặc executor khác; điều này **không thể suy ra chỉ từ kiểu dữ liệu của future**.

~~~text
                  THREAD & OWNERSHIP RÕ RÀNG

TCP Channel A / worker EventLoop
           |
       channelRead0()
           |
     validate request nhẹ
           |
           +--- submit ---> bounded business executor
           |                        |
           |                 blocking I/O / CPU work
           |                        |
           |               CompletableFuture<T>
           |                        |
           +<---- completion ------+
                    |
                    | callback có thể chạy trên worker
                    v
             EventLoop.execute(...)
                    |
             kiểm tra Channel active
                    |
              writeAndFlush(...)
                    |
               ChannelFuture
                    |
          listener xử lý write result
~~~

**Điều cần nhớ:** EventLoop có thể quản lý nhiều `Channel`. Một callback blocking trên EventLoop của Channel A sẽ làm chậm cả các Channel khác được đăng ký cùng EventLoop. `CompletableFuture` giúp biểu diễn kết quả bất đồng bộ, nhưng **không tự làm một lời gọi JDBC đồng bộ trở thành non-blocking**.

## 2. Phân biệt các API cùng tên Future/Promise

| API | Nằm trong | Mục đích | Ai hoàn tất? |
| --- | --- | --- | --- |
| `java.util.concurrent.Future<T>` | JDK | Kiểm tra/hủy/chờ kết quả, API cổ điển | Tác vụ/executor sở hữu future |
| `CompletableFuture<T>` | JDK | Kết quả bất đồng bộ, chuỗi completion stages, có `complete`/`completeExceptionally` | Producer có reference đến `CompletableFuture` |
| `CompletionStage<T>` | JDK | Interface cho các phép biến đổi/composition bất đồng bộ | Không bắt buộc cung cấp phương thức complete |
| `io.netty.util.concurrent.Future<T>` | Netty | Future có `addListener`, `cause` và quan hệ với `EventExecutor` | Tác vụ hoặc Netty promise tương ứng |
| `io.netty.util.concurrent.Promise<T>` | Netty | Future **có thể hoàn tất** qua `setSuccess`/`trySuccess`, `setFailure`/`tryFailure` | Mã giữ promise |
| `ChannelFuture` | Netty | Future của một thao tác liên quan đến Channel: bind, connect, write, close | Netty/transport |
| `ChannelPromise` | Netty | Promise của một thao tác Channel, thường dùng trong outbound handler | Pipeline/Netty, theo hợp đồng write |

**Cẩn thận tên import:** `java.util.concurrent.Future` và `io.netty.util.concurrent.Future` không phải cùng một interface. Với đoạn mã chuyển đổi, hãy viết rõ `ChannelFuture` hoặc sử dụng tên gói đầy đủ để tránh import sai.

Netty `Promise<T>` thường được tạo từ `EventExecutor.newPromise()`, ví dụ `ctx.executor().newPromise()`. `ChannelPromise` gắn với một `Channel` và nhiều thao tác outbound nội bộ; nó **không** phải nơi nên ghi kết quả nghiệp vụ tùy tiện chỉ để truyền từ business service sang Netty.

### Vòng đời kết quả

~~~text
                    PENDING
                   /   |    \
                  /    |     \
             SUCCESS FAILURE CANCELLED
                 \      |       /
                 callback/listener được thông báo

Promise.trySuccess/tryFailure trả boolean:
  true  = lời gọi đã chuyển trạng thái thành công
  false = future đã được hoàn tất/hủy trước đó

setSuccess/setFailure:
  ném lỗi nếu future đã hoàn tất theo trạng thái không hợp lệ
~~~

Khi nhiều nguồn cạnh tranh hoàn tất (ví dụ timeout và callback của database), `trySuccess`/`tryFailure` thường phù hợp hơn `setSuccess`/`setFailure` để tránh ngoại lệ do double-completion. Với `CompletableFuture.complete`/`completeExceptionally`, giá trị boolean cũng cho biết lời gọi có giành được quyền hoàn tất hay không.

## 3. Luồng nào chạy callback? Đây là vấn đề quan trọng nhất

### Với Netty Future

Listener gắn bằng `ChannelFuture.addListener(...)` thông thường được gọi thông qua `EventExecutor` liên quan đến future; với một Channel thao tác I/O thông thường, đó là EventLoop tương ứng. Vì vậy listener phải ngắn, tránh I/O blocking, `Thread.sleep()` hoặc các lời gọi chờ đồng bộ. Đừng mặc định mọi loại Netty future đều luôn chạy trên cùng một EventLoop: executor phụ thuộc loại future và cách nó được tạo.

~~~java
ChannelFuture write = ctx.writeAndFlush(response);
write.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        // Ngắn và không chặn EventLoop.
        ctx.close();
    }
});
~~~

Một future ghi **thành công** chỉ cho biết Netty đã hoàn tất thao tác theo hợp đồng I/O của nó. Nó không chứng minh peer đã parse dữ liệu, database phía bên kia đã commit hay người dùng đã xem thông báo.

### Với CompletableFuture

Các phép `thenApply`, `whenComplete`, `handle` không có hậu tố `Async` có thể được thực thi bởi **thread hoàn tất future**, hoặc thread gắn callback khi future đã hoàn tất. Vì vậy, trong đoạn sau, nếu `nettyFuture` hoàn tất trên EventLoop, phép biến đổi nặng có thể vô tình chiếm EventLoop:

~~~java
CompletableFuture<Void> cf = toCompletable(nettyWriteFuture);

cf.thenApply(ignored -> {
    // SAI nếu đây là tác vụ nặng: có thể chạy trên EventLoop.
    performSlowDatabaseQuery();
    return "done";
});
~~~

`thenApplyAsync(...)`, `whenCompleteAsync(...)` sẽ chạy qua executor: nếu **không truyền executor**, các phép async thông thường dùng `ForkJoinPool.commonPool()` (hoặc fallback do JDK quy định). Điều đó **không bảo đảm** công việc được giới hạn theo số lượng request hay tài nguyên của dịch vụ. Trong server, nên cung cấp **executor do ứng dụng kiểm soát** nếu cần offload.

~~~java
CompletableFuture<String> result = future
        .thenApplyAsync(value -> calculateExpensiveResult(value),
                boundedBusinessExecutor);
~~~

`boundedBusinessExecutor` là executor có giới hạn do ứng dụng tạo; `calculateExpensiveResult` là công việc cần chuyển khỏi EventLoop. Nếu chỉ chuẩn hóa chuỗi nhỏ, thường không cần offload để tránh overhead điều phối.

### Bảng quy tắc chọn thread

| Tình huống | Thread phù hợp | Lý do |
| --- | --- | --- |
| Đọc frame, parse header nhỏ, cập nhật state riêng của Channel | EventLoop của Channel | Giữ thứ tự I/O và tránh tranh chấp trạng thái |
| `ChannelFuture` listener kiểm tra success/failure | Executor gắn với future, callback ngắn | Không block đường I/O |
| JDBC/HTTP blocking, đọc file chậm, tính toán nặng | Business executor có giới hạn hoặc API async thực sự | Tránh nghẽn EventLoop |
| Kết quả `CompletableFuture` đã sẵn sàng, cần ghi response và cập nhật in-flight | `ctx.executor().execute(...)` | Đưa state per-Channel về đúng EventLoop |
| Logging/metrics chuyên sâu | Cơ chế quan sát không chặn và có hạn mức | Tránh biến error path thành điểm nghẽn |
| Chờ `sync()`/`await()` để tổ chức vòng đời server | Thread startup/shutdown, không phải EventLoop callback | Không tự chặn vòng lặp I/O |

**Quy tắc thực hành:** một future là **phương tiện chuyển kết quả**, không phải chính sách thread. Hãy chọn executor tường minh tại các **ranh giới** giữa tầng mạng và tầng nghiệp vụ.

## 4. Chuyển ChannelFuture thành CompletableFuture<Void>

Với một thao tác `bind`, `connect`, `write` hoặc `close`, `ChannelFuture` cung cấp tín hiệu hoàn tất I/O. Nếu mã điều phối của ứng dụng cần dùng `CompletionStage`, có thể tạo một adapter đơn giản:

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;

import java.util.concurrent.CompletableFuture;

public final class NettyFutures {
    private NettyFutures() {}

    public static CompletableFuture<Void> toCompletable(
            ChannelFuture nettyFuture) {

        CompletableFuture<Void> result = new CompletableFuture<>();

        nettyFuture.addListener((ChannelFutureListener) completed -> {
            if (completed.isSuccess()) {
                result.complete(null);
            } else if (completed.isCancelled()) {
                result.cancel(false);
            } else {
                result.completeExceptionally(completed.cause());
            }
        });

        return result;
    }
}
~~~

Sử dụng:

~~~java
// Tạo ChannelFuture mà không chờ đồng bộ.
ChannelFuture writeFuture = ctx.writeAndFlush(outboundMessage);
CompletableFuture<Void> completion =
        NettyFutures.toCompletable(writeFuture);

completion.whenComplete((ignored, error) -> {
    // Callback này KHÔNG mặc nhiên chạy trên business thread.
    if (error != null) {
        recordWriteFailure(error);
    }
});
~~~

`outboundMessage` và `recordWriteFailure` trong ví dụ là giá trị/hàm ứng dụng chuẩn bị; cần theo dõi lỗi phù hợp với vòng đời connection.

**Ba giới hạn của adapter:**

1. Nó **chỉ phản ánh kết quả I/O**, không chuyển thành xác nhận nghiệp vụ từ peer.
2. `result.cancel(...)` **không tự hủy thao tác Netty gốc**. Muốn truyền cancellation ngược cần thiết kế riêng, và không phải mọi thao tác đã gửi đều có thể hủy an toàn.
3. Khi listener hoàn tất result trên EventLoop, callback `thenApply/whenComplete` (không `Async`) của `CompletableFuture` có thể chạy **ngay trong thread EventLoop**. Không gắn công việc nặng vào adapter chỉ vì giá trị trả về là một `CompletableFuture`.

Nếu cần biểu diễn cả giá trị hoặc thông tin đối tượng `Channel`, có thể tạo `CompletableFuture<Channel>` và hoàn tất bằng `completed.channel()` khi thành công, nhưng cần xác định rõ “thành công” của bind/connect/write đang có ý nghĩa gì.

## 5. Chuyển CompletionStage<T> thành Netty Promise<T>

Chiều ngược lại xảy ra khi một API dùng `CompletableFuture<T>`, nhưng tầng tích hợp Netty muốn trả `io.netty.util.concurrent.Future<T>` có listener được thực thi qua một `EventExecutor`.

Có thể tạo `Promise<T>` từ executor, rồi xếp thao tác hoàn tất promise lên executor đó:

~~~java
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;

import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.RejectedExecutionException;

public final class StageToNetty {
    private StageToNetty() {}

    public static <T> Future<T> adapt(
            CompletionStage<T> source, EventExecutor executor) {

        Promise<T> promise = executor.newPromise();

        source.whenComplete((value, failure) -> {
            try {
                executor.execute(() -> {
                    if (failure == null) {
                        promise.trySuccess(value);
                    } else {
                        promise.tryFailure(unwrap(failure));
                    }
                });
            } catch (RejectedExecutionException rejected) {
                // Executor đã shutdown: không thao tác trạng thái
                // Channel ở thread này; chỉ đánh dấu promise lỗi.
                promise.tryFailure(rejected);
            }
        });

        return promise;
    }

    private static Throwable unwrap(Throwable error) {
        Throwable current = error;
        for (int i = 0; i < 16 && current.getCause() != null; i++) {
            if (!(current instanceof CompletionException)
                    && !(current instanceof ExecutionException)) {
                break;
            }
            current = current.getCause();
        }
        return current;
    }
}
~~~

Ở đoạn này, `Promise<T>` thuộc tầng tích hợp; mã trả về **Netty Future<T>`** cho consumer để consumer không tự ý hoàn tất kết quả. `trySuccess`/`tryFailure` xử lý trường hợp source và timeout/cancellation khác đã hoàn tất promise trước, tránh double-completion.

`executor.execute(...)` là thao tác **lập lịch**; nó không tạo thread mới nếu executor đã là một `EventLoop`. Chỉ đặt những thao tác ngắn trên EventLoop. Việc chuyển từ `CompletionStage` sang promise theo cách trên **không** tự dừng công việc gốc khi Netty future bị cancel, cũng không bảo đảm hoàn tất nếu executor bị shutdown giữa chừng. Với hệ thống nghiêm ngặt cần cơ chế deadline, lifecycle và xử lý trường hợp shutdown rõ ràng.

**Không dùng `ChannelPromise` thay cho business promise:** `ChannelPromise` có ý nghĩa gắn với một thao tác I/O trên Channel, đặc biệt khi viết outbound. Kết quả nghiệp vụ độc lập nên dùng `Promise<T>` hoặc `CompletableFuture<T>` rồi chuyển đổi ở ranh giới phù hợp.

## 6. Ví dụ end-to-end: Netty nhận request, service trả CompletableFuture

Một thiết kế phù hợp là để tầng Netty **chỉ biết interface trả `CompletionStage`**, không biết cụ thể business service có dùng database, HTTP, cache hay executor nào. Business service cũng **không biết `ChannelHandlerContext`**.

Giao thức demo: mỗi request là một dòng UTF-8 kết thúc bằng `\n`, kích thước tối đa 1.024 byte. `PING` trả `PONG\n`, `ECHO text` trả `text\n` và lệnh khác trả `ERR:UNKNOWN\n`. Tối đa **4 request đang xử lý trên một connection**. Nếu quá giới hạn hoặc business executor từ chối nhận task, trả `ERR:BUSY\n`.

~~~text
                          EVENTLOOP
TCP bytes → LineBasedFrameDecoder → StringDecoder → RequestHandler
                                                     │
                                                     ├── kiểm tra in-flight <= 4
                                                     │
                                                     └── service.handleAsync(...)
                                                                 │
                                                     BOUNDED BUSINESS POOL
                                                                 │
                                                      CompletableFuture
                                                                 │
                       EVENTLOOP <── executor.execute(completion)─┘
                          │
                  inFlight--, check active
                          │
                   writeAndFlush(String)
                          │
                    StringEncoder
                          │
                    outbound bytes
~~~

### 6.1. Server Java 17 + Netty 4.x

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class AsyncLineServer {
    static final int MAX_FRAME_BYTES = 1024;
    static final int MAX_IN_FLIGHT_PER_CHANNEL = 4;

    // Service không biết Channel, EventLoop hoặc ByteBuf.
    @FunctionalInterface
    interface RequestService {
        CompletionStage<String> handleAsync(String request);
    }

    public static void main(String[] args) throws InterruptedException {
        // Hàng đợi hữu hạn và AbortPolicy cho phép từ chối khi quá tải.
        ThreadPoolExecutor businessExecutor = new ThreadPoolExecutor(
                2, 4, 30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(128),
                new ThreadPoolExecutor.AbortPolicy());

        RequestService service = command ->
                CompletableFuture.supplyAsync(
                        () -> processCommand(command),
                        businessExecutor);

        EventLoopGroup bosses = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel listening = new ServerBootstrap()
                    .group(bosses, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            installPipeline(ch.pipeline(), service);
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Main thread; không gọi trong EventLoop.
                    .channel();

            System.out.println("Netty async server on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            // Demo lifecycle: từ chối task mới và chờ hữu hạn.
            businessExecutor.shutdown();
            if (!businessExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                businessExecutor.shutdownNow();
            }
            bosses.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    private static String processCommand(String input) {
        // Demo nhẹ; với JDBC/blocking thật, công việc chạy ở
        // businessExecutor thay vì chiếm EventLoop.
        if ("PING".equals(input)) {
            return "PONG";
        }
        if (input.startsWith("ECHO ")) {
            return input.substring(5);
        }
        return "ERR:UNKNOWN";
    }

    static void installPipeline(ChannelPipeline pipeline,
            RequestService service) {
        pipeline.addLast("frame",
                new LineBasedFrameDecoder(MAX_FRAME_BYTES));
        pipeline.addLast("textIn",
                new StringDecoder(StandardCharsets.UTF_8));
        // Outbound từ RequestHandler chạy ngược tới StringEncoder.
        pipeline.addLast("textOut",
                new StringEncoder(StandardCharsets.UTF_8));
        pipeline.addLast("requests",
                new RequestHandler(service));
    }

    static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        private final RequestService service;
        // Handler instance mới mỗi child Channel; chỉ EventLoop sửa state.
        private int inFlight;

        RequestHandler(RequestService service) {
            this.service = service;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            if (inFlight >= MAX_IN_FLIGHT_PER_CHANNEL) {
                reply(ctx, "ERR:BUSY");
                return;
            }

            inFlight++;
            CompletionStage<String> work;
            try {
                // Chỉ gọi API trả stage; implementation phải
                // không chặn thread gọi là EventLoop.
                work = service.handleAsync(request);
                if (work == null) {
                    throw new IllegalStateException("null CompletionStage");
                }
            } catch (RejectedExecutionException rejected) {
                inFlight--;
                reply(ctx, "ERR:BUSY");
                return;
            } catch (RuntimeException error) {
                inFlight--;
                reply(ctx, "ERR:INTERNAL");
                return;
            }

            // whenComplete có thể chạy trên business thread,
            // hoặc inline nếu stage đã hoàn thành.
            work.whenComplete((result, error) -> {
                try {
                    ctx.executor().execute(() -> {
                        // Trở lại EventLoop để cập nhật state per Channel.
                        inFlight--;

                        // Client có thể disconnect trong lúc service chạy.
                        if (!ctx.channel().isActive()) {
                            return;
                        }

                        if (error != null) {
                            reply(ctx, "ERR:INTERNAL");
                        } else {
                            reply(ctx, result == null
                                    ? "ERR:INTERNAL" : result);
                        }
                    });
                } catch (RejectedExecutionException shutdown) {
                    // EventLoop đang tắt: không tự sửa inFlight
                    // hoặc ghi Channel từ worker thread.
                }
            });
        }

        private static void reply(
                ChannelHandlerContext ctx, String text) {
            ctx.writeAndFlush(text + "\n")
                    .addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: ghi metric/log có kiểm soát, không lộ secret.
            ctx.close();
        }
    }
}
~~~

**Những bảo đảm mà ví dụ cố ý giữ:**

1. `RequestHandler` mới được tạo cho **mỗi child Channel**; `inFlight` chỉ được thay đổi trên EventLoop của child đó. Không cần khóa cho biến này trong cấu hình pipeline mặc định.
2. `RequestService` là interface nhận `String`, không giữ reference tới `ChannelHandlerContext` hay `ByteBuf`; service có thể dùng `CompletableFuture`, nhưng chính implementation phải bảo đảm trả stage **nhanh, không blocking**.
3. `ThreadPoolExecutor` có queue hữu hạn và `AbortPolicy`, nên quá tải có thể từ chối task thay vì giữ vô hạn request trong bộ nhớ.
4. Completion được đưa về `ctx.executor().execute(...)` để cập nhật `inFlight` và quyết định response trên EventLoop, kể cả khi future đã hoàn tất ngay khi `whenComplete` được gắn.
5. Handler kiểm tra `isActive()` trước khi gửi. Nếu client đã đóng trong lúc service chạy, ví dụ bỏ response.
6. `StringDecoder` chuyển inbound `ByteBuf` thành `String`; phần business không cầm buffer reference-counted. `StringEncoder` tạo outbound bytes; write completion được theo dõi qua `CLOSE_ON_FAILURE`.
7. Các lỗi công khai được ánh xạ thành mã cố định; không gửi nội dung exception của database/transport cho client.

**Giới hạn của demo:** logic `PING`/`ECHO` rất nhẹ và trong thực tế có thể xử lý ngay trên EventLoop mà không cần pool. Pool ở đây để minh họa ranh giới khi thay bằng công việc **thật sự blocking/nặng**. Mã chưa thực hiện authentication, TLS, total connection quota, timeout nghiệp vụ hoặc graceful drain mọi child. `MAX_IN_FLIGHT_PER_CHANNEL` không thay thế quota toàn server và watermark outbound.

### 6.2. Vì sao không viết thế này?

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) throws Exception {

    // PHẢN VÍ DỤ 1: chặn EventLoop để lấy kết quả.
    String result = service.handleAsync(request)
            .toCompletableFuture().get();
    ctx.writeAndFlush(result + "\n");

    // PHẢN VÍ DỤ 2: nếu callback chạy trên business thread,
    // truy cập state per-channel trực tiếp sẽ gây race.
    service.handleAsync(request).whenComplete((reply, error) -> {
        perChannelCounter++;  // Không bảo đảm chạy ở EventLoop.
        ctx.writeAndFlush(reply + "\n");
    });
}
~~~

`get()`/`join()` chặn EventLoop, làm các connection cùng loop phải đợi; nếu kết quả phụ thuộc vào công việc cần chính EventLoop đó hoàn thành, nguy cơ deadlock đặc biệt rõ. Với phản ví dụ thứ hai, Netty cho phép thao tác ghi từ thread khác trong nhiều trường hợp, nhưng **biến trạng thái do handler sở hữu** vẫn cần được điều phối; ghi và cập nhật trạng thái trong cùng callback trên EventLoop giúp hợp đồng rõ ràng hơn.

## 7. Cancellation, timeout và kết quả đến muộn

Một future bị hủy **không đồng nghĩa** socket đã đóng, truy vấn database ngừng ngay hoặc remote service hủy request. Phải phân biệt:

- **Hủy trạng thái chờ:** `CompletableFuture.cancel(false)` chuyển future sang trạng thái cancelled; không tự ngắt một tác vụ đang chạy như kỳ vọng từ `FutureTask`.
- **Hủy nguồn công việc:** cần API cancellation riêng của database/HTTP client hoặc cơ chế interruption hợp lệ; nhiều thao tác I/O đã gửi không thể thu hồi.
- **Đóng Channel:** `ctx.close()` ngăn tiếp tục giao tiếp trên connection đó, nhưng tác vụ business đang chạy vẫn cần quản lý riêng.
- **Kết quả về muộn:** client có thể đã disconnect hoặc timeout trong lúc service xử lý; callback phải kiểm tra trạng thái và request identity trước khi ghi response.

`CompletableFuture.orTimeout(duration, unit)` làm future hoàn tất ngoại lệ khi quá thời hạn, còn `completeOnTimeout(value, duration, unit)` cung cấp giá trị fallback. **Chúng không tự buộc tác vụ nền dừng lại.** Cần tránh áp dụng `orTimeout` trực tiếp trên một `CompletableFuture` đang được chia sẻ cho nhiều consumer nếu họ có hợp đồng timeout khác nhau.

Ví dụ timeout cho **một request**, dùng stage phụ:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

CompletionStage<String> original = service.handleAsync(command);

// Tạo dependent stage rồi áp dụng timeout cho góc nhìn request này,
// không hoàn tất cưỡng bức original nếu original được chia sẻ.
CompletableFuture<String> withDeadline = original
        .thenApply(Function.identity())
        .toCompletableFuture()
        .orTimeout(2, TimeUnit.SECONDS);

withDeadline.whenComplete((value, error) -> {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }
        if (error != null) {
            ctx.writeAndFlush("ERR:TIMEOUT\n");
        } else {
            ctx.writeAndFlush(value + "\n");
        }
    });
});
~~~

Đây là đoạn **minh họa** trong một handler có `ctx`, `command` và `service`; code hoàn chỉnh phải kết hợp đếm request in-flight, xử lý executor shutdown, cancellation thật của nguồn và write future. `orTimeout` có thể khiến callback chạy trên một thread do cơ chế timeout của JDK kích hoạt; vì thế **vẫn phải đưa thao tác Channel về EventLoop**. Timeout không bảo đảm nguồn công việc sẽ không tiếp tục chạy hoặc tạo side effect sau khi response timeout đã gửi.

### Cạnh tranh hoàn tất và chỉ gửi một response

Một request có thể có nhiều đường kết thúc: service thành công, service thất bại, timeout hoặc client disconnect. Nếu tự cài đặt nhiều callback độc lập gửi response, bạn có thể gửi **hai response cho cùng request**. Hãy gom các đường kết thúc vào **một future đại diện kết quả cuối** hoặc một trạng thái hoàn tất atomic, sau đó chỉ gửi response ở **một nơi**. Cần request ID để đối chiếu nếu giao thức cho phép nhiều request in-flight.

## 8. Thứ tự response khi hoàn tất bất đồng bộ

Một EventLoop xử lý các callback `channelRead` theo thứ tự nhận event, nhưng các request được giao cho pool có thể hoàn tất **không theo thứ tự đến**:

~~~text
TCP input:          request A ---------- request B
Service start:        A                     B
Service finish:                       B ----------- A
Outbound response:                    B ----------- A
~~~

Nếu giao thức có **correlation ID**, client có thể ghép mỗi response với request tương ứng. Nếu giao thức yêu cầu response **đúng thứ tự request**, ứng dụng phải xây hàng đợi thứ tự trên từng Channel (có giới hạn bộ nhớ, timeout, cleanup), hoặc chỉ cho phép một request in-flight tại một thời điểm.

Ví dụ demo `AsyncLineServer` nhận nhiều dòng nhưng **không gắn request ID**, nên nếu service xử lý bất đồng bộ chậm nhanh khác nhau, thứ tự response có thể khác thứ tự request. Đối với TCP line protocol không có ID, nên áp dụng một trong hai chính sách có tài liệu rõ ràng: `MAX_IN_FLIGHT_PER_CHANNEL = 1` (xử lý tuần tự) hoặc mở rộng wire format để có request ID.

**Không giải quyết thứ tự bằng cách gọi `join()` ngay sau `supplyAsync`**: nó chỉ tạo blocking tại EventLoop, đánh mất lợi ích của Netty.

## 9. ByteBuf ownership và Future: đừng giữ dữ liệu đã được release

Một ranh giới ít hiển nhiên là giữ `ByteBuf` qua callback `CompletableFuture`. Xem phản ví dụ:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    serviceAsync().whenComplete((result, error) -> {
        // NGUY HIỂM: SimpleChannelInboundHandler<ByteBuf>
        // có thể đã auto-release input khi callback kết thúc.
        parseBytes(input);
    });
}
~~~

`SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release inbound `ByteBuf` sau `channelRead0`. Khi callback async chạy, buffer có thể không còn hợp lệ. Giải pháp thường tốt nhất là **decode/copy thành một DTO hoặc `byte[]` có vòng đời độc lập** trước khi giao việc. Nếu thật sự muốn giữ cùng `ByteBuf`, phải `retain()` trước khi trả về và `release()` đúng một lần ở nhánh thành công/thất bại/cancel của tác vụ sau cùng.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    // Chuyển ByteBuf thành byte[] độc lập trong lúc buffer còn hợp lệ.
    byte[] payload = new byte[input.readableBytes()];
    input.getBytes(input.readerIndex(), payload);

    CompletionStage<Result> work = service.processAsync(payload);
    work.whenComplete((value, error) -> {
        // Không truy cập input; chỉ dùng dữ liệu độc lập hoặc value.
        ctx.executor().execute(() -> finishRequest(ctx, value, error));
    });
}
~~~

`Result`, `service.processAsync` và `finishRequest` là các thành phần ứng dụng trong đoạn minh họa. Production phải giới hạn `payload.length` bằng frame decoder, giới hạn request đang xử lý và quản lý việc callback đến sau khi EventLoop đã shutdown.

Khi ứng dụng truyền một `ByteBuf` cho `ctx.writeAndFlush(buf)`, ownership outbound chuyển sang Netty theo hợp đồng thông thường: **không release buffer ngay sau khi gọi**. Việc hoàn tất `ChannelFuture` không phải lời mời release lại đối tượng đã chuyển ownership. Với test `EmbeddedChannel.readOutbound()`, buffer lấy ra lại thuộc ownership của test và cần được release sau assert.

## 10. Lỗi CompletableFuture không đồng nghĩa exceptionCaught của pipeline

Một `CompletableFuture` thất bại có thể được biểu diễn bằng `CompletionException` hoặc exception nghiệp vụ trong completion stage; lỗi này **không tự động biến thành một `exceptionCaught()`** trong `ChannelPipeline`. Handler sở hữu adapter phải quyết định:

- Lỗi nghiệp vụ có thể phục hồi: trả mã lỗi giao thức đã định nghĩa, giữ connection nếu an toàn.
- Timeout/quota: trả mã lỗi phù hợp, có thể đóng hoặc từ chối request mới.
- Lỗi không dự đoán được: log/metric có kiểm soát, không lộ exception message, đóng hoặc phản hồi lỗi nội bộ.
- Transport write failure: đăng ký `ChannelFutureListener`, đóng/cleanup theo kết quả I/O.
- Lỗi từ TLS/codec: xử lý qua pipeline và event/future tương ứng, không chờ business future.

Ví dụ các hướng lỗi khác nhau:

~~~text
Business exception ──────► CompletionStage exceptional
                                │
                       adapter on EventLoop
                                │
                       ERR:INTERNAL / close

Write failure ───────────► ChannelFuture failed
                                │
                       ChannelFutureListener
                                │
                              close

Decoder exception ───────► pipeline.exceptionCaught(...)
                                │
                       protocol error / close

TLS handshake failure ───► handshakeFuture/userEventTriggered
                                │
                       close, không trả plaintext
~~~

Một `whenComplete` bị ném exception cũng có thể làm stage **được trả về từ `whenComplete`** thất bại; nếu bỏ qua stage đó, lỗi mới có thể bị mất dấu. Trong mã production, bảo đảm callback không ném không kiểm soát, hoặc quan sát completion của stage sau. Tránh biến lỗi gửi response thành vòng lặp cố gửi một response lỗi khác vô hạn.

## 11. Backpressure và giới hạn hàng đợi: Future không phải bộ điều tiết tải

Dù tất cả request đều trả về `CompletableFuture`, hệ thống có thể bị quá tải nếu liên tục tạo hàng triệu future:

- `ThreadPoolExecutor` với queue vô hạn giữ request và object trong RAM.
- Mỗi Channel có outbound buffer có thể tăng nếu peer đọc chậm.
- Completion callback có thể xếp quá nhiều task lên EventLoop.
- Một request in-flight giữ state, metadata, buffer đã copy hoặc resource ở backend.
- Callback hoàn tất có thể chạy sau khi request đã timeout, khiến tài nguyên tiếp tục bị chiếm.

Vì vậy cần **nhiều lớp giới hạn**:

| Giới hạn | Cơ chế gợi ý | Không thay thế được |
| --- | --- | --- |
| Tối đa request in-flight mỗi Channel | Counter/state trên EventLoop | Quota tổng server |
| Tổng tác vụ nghiệp vụ | Bounded executor hoặc semaphore | Kích thước pending outbound |
| Outbound bytes | `WriteBufferWaterMark` và `Channel.isWritable()` | Queue ở tầng ứng dụng |
| Inbound load | `AUTO_READ` hoặc read-on-demand theo giao thức | Quy trình resume để tránh kẹt |
| Deadline | Timeout future và cancellation nguồn nếu có | Đảm bảo side effect đã rollback |
| Connection/TLS | Admission control, handshake timeout, rate limit | Kiểm soát payload/frame |
| Payload memory | Frame decoder có giới hạn, copy/retain hợp lý | Thời gian xử lý backend |

**Cảnh báo về `AUTO_READ=false`:** Netty ngừng tự kích hoạt các lần đọc tiếp theo theo cấu hình, nhưng dữ liệu vẫn có thể nằm trong kernel buffer hoặc đã đến trước đó. Đừng tắt đọc mà quên quy tắc `read()`/bật lại; cần thiết kế để không tự tạo deadlock protocol.

`isWritable() == true` cũng không phải bằng chứng peer đã xử lý dữ liệu. Nó là tín hiệu điều tiết outbound theo cơ chế buffer, không phải ACK tầng ứng dụng.

## 12. Kiểm thử bằng EmbeddedChannel và CompletableFuture do test điều khiển

`EmbeddedChannel` cho phép test callback và thứ tự pipeline mà **không cần socket thật hoặc sleep**. Với một `RequestService` trả về `CompletableFuture` do test sở hữu, ta điều khiển thời điểm hoàn tất để kiểm tra tính bất đồng bộ.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

class AsyncLineServerTest {

    @Test
    void khongTraLoiTruocKhiCompletableFutureHoanTat() {
        CompletableFuture<String> pending = new CompletableFuture<>();
        AsyncLineServer.RequestService service = request -> pending;

        EmbeddedChannel ch = new EmbeddedChannel();
        AsyncLineServer.installPipeline(ch.pipeline(), service);

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // Chưa đủ frame.

            ch.writeInbound(Unpooled.copiedBuffer(
                    "NG\n", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // Đã có frame, nhưng service pending.

            pending.complete("PONG");
            ch.runPendingTasks();           // Completion được xếp lên executor.
            assertEquals("PONG\n", readString(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void loiNghiepVuDuocChuyenThanhMaLoiOnDinh() {
        CompletableFuture<String> pending = new CompletableFuture<>();
        EmbeddedChannel ch = new EmbeddedChannel();
        AsyncLineServer.installPipeline(
                ch.pipeline(), request -> pending);

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PING\n", StandardCharsets.UTF_8));

            pending.completeExceptionally(
                    new IllegalStateException("Internal secret error"));
            ch.runPendingTasks();

            assertEquals("ERR:INTERNAL\n", readString(ch));
            assertTrue(ch.isOpen()); // Demo giữ connection khi service lỗi.
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void quaGioiHanInFlightThiTuChoiThemRequest() {
        CompletableFuture<String> pending = new CompletableFuture<>();
        EmbeddedChannel ch = new EmbeddedChannel();
        AsyncLineServer.installPipeline(
                ch.pipeline(), request -> pending);

        try {
            for (int i = 0; i < 5; i++) {
                ch.writeInbound(Unpooled.copiedBuffer(
                        "PING\n", StandardCharsets.UTF_8));
            }

            // 4 request pending; request thứ 5 bị từ chối.
            assertEquals("ERR:BUSY\n", readString(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static String readString(EmbeddedChannel ch) {
        ByteBuf out = ch.readOutbound();
        assertNotNull(out);
        try {
            return out.toString(StandardCharsets.UTF_8);
        } finally {
            out.release(); // Test sở hữu buffer do readOutbound trả về.
        }
    }
}
~~~

Trong hai test đầu, việc gọi `runPendingTasks()` thể hiện callback đã đưa công việc về executor của `EmbeddedChannel` thay vì gửi response trực tiếp trên thread hoàn tất service. Không cần `Thread.sleep()` hay đoán thời gian worker pool.

Test thứ ba chứng minh giới hạn **per-Channel**; nó không chứng minh server có tổng quota hay pool được giới hạn. Với test shutdown, nên hoàn tất/cancel các pending future sau khi đóng channel và kiểm tra không có ghi dữ liệu muộn hoặc rò rỉ tài nguyên.

### Những gì EmbeddedChannel không chứng minh

`EmbeddedChannel` dùng in-memory event loop, không phải NIO `Selector` với nhiều TCP socket. Cần integration/load test để đánh giá:

- Cạnh tranh giữa callback business ở thread ngoài và EventLoop thật.
- Client disconnect trước khi service hoàn tất.
- Timeout, cancellation và result tới muộn.
- Ghi thất bại khi peer đóng hoặc nhận chậm.
- Hàng nghìn request/future đồng thời và bounded executor bị quá tải.
- TLS handshake, codec ở hai đầu và thứ tự phản hồi theo protocol.
- Graceful shutdown khi vẫn còn future hoặc task đang chạy.

## 13. Anti-pattern và phương án thay thế

| Anti-pattern | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| `future.get()`/`join()` trong `channelRead0` | Chặn EventLoop, có thể deadlock | Callback/listener và completion bất đồng bộ |
| `CompletableFuture.supplyAsync(...)` không chỉ định executor | Tải khó kiểm soát trên common pool | Executor có giới hạn do ứng dụng quản lý |
| `thenApply(heavyWork)` sau khi bridge ChannelFuture | Có thể chạy trên EventLoop | `thenApplyAsync(heavyWork, boundedExecutor)` |
| `whenComplete` của business sửa state handler trực tiếp | Callback có thể ở business thread | `ctx.executor().execute(...)` |
| Dùng `EventLoop.execute(blockingWork)` để “offload” | Work vẫn chạy trên EventLoop | Offload thực sự sang worker pool/API non-blocking |
| Giữ `ByteBuf` từ inbound callback sang future | Use-after-release hoặc leak | Copy DTO/bytes hoặc retain/release có chủ đích |
| Cancel `CompletableFuture` rồi cho rằng DB tự rollback | Cancellation không phải giao dịch rollback | Deadline/cancellation nguồn và idempotency |
| `orTimeout` trực tiếp trên future chung | Ảnh hưởng tới mọi consumer chia sẻ | Timeout trên dependent stage dành cho request |
| Không kiểm tra `ChannelFuture.isSuccess()` | Mất lỗi outbound write | Listener kiểm tra failure, close/metric |
| Không kiểm tra `channel.isActive()` khi kết quả về | Ghi vào connection đã đóng | Kiểm tra lifecycle trên EventLoop |
| Không giới hạn số in-flight và executor queue | Tràn bộ nhớ khi traffic tăng | Counter, bounded queue, quota/backpressure |
| Dùng callback completion tạo response hai lần | Timeout và success cạnh tranh | Một nguồn kết quả cuối, response một lần |
| Cho rằng future write success là ACK nghiệp vụ | TCP/Netty không chứng minh remote commit | Correlation ID + application ACK |

## 14. Tình huống thực tế: gateway xử lý lệnh thiết bị

Một gateway Netty nhận lệnh từ 8.000 thiết bị TCP. Mỗi lệnh được decode theo length-prefix, cần xác thực, ghi vào storage và trả ACK chỉ sau khi storage xác nhận. Các thiết bị có thể nhận chậm, reconnect và gửi nhiều lệnh liên tiếp.

Thiết kế hợp lý:

1. `ChannelPipeline` đặt `SslHandler` trước framing/codec khi dùng TLS, sau đó auth và handler nghiệp vụ. Decoder có giới hạn frame để không tích lũy payload quá lớn.
2. Handler nhận request đã parse, kiểm tra authentication và hạn mức per-Channel; không chạy JDBC blocking trên EventLoop.
3. Storage adapter trả `CompletionStage<StoreResult>` hoặc được offload sang bounded executor. Business service không giữ `ChannelHandlerContext`.
4. Completion được đưa về `channel.eventLoop().execute(...)` để cập nhật state phiên, kiểm tra request còn hợp lệ, gửi response và quan sát `ChannelFuture`.
5. Nếu client đóng trước completion, cleanup request registry và tránh ghi vào channel cũ. Không nhận định storage “chưa ghi” chỉ vì client đã timeout; dùng idempotency key và chính sách reconcile.
6. Với outbound congestion, quan sát `isWritable()` và điều tiết producer có hạn mức; không chỉ tạo thêm `CompletableFuture` để trì hoãn áp lực.
7. Khi shutdown, đóng accept, ngừng nhận việc mới, drain/cancel công việc với deadline, đóng child rồi shutdown các executor. Không gọi `sync()/await()` trong EventLoop.

Nếu gateway gửi ACK **ngay khi `ChannelFuture` của write thành công** mà chưa chờ storage, ACK có thể vi phạm ý nghĩa “đã ghi bền vững”. Future của **I/O** và future của **nghiệp vụ** là hai hợp đồng độc lập; chỉ business protocol mới xác định khi nào ACK được phép phát.

### Câu hỏi tự kiểm tra

1. **`CompletableFuture` có đảm bảo mọi callback chạy trên một thread riêng không?** Không. Callback không `Async` có thể chạy trên thread hoàn tất future hoặc caller gắn callback.
2. **Adapter `ChannelFuture → CompletableFuture` có tự offload tác vụ nặng không?** Không. Listener có thể hoàn tất future ngay trên Netty EventLoop.
3. **Khi nào cần `thenApplyAsync(..., executor)`?** Khi phép biến đổi tốn CPU hoặc có khả năng chặn, phải chuyển khỏi EventLoop sang executor được kiểm soát.
4. **Vì sao completion từ business service cần quay về EventLoop?** Để đồng bộ việc cập nhật trạng thái theo Channel và thực hiện response theo thứ tự điều phối rõ ràng.
5. **`Promise.trySuccess` khác `setSuccess` thế nào?** `trySuccess` trả boolean nếu đã hoàn tất trước, giúp giải quyết race mà không ném lỗi do double-completion.
6. **Cancel wrapper `CompletableFuture` có hủy kết nối hoặc thao tác write không?** Không tự động. Cancellation propagation phải thiết kế riêng.
7. **`orTimeout` có bảo đảm truy vấn database dừng hẳn không?** Không. Nó làm future timeout; backend có thể tiếp tục.
8. **Một `SimpleChannelInboundHandler<ByteBuf>` có thể giữ buffer tới khi future hoàn tất không?** Chỉ khi copy hoặc retain đúng và release cân bằng; không giữ raw input đã bị auto-release.
9. **Nhiều request in-flight có bảo đảm response theo thứ tự nhận không?** Không nếu service hoàn tất khác thứ tự; cần correlation ID hoặc serialization.
10. **`ChannelFuture` ghi thành công có đủ để báo lệnh thiết bị đã commit vào storage không?** Không; cần tín hiệu nghiệp vụ tương ứng.

**Ghi nhớ:** Khi tích hợp Netty Future/Promise với `CompletableFuture`, hãy chỉ rõ **nguồn hoàn tất**, **executor chạy từng callback**, **ranh giới EventLoop–business worker**, **lifecycle Channel**, **quy tắc cancellation/timeout**, **ownership ByteBuf** và **giới hạn tải**. Dùng future để truyền kết quả bất đồng bộ, không dùng nó để che giấu blocking, race condition hoặc thiếu xác nhận đầu-cuối.
