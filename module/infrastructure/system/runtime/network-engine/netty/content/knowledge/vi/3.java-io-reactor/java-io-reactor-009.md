# Khi tác vụ nghiệp vụ chặn vẫn làm nghẽn hệ thống non-blocking

## 1. Non-blocking I/O không đồng nghĩa toàn bộ hệ thống không bị chặn

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta học xây dựng client/server bất đồng bộ với `EventLoop`, `Channel`, pipeline handler, codec, transport TCP/UDP và quản lý `ByteBuf`. Một ngộ nhận dễ gặp là: *“Đã dùng Netty hoặc Java NIO không chặn, vì sao server vẫn đứng khi truy vấn database chậm?”*

Lý do là **non-blocking I/O chỉ nói về cách thread thực hiện thao tác I/O**, không tự bảo đảm mọi mã nghiệp vụ trên thread đó đều không chặn. Nếu một handler gọi hàm chặn trong 500 ms, thread chạy handler không thể tiếp tục điều phối các sự kiện I/O khác trong 500 ms ấy. Khi nhiều `Channel` chia sẻ cùng `EventLoop`, độ trễ có thể lan sang cả các kết nối vốn không liên quan đến yêu cầu gây chặn.

Hãy phân biệt ba đặc tính:

| Khái niệm | Điều nó mô tả | Điều nó **không** bảo đảm |
| --- | --- | --- |
| **Non-blocking I/O** | Một lệnh đọc/ghi trên channel được cấu hình phù hợp có thể trả về ngay, kể cả khi chưa có dữ liệu hoặc chưa ghi hết | Callback xử lý dữ liệu không gọi hàm chặn |
| **Asynchronous API** | Thao tác có thể trả về ngay với future, callback hoặc tín hiệu hoàn tất sau | Tất cả công việc bên trong đều không dùng thread chờ; không thể bị nghẽn |
| **Event-driven / Reactor** | Một vòng lặp nhận sự kiện I/O và phân phối cho handler | Handler luôn hoàn thành nhanh; các tác vụ sẽ tự tách sang thread khác |

**Câu hỏi cốt lõi:** *Thread nào đang chạy dòng mã này, và trong lúc chờ kết quả, thread đó còn làm được việc gì khác không?*

## 2. Reactor và EventLoop thực sự vận hành thế nào?

Trong Java NIO, một `Selector` có thể theo dõi nhiều `SocketChannel` ở chế độ không chặn. Nó báo các điều kiện sẵn sàng như `OP_ACCEPT`, `OP_READ` và `OP_WRITE`. Ở mô hình Reactor, ứng dụng xử lý sự kiện được báo bằng cách gọi handler phù hợp.

Netty tổ chức mô hình này với `EventLoopGroup`, `EventLoop`, `Channel` và `ChannelPipeline`. Trong cách cấu hình phổ biến, một `Channel` đã đăng ký gắn với một `EventLoop`; mỗi `EventLoop` phụ trách xử lý I/O và các tác vụ được giao cho nhiều channel. Các handler mặc định được gọi trên executor gắn với pipeline context, thường là chính I/O `EventLoop` nếu ứng dụng không chỉ định executor khác.

~~~text
                         NioEventLoopGroup
                                  |
                   +--------------+--------------+
                   |                             |
               EventLoop-1                   EventLoop-2
                   |                             |
             +-----+-----+                 +-----+-----+
             |     |     |                 |           |
         Channel A B     C             Channel D    Channel E
                   |
              inbound event
                   |
             decoder / handler
                   |
              business logic
~~~

Sơ đồ minh họa rằng **nhiều channel có thể dùng chung một event loop**, chứ không có một thread riêng cho mỗi kết nối. Một vòng lặp thường nhận sự kiện, chạy các tác vụ đã xếp lịch, kích hoạt pipeline, rồi quay lại xử lý những việc tiếp theo. Nó không thể đồng thời thực hiện các đoạn mã Java khác nhau trên cùng một thread.

Điều đáng chú ý: lời gọi `select()` có thể **chờ** sự kiện I/O theo đúng thiết kế; việc chờ này khác bản chất với handler vô tình gọi `Thread.sleep()`, JDBC đồng bộ hoặc `Future.get()`. Trường hợp thứ hai giữ thread trong lúc dữ liệu/sự kiện cho các channel khác có thể đã sẵn sàng.

### Dòng thời gian của lỗi nghẽn

Giả sử Channel A và B cùng chạy trên EventLoop-1:

~~~text
Thời gian       0 ms         10 ms                       310 ms
                |-----------|----------------------------|
EventLoop-1     xử lý A     Handler A: JDBC chờ 300 ms    xử lý B
Channel B       dữ liệu đến lúc 20 ms   ...phải đợi...     được đọc
~~~

Mặc dù socket B đã sẵn sàng để đọc ở mốc 20 ms, thread event loop bị giữ bởi yêu cầu A nên B không được xử lý kịp. Ví dụ thời gian chỉ nhằm giải thích cơ chế; độ trễ thật phụ thuộc tải, số event loop, lịch tác vụ và cấu hình.

Một request gây chặn có thể làm chậm:

- Dữ liệu inbound của các channel được phân công lên cùng event loop.
- Việc flush hoặc xử lý các tác vụ outbound đang đợi event loop.
- Timer, callback, task đã được xếp lịch trên executor ấy.
- Những lần đọc tiếp theo, dẫn đến tăng bộ đệm socket và áp lực tài nguyên.

**Vì vậy, “không chặn ở tầng socket” không đồng nghĩa “không chặn ở tầng xử lý yêu cầu”.**

## 3. Những tác vụ nghiệp vụ nào có thể chặn?

Không chỉ `Thread.sleep()` mới gây vấn đề. Trong hệ thống Java/Netty, những nguồn phổ biến gồm:

| Tác vụ | Ví dụ | Vì sao nguy hiểm trên EventLoop |
| --- | --- | --- |
| I/O cơ sở dữ liệu đồng bộ | JDBC `executeQuery()`, `executeUpdate()` | Thread chờ kết quả DB hoặc connection pool |
| Gọi dịch vụ đồng bộ | HTTP client `send()`, RPC blocking stub | Thread chờ mạng/dịch vụ ngoài |
| Chờ future/latch | `CompletableFuture.join()`, `Future.get()`, `CountDownLatch.await()` | Biến hoạt động bất đồng bộ thành đợi đồng bộ |
| Khóa và tranh chấp | `synchronized` lâu, `Lock.lock()` khi tranh chấp | Thread chờ quyền sở hữu lock |
| I/O tệp hoặc ghi log đồng bộ | Đọc file lớn, fsync, appender chậm | Thread phải chờ thiết bị lưu trữ hoặc logger |
| Xử lý CPU nặng | Nén/giải nén lớn, hashing hàng triệu vòng, parse payload khổng lồ | Không đợi I/O nhưng chiếm thread quá lâu |
| Chờ có chủ đích | `Thread.sleep()`, retry loop đồng bộ | Thread không xử lý sự kiện khác |
| Bất ngờ qua thư viện | Khởi tạo kết nối, load tài nguyên, API che giấu lời gọi blocking | Handler nhìn ngắn nhưng lời gọi bên trong vẫn chặn |

Hai nhóm cuối cần phân biệt: một tác vụ CPU nặng không nhất thiết “blocking I/O”, nhưng vẫn gây **event-loop starvation** vì không nhường thread. Bất kỳ mã nào chạy dài trên event loop đều có thể tăng latency cho các channel khác.

### Vấn đề có thể xuất hiện ở mọi vị trí callback

Không chỉ `channelRead0()` gây nghẽn. Những callback như `channelActive()`, `userEventTriggered()`, `exceptionCaught()`, timer, `ChannelFutureListener` hoặc một callback `CompletableFuture` chạy trực tiếp trên event loop cũng có thể làm nghẽn.

Một API có tên “async” không mặc nhiên giúp ích nếu ngay sau đó gọi `join()`:

~~~java
// SAI khi đang chạy trên I/O EventLoop:
CompletableFuture<Order> future = orderService.fetchAsync(orderId);
Order order = future.join(); // Chặn cho đến khi có kết quả.
ctx.writeAndFlush(encode(order));
~~~

Đoạn trên là mã minh họa: `orderService` và `encode` là hàm ứng dụng. Đường gọi `fetchAsync()` có thể bất đồng bộ thật, nhưng `join()` vẫn chiếm thread hiện tại khi future chưa hoàn thành.

## 4. Ví dụ lỗi trong handler Netty

Giả sử một server TCP nhận lệnh dạng một dòng. Pipeline dùng `LineBasedFrameDecoder` và `StringDecoder` để chuyển byte stream thành `String`. Handler sau đây cố tình chặn:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class BlockingOrderHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) throws Exception {
        // Minh họa cho JDBC/HTTP đồng bộ chờ 300 ms.
        Thread.sleep(300);

        // Phần ghi bất đồng bộ không bù được 300 ms đã chặn event loop.
        ctx.writeAndFlush("DONE:" + request + "\n");
    }
}
~~~

Nếu handler này được thêm bình thường:

~~~java
pipeline.addLast(new BlockingOrderHandler());
~~~

thì theo cấu hình mặc định, callback sẽ chạy trên executor của `ChannelHandlerContext`, thường là I/O `EventLoop`. Việc dùng `ctx.writeAndFlush()` trả về `ChannelFuture` **không thể khôi phục** khoảng thời gian thread đã bị chặn trước đó.

Tình huống sẽ nghiêm trọng hơn khi:

1. Một số kết nối gửi lệnh gây xử lý lâu.
2. Các event loop tương ứng bị giữ bởi handler.
3. Nhiều channel khác chậm đọc, timeout hoặc xếp hàng xử lý.
4. Client retry; lưu lượng mới tăng thêm.
5. Hàng đợi công việc và các bộ đệm tiếp tục lớn lên, gây thêm áp lực CPU/bộ nhớ.

Lỗi này đôi khi bị chẩn đoán nhầm thành “Netty chậm”, “Selector có vấn đề” hoặc “TCP không đủ nhanh”. Nguyên nhân thực tế nằm ở **công việc nghiệp vụ đang chiếm thread I/O**.

## 5. Giải pháp 1: tách đoạn blocking sang executor khác

Khi thư viện nghiệp vụ **bắt buộc** dùng API chặn (ví dụ JDBC đồng bộ), có thể giữ I/O trên `NioEventLoopGroup` và chạy handler nghiệp vụ trên một `EventExecutorGroup` riêng.

Trong Netty 4.x, `ChannelPipeline.addLast(EventExecutorGroup, String, ChannelHandler)` cho phép chỉ định executor group cho handler. Netty phân phối các callback của handler đó sang executor của group; event loop phụ trách socket được giải phóng khỏi thao tác blocking trong handler ấy.

### Server minh họa với DefaultEventExecutorGroup

~~~java
import io.netty.bootstrap.ServerBootstrap;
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
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import java.nio.charset.StandardCharsets;

public final class OffloadedNettyServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup acceptLoops = new NioEventLoopGroup(1);
        EventLoopGroup ioLoops = new NioEventLoopGroup();
        DefaultEventExecutorGroup businessWorkers =
            new DefaultEventExecutorGroup(8);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(acceptLoops, ioLoops)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            // Chỉ handler nghiệp vụ dùng executor riêng.
                            .addLast(
                                businessWorkers,
                                "blockingBusiness",
                                new BlockingBusinessHandler()
                            );
                    }
                });

            bootstrap.bind(9000).sync()
                .channel().closeFuture().sync();
        } finally {
            businessWorkers.shutdownGracefully().sync();
            ioLoops.shutdownGracefully().sync();
            acceptLoops.shutdownGracefully().sync();
        }
    }

    private static final class BlockingBusinessHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request)
                throws Exception {
            // Chỉ để mô phỏng thao tác chặn (ví dụ JDBC đồng bộ).
            // Đoạn này chạy trên businessWorkers, không trên I/O EventLoop.
            Thread.sleep(300);
            ctx.writeAndFlush("DONE:" + request + "\n");
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
~~~

Đây là ví dụ **Netty 4.x** xử lý giao thức theo dòng, giả lập blocking bằng `Thread.sleep()`. Nó có thể cần các module Netty phù hợp trong classpath. Server chưa có TLS, authentication, timeout, giới hạn công việc chờ hoặc shutdown chủ động theo môi trường vận hành; **không nên dùng nguyên trạng làm hệ thống production**.

Chú ý ba chi tiết:

- `bind(9000).sync()` và `closeFuture().sync()` được gọi trên thread `main` trong quá trình khởi tạo/chờ kết thúc. **Không** đặt lời gọi `sync()` hoặc `await()` chờ một future liên quan tới chính event loop ngay bên trong handler đang chạy trên event loop.
- Các decoder vẫn chạy trên I/O event loop và cần xử lý nhanh. Chỉ handler có tham số `businessWorkers` mới được tách sang group riêng.
- Việc gọi `ctx.writeAndFlush()` từ executor của handler được Netty điều phối an toàn về mặt thread. Tuy nhiên, hoàn tất thao tác ghi ở tầng transport **không** chứng minh bên nhận đã xử lý thành công ở tầng nghiệp vụ.

### Giải pháp này đã đủ chưa?

**Chưa.** Việc chuyển phần chặn khỏi I/O EventLoop giúp các kết nối còn được xử lý sự kiện I/O. Nhưng **worker thread vẫn bị chặn**, nên tổng năng lực xử lý nghiệp vụ bị giới hạn bởi số worker và thời gian xử lý mỗi yêu cầu.

Ví dụ giả định một request giữ worker trung bình 200 ms:

- 8 worker có công suất lý tưởng khoảng 8 / 0,2 = **40 yêu cầu/giây** nếu mỗi worker chỉ xử lý một request tại một thời điểm và bỏ qua overhead.
- Khi lượng request ổn định là **100 yêu cầu/giây**, số request chờ có thể tăng khoảng 60 request mỗi giây trong lúc hệ thống chưa áp dụng điều tiết.
- Sau một phút, backlog có thể đã phình lên rất lớn dù I/O event loop vẫn phản hồi nhanh các sự kiện socket.

Đây chỉ là phép tính minh họa, không phải benchmark hay một cam kết throughput. Nếu worker pool/queue không có giới hạn phù hợp, hệ thống có thể chuyển từ “nghẽn event loop” sang “đợi worker, tốn memory và timeout diện rộng”.

## 6. Giải pháp 2: dùng API bất đồng bộ thật và hoàn tất qua callback

Nếu driver database, HTTP client hay RPC client **thật sự hỗ trợ non-blocking** và phù hợp với kiến trúc, handler có thể khởi tạo yêu cầu rồi trả quyền điều khiển ngay. Khi có kết quả, một callback gửi phản hồi.

Ví dụ khung ý tưởng (`service.fetchAsync()` và `Response` là API giả định của ứng dụng):

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    // Trả về CompletionStage ngay, không chờ ở thread này.
    CompletionStage<Response> stage = service.fetchAsync(request);

    stage.whenComplete((response, error) -> {
        // Chạy xử lý kết quả nhẹ trên executor của handler.
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                ctx.writeAndFlush("ERROR\n");
            } else {
                ctx.writeAndFlush(encode(response) + "\n");
            }
        });
    });
}
~~~

Đoạn trên là pseudocode Java nằm trong một `SimpleChannelInboundHandler<String>`, cần thêm import, service và encoder thực tế trước khi biên dịch. Cách viết bảo đảm phần callback cập nhật channel được đưa về executor của handler. **Nó chỉ thực sự hiệu quả nếu `fetchAsync()` không lén thực hiện I/O blocking ngay trên thread gọi** và `encode()` đủ nhẹ.

So sánh:

~~~text
Cách chặn:
I/O EventLoop -> gửi request -> CHỜ kết quả -> ghi phản hồi
                                ^ giữ event loop

Cách async thật:
I/O EventLoop -> gửi request -> trả quyền cho event loop
                     |
                 hoàn tất sau
                     |
                callback -> ghi phản hồi
~~~

**Không nên nhầm API trả về `CompletableFuture` với việc không tốn thread:** `CompletableFuture.supplyAsync(() -> blockingCall(), executor)` vẫn chạy lời gọi chặn trên worker thread. Cách ấy có thể giúp offload nhưng vẫn cần giới hạn worker và hàng đợi. Ngược lại, các client non-blocking thật có thể quản lý I/O mà không giữ một thread ngủ cho mỗi request đang chờ.

## 7. Backpressure: vì sao offload mà không giới hạn vẫn có thể sập?

Một kiến trúc khỏe phải giới hạn **đầu việc đang thực thi** và **đầu việc đang chờ**, ngoài việc giữ I/O EventLoop thông suốt.

Các khái niệm thường gặp:

| Loại áp lực | Dấu hiệu | Cách xử lý ở tầng phù hợp |
| --- | --- | --- |
| **Inbound quá nhanh** | Request đến nhanh hơn tốc độ xử lý | Giới hạn in-flight theo channel/toàn server; cân nhắc ngừng đọc, từ chối/throttle theo giao thức |
| **Worker bão hòa** | Active thread và queue tăng; thời gian chờ lâu | Executor có công suất và queue được kiểm soát; timeout, reject, load shedding |
| **Outbound chậm** | Buffer gửi tăng, `Channel.isWritable() == false` | Watermark, hoãn/bớt tạo message, phản ứng với `channelWritabilityChanged()` |
| **Dịch vụ phụ thuộc chậm** | JDBC pool cạn, API ngoài timeout | Timeout rõ ràng, circuit breaker/bulkhead khi phù hợp; giới hạn concurrency |
| **CPU-bound** | CPU core bão hòa dù I/O ít chặn | Hạn chế kích thước công việc, tối ưu thuật toán, tách executor có kiểm soát |

### Inbound và outbound là hai vấn đề khác nhau

Trong Netty:

- `Channel.isWritable()` và các **write-buffer watermarks** phản ánh áp lực trên **hàng đợi ghi outbound** của channel. Chúng **không trực tiếp đo** độ dài hàng đợi xử lý JDBC/worker.
- `ChannelConfig.setAutoRead(false)` có thể tạm dừng việc Netty tự đọc tiếp từ transport trên một channel. Khi ứng dụng sẵn sàng, có thể bật lại `setAutoRead(true)` hoặc chủ động `read()` theo chiến lược phù hợp.
- Tắt `autoRead` **không hủy** các message đã được decode, callback đang chạy hay tác vụ đã xếp vào queue. Nếu một lần đọc chứa nhiều frame, các frame đó vẫn có thể tiếp tục được giao đến pipeline. Muốn giới hạn chính xác số request đồng thời cần thêm bộ đếm in-flight/hàng chờ theo channel.

Ví dụ, nếu cho phép tối đa một request nghiệp vụ đang xử lý trên mỗi kết nối, cần quản lý trạng thái/buffer những frame đã đến và quyết định đọc lại sau khi xử lý xong. Không nên chỉ bật/tắt `autoRead` rồi giả định điều đó tự bảo đảm đúng một request trên mỗi channel.

### Một cơ chế giới hạn công việc rõ ràng

Nếu cần offload thủ công, có thể dùng một `ThreadPoolExecutor` với queue hữu hạn và chính sách từ chối khi đầy. Ví dụ Java minh họa:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    8,                          // corePoolSize
    8,                          // maximumPoolSize
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Khi gọi `businessPool.execute(task)`, cần xử lý `RejectedExecutionException`; **không** để chính sách mặc định buộc event loop chạy `task` dài khi pool đầy (ví dụ dùng `CallerRunsPolicy` một cách thiếu cân nhắc). Cũng cần đóng pool đúng vòng đời server.

Số worker, giới hạn queue và timeout phải được đo với workload thật. Một hàng đợi có dung lượng cố định giúp kiểm soát tài nguyên nhưng không tự giải quyết vấn đề khi yêu cầu đã vượt năng lực xử lý: hệ thống phải có chính sách báo bận, giảm tải hoặc chờ có kiểm soát.

## 8. Các bẫy khi chuyển công việc sang thread khác

### 8.1. Quản lý ByteBuf và reference counting

Một `ByteBuf` inbound có thể được Netty quản lý theo **reference counting**. Nếu handler nhận `ByteBuf` rồi giao buffer cho worker xử lý sau khi callback kết thúc, cần đảm bảo buffer còn sống đủ lâu.

Ví dụ minh họa ý tưởng với `SimpleChannelInboundHandler<ByteBuf>`:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf incoming) {
    // SimpleChannelInboundHandler mặc định auto-release incoming
    // sau khi callback này kết thúc.
    ByteBuf retained = incoming.retainedDuplicate();

    try {
        workerPool.execute(() -> {
            try {
                // Đọc retained trên worker; không đồng thời sửa nó
                // từ thread khác.
                process(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException e) {
        retained.release();
        ctx.close(); // Ví dụ chính sách quá tải; giao thức thật tùy thiết kế.
    }
}
~~~

Đoạn trên là khung code, `workerPool` và `process()` do ứng dụng định nghĩa. `retainedDuplicate()` chia sẻ vùng lưu trữ, nên **không an toàn nếu có luồng khác đồng thời thay đổi vùng dữ liệu đó mà không phối hợp**. Với dữ liệu nhỏ, sao chép sang đối tượng bất biến (ví dụ `byte[]`) đôi khi dễ kiểm soát ownership hơn.

Nếu pipeline đã decode thành `String` bất biến, như ví dụ server phía trên, việc chuyển dữ liệu sang worker đơn giản hơn vì không phải chuyển quyền sở hữu `ByteBuf`.

### 8.2. Thứ tự phản hồi giữa các request

TCP giữ thứ tự **byte** trên một chiều truyền, nhưng không bắt các tác vụ nghiệp vụ hoàn tất theo cùng thứ tự nhận:

~~~text
Request #1 -> gọi DB chậm 400 ms
Request #2 -> đọc cache 5 ms

Nếu xử lý song song:
Response #2 có thể được viết trước Response #1.
~~~

Nếu giao thức ứng dụng yêu cầu phản hồi theo đúng thứ tự, cần xếp hàng hoặc đánh số và tái sắp xếp kết quả, hoặc chỉ cho phép một request in-flight theo channel. Với request ID/correlation ID, protocol có thể cho phép xử lý và phản hồi không theo thứ tự. Đây là quyết định của **giao thức ứng dụng**, không thể dựa vào TCP để “tự sắp” theo thời điểm request đến.

### 8.3. Kết nối đóng trước khi worker hoàn tất

Khi callback từ executor chạy sau, `Channel` có thể đã đóng hoặc timeout. Không nên mặc định client vẫn còn đó. Kiểm tra `channel.isActive()` ở điểm phù hợp, xử lý hủy hoặc bỏ kết quả quá hạn, và bảo đảm giải phóng buffer/request state.

### 8.4. Dễ tạo deadlock bằng get(), join(), sync(), await()

Không chờ đồng bộ một kết quả đòi hỏi chính thread event loop hiện tại phải chạy callback để hoàn tất. Ví dụ:

~~~java
// Không làm trong handler trên EventLoop:
ChannelFuture future = ctx.writeAndFlush(response);
future.sync(); // Có thể dẫn tới BlockingOperationException hoặc kẹt luồng.
~~~

Thay bằng listener:

~~~java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        // Ghi nhận lỗi / áp dụng chính sách đóng kết nối nếu cần.
        future.cause().printStackTrace();
    }
});
~~~

Trong ví dụ, `response` là outbound message hợp lệ theo pipeline. Listener không được thực hiện việc blocking kéo dài. Việc hoàn tất future phản ánh thao tác ở tầng Netty/transport, không phải xác nhận nghiệp vụ của peer.

### 8.5. Không chuyển toàn bộ pipeline sang executor chặn một cách tùy tiện

Bộ decoder nhẹ thường để trên event loop; nếu có codec đắt CPU hoặc xử lý phức tạp thì cần đo và quyết định. Việc offload quá rộng có thể tăng context switching, độ trễ xếp hàng, tranh chấp thread và phức tạp về ownership. Ưu tiên xác định **phần việc thực sự gây chậm** và tách nó ở ranh giới rõ ràng.

## 9. Quan sát và kiểm chứng vấn đề trong thực tế

Khi server có throughput thấp hoặc p95/p99 latency tăng, chỉ nhìn CPU hoặc số connection là chưa đủ. Nên kết hợp các tín hiệu:

1. **Event loop delay:** đo độ trễ giữa thời điểm task được lên lịch và thời điểm thực sự được chạy. Nếu tăng mạnh, có thể có handler hoặc task chiếm event loop.
2. **Thread dump / stack trace:** kiểm tra thread event loop có đang ở JDBC, HTTP blocking, `Thread.sleep()`, `LockSupport.park()` hay logic CPU kéo dài không.
3. **Thời gian xử lý theo handler:** ghi nhận latency của decoder và business handler, phân biệt thời gian chạy với thời gian đợi queue.
4. **Worker pool:** theo dõi active count, queue length, số tác vụ bị từ chối và thời gian chờ xử lý.
5. **Kết nối và backpressure:** số channel active, pending outbound bytes, trạng thái `isWritable()`, socket/transport error và số request in-flight.
6. **Dịch vụ phụ thuộc:** độ trễ DB, connection pool wait, timeout HTTP/RPC, tỉ lệ retry và mã lỗi.
7. **Tải thực tế:** kiểm tra bằng nhiều kết nối đồng thời, có client chậm, request dài, request ngắn xen kẽ và các tình huống quá tải.

Một bài test hữu ích cho hệ thống multi-connection là: gửi request “chậm” từ client A và request “nhanh” từ client B cùng dùng một EventLoop. Nếu handler A chạy blocking trên event loop, B có thể bị trễ dù không chờ cùng dữ liệu nghiệp vụ. Sau khi offload và giới hạn queue hợp lý, sự ảnh hưởng giữa hai kết nối phải được giảm rõ rệt.

**`EmbeddedChannel`** rất phù hợp để kiểm thử handler/codec, đặc biệt là frame decoder, xử lý lỗi và ownership của `ByteBuf`. Tuy nhiên, nó **không phải** mô phỏng đầy đủ hiệu năng của NIO event loop, socket thực, thread scheduling hay nghẽn mạng. Để chứng minh cải thiện latency giữa nhiều kết nối phải có kiểm thử tích hợp hoặc load test phù hợp.

## 10. Chọn chiến lược theo loại công việc

| Công việc | Hướng xử lý khởi đầu hợp lý | Lưu ý |
| --- | --- | --- |
| Parse frame nhỏ, kiểm tra header đơn giản | Làm nhanh trên I/O EventLoop | Đặt giới hạn độ dài frame, tránh cấp phát lớn |
| JDBC đồng bộ, SDK chỉ có blocking API | Offload sang worker pool có giới hạn | Giới hạn queue/concurrency, timeout và theo dõi rejection |
| HTTP/RPC có API non-blocking thật | Dùng completion callback/async composition | Không gọi `join()` trong handler; kiểm soát in-flight |
| Tác vụ tính toán CPU nặng | Dùng executor riêng cho CPU khi cần | Công suất theo CPU, tránh làm nghẽn cả worker I/O |
| Đọc/ghi file hoặc ghi log có khả năng blocking | Tách khỏi event loop hoặc dùng hạ tầng phù hợp | Log chậm vẫn có thể làm nghẽn callback |
| Phản hồi cho client rất chậm | Kiểm soát outbound buffer và `isWritable()` | Không chỉ thêm worker thread |
| Hệ thống có lượng request biến động mạnh | Admission control, quota, timeout, backpressure | Tải vượt công suất phải được xử lý có giới hạn |

Một nguyên tắc thực dụng: **giữ I/O EventLoop dành cho việc phản ứng nhanh với I/O; đưa đoạn blocking sang nơi có công suất và giới hạn rõ ràng; nếu có API non-blocking thật thì dùng đúng cách.**

## 11. Bài tập suy luận

**Tình huống:** Gateway TCP Netty có 4 I/O event loop, 12.000 kết nối và một handler gọi JDBC đồng bộ. Khi database bắt đầu trả kết quả sau 800 ms, ngay cả các kết nối chỉ gửi `PING` cũng tăng latency đáng kể.

- **Câu 1. Vì sao `PING` chậm?** Các channel có thể chia sẻ event loop, trong khi handler JDBC đang chặn thread điều phối I/O. Latency của request không liên quan có thể bị ảnh hưởng.
- **Câu 2. Tăng số event loop có chắc giải quyết dứt điểm không?** Không. Nó có thể phân tán tải nhưng không loại bỏ lời gọi chặn và còn tăng overhead. Với nhiều request blocking, những event loop mới cũng có thể bị chiếm.
- **Câu 3. Chuyển JDBC sang `DefaultEventExecutorGroup` có lợi gì?** Giải phóng thread I/O khỏi thời gian chờ DB, giúp các channel được điều phối tốt hơn. Tuy nhiên, phải kiểm soát số worker, queue và connection pool.
- **Câu 4. Khi worker queue tăng không ngừng, cần làm gì?** Giới hạn tải được nhận, áp dụng timeout và cơ chế từ chối/giảm tải, điều chỉnh công suất dựa trên đo đạc, đồng thời xử lý nguyên nhân database chậm.
- **Câu 5. Nếu thay bằng async DB client, có thể bỏ mọi giới hạn?** Không. Request in-flight và hàng đợi bên DB/client vẫn có thể bùng nổ; cần giới hạn concurrency, timeout, backpressure và tài nguyên.
- **Câu 6. Có nên dùng `EmbeddedChannel` để xác nhận p99 dưới tải 12.000 socket?** Không đủ. `EmbeddedChannel` dùng cho logic pipeline; cần load/integration test có socket thực và đo event loop delay cùng tail latency.

**Ghi nhớ:** Netty giúp **I/O không phải giữ một thread chờ socket**, nhưng nó **không thể bảo vệ event loop nếu code nghiệp vụ chạy trên đó tự chặn hoặc chiếm CPU quá lâu**. Chất lượng hệ thống phụ thuộc đồng thời vào phân công executor, giới hạn hàng đợi, quản lý `ByteBuf`, backpressure, xử lý timeout và cách kiểm thử dưới tải.
