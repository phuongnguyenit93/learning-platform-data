# Thực hiện graceful shutdown trong lúc có request

Một Netty server có thể nhận tín hiệu dừng trong khi vẫn đang xử lý request. Nếu đóng toàn bộ `Channel` và `EventLoopGroup` ngay lập tức, response đang ghi dở có thể bị mất, tác vụ bất đồng bộ có thể bị bỏ lại và client chỉ nhìn thấy timeout hoặc lỗi kết nối. Graceful shutdown giải quyết tình huống này bằng cách ngừng nhận công việc mới, cho công việc đã nhận một khoảng thời gian hoàn tất, rồi mới đóng các kết nối và tài nguyên của Netty.

Bài học này tập trung vào vòng đời của một Netty server TCP. Các nguyên tắc cũng áp dụng cho client và transport khác, nhưng mỗi giao thức có cách dừng luồng riêng. Ví dụ dùng API Netty 4.x và Java; các lớp `Request`, `Response`, `RequestService` và `Readiness` là kiểu miền ứng dụng minh họa.

Sau bài học, bạn có thể:

- Phân biệt dừng nhận kết nối, dừng nhận request và đóng tài nguyên.
- Theo dõi request đang chạy và xác định thời điểm một request thực sự hoàn tất.
- Thiết kế một cổng nhận request có thể chuyển sang trạng thái draining mà không tạo race condition.
- Phối hợp `Channel`, `ChannelGroup` và `EventLoopGroup` theo một deadline hữu hạn.
- Xử lý request trên kết nối keep-alive, tác vụ bất đồng bộ và các kết nối dài hạn.
- Kiểm thử quá trình drain bằng unit test, `EmbeddedChannel` và kiểm thử TCP tích hợp.

## 1. Tình huống cần giải quyết

Giả sử một server đang xử lý ba request:

| Request | Trạng thái khi nhận tín hiệu dừng | Điều cần bảo đảm |
|---|---|---|
| A | Đang truy vấn cơ sở dữ liệu | Chờ kết quả trong giới hạn thời gian, sau đó ghi response |
| B | Đã xử lý xong, đang ghi response | Chờ thao tác ghi hoàn tất hoặc thất bại |
| C | Client vừa gửi đến sau thời điểm bắt đầu dừng | Không đưa vào xử lý mới; trả lỗi phù hợp hoặc đóng kết nối |

Đóng server socket chỉ ngăn các kết nối TCP mới được chấp nhận. Những kết nối con đã được chấp nhận vẫn có thể tồn tại và tiếp tục gửi dữ liệu. Với HTTP keep-alive, một kết nối cũ thậm chí có thể gửi request mới sau khi listener đã đóng. Vì vậy, graceful shutdown phải quản lý cả hai cổng: cổng nhận kết nối và cổng nhận công việc ở tầng ứng dụng.

Một quy trình dừng cần trả lời rõ bốn câu hỏi:

1. Từ thời điểm nào server không nhận request mới?
2. Những request nào được xem là đã nhận và phải được drain?
3. Khi nào request được tính là hoàn tất: khi xử lý nghiệp vụ xong, khi response được ghi, hay khi client xác nhận đã nhận?
4. Khi hết thời gian chờ, server hủy tác vụ, đóng kết nối hay chấp nhận bỏ response?

Nếu không xác định các điểm này trước, tên gọi “graceful” không bảo đảm hành vi dừng thực sự an toàn.

## 2. Ba kiểu dừng khác nhau

**Immediate shutdown** đóng kết nối và executor ngay. Cách này phù hợp với một tiến trình đã hỏng hoặc một tình huống cần dừng khẩn cấp, nhưng không bảo đảm request đang chạy hoàn tất.

**Graceful shutdown** ngừng nhận việc mới, chờ việc đã nhận hoàn tất trong một khoảng thời gian hữu hạn, rồi đóng các tài nguyên còn lại. Nếu deadline hết, phần còn lại được xử lý theo chính sách cưỡng bức đã định nghĩa.

**Process termination** là việc hệ điều hành hoặc bộ điều phối kết thúc tiến trình. Đây là giới hạn cuối cùng, không phải cơ chế drain của Netty. Ứng dụng phải hoàn thành phần cleanup trước thời điểm bộ điều phối gửi tín hiệu kết thúc cưỡng bức.

| Cách dừng | Request đang chạy | Kết nối mới | Thời gian chờ |
|---|---|---|---|
| Immediate | Có thể bị ngắt | Bị từ chối khi listener đóng | Không hoặc rất ngắn |
| Graceful | Được chờ trong giới hạn | Bị từ chối ở tầng listener và ứng dụng | Có deadline |
| Process bị kill | Không còn bảo đảm | Không nhận được | Do hệ điều hành/bộ điều phối quyết định |

Graceful không có nghĩa là chờ vô hạn. Một request bị treo, một client đọc quá chậm hoặc một dịch vụ phụ trợ không phản hồi đều có thể giữ server ở trạng thái dừng mãi mãi nếu không có deadline.

## 3. Những tài nguyên Netty cần phối hợp

Một server TCP thường có các thành phần sau:

| Thành phần | Vai trò | Hành động khi dừng |
|---|---|---|
| `ServerChannel` | Socket lắng nghe kết nối mới | Đóng để ngừng accept |
| Child `Channel` | Kết nối của từng client | Cho request đang chạy hoàn tất, sau đó đóng |
| `ChannelPipeline` | Decoder, handler, encoder và TLS handler | Tiếp tục phục vụ response cuối; không tháo handler quá sớm |
| `EventLoopGroup` boss | Nhận và đăng ký kết nối | Dừng sau khi listener đã đóng |
| `EventLoopGroup` worker | I/O và callback của child channel | Dừng sau khi công việc và thao tác ghi đã kết thúc |
| Executor/tác vụ ngoài Netty | Truy vấn DB, RPC, CPU task | Drain hoặc hủy theo deadline riêng |
| Bộ đếm request đang chạy | Thể hiện lượng công việc còn lại | Chỉ về 0 khi mọi lease đã được giải phóng |

`EventLoopGroup.shutdownGracefully(...)` quản lý vòng đời executor của Netty. Nó không thay thế chính sách nghiệp vụ để biết request nào còn chạy, và cũng không tự định nghĩa cách trả lời request đến trên kết nối cũ. Hãy đóng listener, quản lý child channel và drain tác vụ ứng dụng trước khi kết thúc event loop.

## 4. Xác định ranh giới của một request đang chạy

Một request có thể đi qua nhiều giai đoạn:

```text
ByteBuf vào
   |
   v
Decode -> xác thực -> xử lý nghiệp vụ -> gọi dịch vụ phụ trợ
                                      |
                                      v
                               tạo response
                                      |
                                      v
                           writeAndFlush(response)
                                      |
                                      v
                             ChannelFuture hoàn tất
```

Nếu bộ đếm chỉ giảm sau khi xử lý nghiệp vụ xong nhưng trước `writeAndFlush`, server có thể thấy số request bằng 0 rồi đóng channel khi response chưa được gửi. Với một server request/response thông thường, điểm kết thúc hợp lý là khi:

- Công việc nghiệp vụ đã hoàn tất hoặc đã thất bại theo một kết quả xác định.
- Response cuối đã được gửi vào pipeline và thao tác ghi đã hoàn tất thành công hoặc thất bại.
- Tài nguyên gắn với request, chẳng hạn `ByteBuf` được retain hoặc permit, đã được giải phóng.

`ChannelFuture` hoàn tất cho biết thao tác ghi của Netty đã hoàn tất ở phía local. Nó không chứng minh client đã đọc hoặc xử lý response. TCP không cung cấp xác nhận ở tầng ứng dụng cho ý nghĩa đó. Nếu nghiệp vụ cần xác nhận xử lý cuối cùng, giao thức phải có ACK hoặc cơ chế xác nhận riêng.

Một request có thể kích hoạt công việc nền tiếp tục chạy sau khi response đã trả. Khi đó hãy định nghĩa hai bộ đếm khác nhau: request/response đang mở và tác vụ nền còn ảnh hưởng đến tính nhất quán. Không dùng một bộ đếm chung với ngữ nghĩa mơ hồ.

## 5. Trình tự graceful shutdown

Một trình tự thực tế cho server TCP có thể gồm các bước sau:

1. Nhận tín hiệu dừng và chuyển trạng thái lifecycle sang `DRAINING` đúng một lần.
2. Đánh dấu instance không còn sẵn sàng nhận traffic trong readiness check hoặc service discovery.
3. Đóng cổng nhận request mới ở tầng ứng dụng. Request đã được cấp quyền trước thời điểm chuyển trạng thái tiếp tục chạy.
4. Đóng `ServerChannel` để ngừng accept kết nối TCP mới.
5. Chờ bộ đếm in-flight về 0 trong thời gian drain đã cấu hình.
6. Khi drain hoàn tất, đóng các child channel còn mở, bao gồm kết nối keep-alive không còn request.
7. Khi deadline hết, hủy công việc còn có thể hủy, đóng các child channel còn lại và ghi nhận số request bị buộc dừng.
8. Gọi `shutdownGracefully` cho worker và boss group, rồi chờ các future hoàn tất trên thread quản lý lifecycle.
9. Đóng executor, pool và client phụ trợ của ứng dụng theo thứ tự phụ thuộc của chúng.

Điểm quan trọng là bước 3 và việc tăng bộ đếm phải được đồng bộ. Nếu chỉ dùng một `AtomicBoolean` để kiểm tra `draining` rồi tăng một `AtomicInteger`, có thể xảy ra race: handler đọc thấy `false`, thread shutdown chuyển sang `true` và thấy bộ đếm bằng 0, sau đó handler mới tăng bộ đếm. Server đã bắt đầu đóng dù request vừa được nhận.

## 6. Cổng nhận request có đồng bộ

Một `DrainGate` nhỏ có thể dùng cùng một khóa để kiểm tra trạng thái và tăng bộ đếm trong một thao tác nguyên tử. Khi bắt đầu drain, cùng khóa đó được dùng để đóng cổng. Nhờ vậy, request chỉ có hai khả năng: được cấp lease trước khi cổng đóng, hoặc bị từ chối sau khi cổng đóng.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DrainGate {
    private final Object lock = new Object();
    private final CompletableFuture<Void> drained = new CompletableFuture<>();
    private boolean accepting = true;
    private int inFlight;

    public Lease tryAcquire() {
        synchronized (lock) {
            if (!accepting) {
                return null;
            }
            inFlight++;
            return new Lease(this);
        }
    }

    public CompletableFuture<Void> beginDrain() {
        boolean completeNow;
        synchronized (lock) {
            accepting = false;
            completeNow = inFlight == 0;
        }
        if (completeNow) {
            drained.complete(null);
        }
        return drained;
    }

    private void releaseOne() {
        boolean completeNow;
        synchronized (lock) {
            if (inFlight <= 0) {
                throw new IllegalStateException("inFlight underflow");
            }
            inFlight--;
            completeNow = !accepting && inFlight == 0;
        }
        if (completeNow) {
            drained.complete(null);
        }
    }

    public int inFlightCount() {
        synchronized (lock) {
            return inFlight;
        }
    }

    public static final class Lease implements AutoCloseable {
        private final DrainGate owner;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(DrainGate owner) {
            this.owner = owner;
        }

        @Override
        public void close() {
            if (released.compareAndSet(false, true)) {
                owner.releaseOne();
            }
        }
    }
}
```

`Lease` giúp mỗi request giải phóng đúng một lần. Nhiều nhánh callback có thể cùng cố gắng kết thúc request; `AtomicBoolean` bảo đảm chỉ một nhánh giảm bộ đếm. `beginDrain()` có thể được gọi nhiều lần và luôn trả về cùng một future. Khi cổng đã đóng, `tryAcquire()` không cấp lease mới.

Khóa chỉ bảo vệ vài phép toán bộ nhớ. Không gọi I/O, chờ future, truy vấn cơ sở dữ liệu hoặc chạy callback của người dùng bên trong `synchronized`. Việc hoàn tất `CompletableFuture` cũng được thực hiện sau khi nhả khóa để callback không chạy trong vùng tới hạn.

Trong hệ thống có tải cao, có thể thay cấu trúc đồng bộ bằng một state machine hoặc primitive chuyên dụng. Điều kiện bắt buộc vẫn là kiểm tra trạng thái và ghi nhận in-flight phải có một điểm tuyến tính hóa rõ ràng.

## 7. Dùng lease trong handler

Handler phải lấy lease trước khi khởi chạy công việc nghiệp vụ. Nếu không lấy được lease, handler trả kết quả từ chối phù hợp với giao thức và không gọi service.

Ví dụ dưới đây dùng `SimpleChannelInboundHandler`, một `RequestService` trả về `CompletionStage<Response>` và response được tính là hoàn tất sau khi future ghi kết thúc:

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;

public final class RequestHandler extends SimpleChannelInboundHandler<Request> {
    private final DrainGate gate;
    private final RequestService service;

    public RequestHandler(DrainGate gate, RequestService service) {
        this.gate = gate;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Request request) {
        DrainGate.Lease lease = gate.tryAcquire();
        if (lease == null) {
            ctx.writeAndFlush(Responses.unavailable())
               .addListener(future -> ctx.close());
            return;
        }

        final CompletionStage<Response> work;
        try {
            work = service.handle(request);
        } catch (RuntimeException cause) {
            writeAndRelease(ctx, Responses.internalError(), lease);
            return;
        }

        if (work == null) {
            writeAndRelease(ctx, Responses.internalError(), lease);
            return;
        }

        try {
            work.whenComplete((response, error) -> {
                Runnable finishOnEventLoop = () -> {
                    Response reply = error == null && response != null
                        ? response
                        : Responses.internalError();
                    writeAndRelease(ctx, reply, lease);
                };

                if (ctx.executor().inEventLoop()) {
                    finishOnEventLoop.run();
                } else {
                    try {
                        ctx.executor().execute(finishOnEventLoop);
                    } catch (RejectedExecutionException rejected) {
                        // EventLoop đã ngừng nhận task; không giữ lease vô hạn.
                        lease.close();
                    }
                }
            });
        } catch (RuntimeException callbackRegistrationFailure) {
            lease.close();
            ctx.close();
        }
    }

    private static void writeAndRelease(
            ChannelHandlerContext ctx,
            Response response,
            DrainGate.Lease lease) {
        try {
            ChannelFuture write = ctx.writeAndFlush(response);
            write.addListener(future -> {
                lease.close();
                if (!future.isSuccess()) {
                    ctx.close();
                }
            });
        } catch (RuntimeException writeFailure) {
            lease.close();
            ctx.close();
        }
    }
}
```

Đây là khung minh họa cho luồng hoàn tất; các lớp miền và cách mã hóa response tùy giao thức. Trong ứng dụng thật, hãy xử lý riêng trường hợp `service.handle` trả `null`, lỗi khi đăng ký callback, response không hợp lệ và exception đồng bộ từ thao tác ghi. Mọi đường đi phải giải phóng lease đúng một lần. `ctx.writeAndFlush` bắt đầu outbound traversal từ context hiện tại, vì vậy encoder phải nằm phía trước handler này theo thứ tự pipeline; nếu muốn bắt đầu traversal từ tail, có thể dùng `ctx.channel().writeAndFlush`.

`SimpleChannelInboundHandler` mặc định tự release message sau khi `channelRead0` trả về. Vì vậy, `service.handle(request)` trong ví dụ phải đọc hoặc sao chép dữ liệu cần thiết ngay trong lời gọi và không giữ tham chiếu tới `ByteBuf` đã được auto-release. Nếu công việc bất đồng bộ cần dùng message hoặc buffer gốc, phải `retain()` đúng cách và release sau khi công việc kết thúc. Thường an toàn hơn khi chuyển dữ liệu đã decode sang một object bất biến.

Nếu client đóng kết nối khi service còn chạy, thao tác ghi response sau đó có thể thất bại; listener của `ChannelFuture` vẫn giải phóng lease. Nếu service không bao giờ hoàn tất, lease còn giữ bộ đếm và deadline shutdown sẽ kích hoạt chính sách timeout. Đóng channel đơn thuần không tự hủy một truy vấn DB hoặc RPC đã gửi đi.

## 8. Theo dõi child channel

`ChannelGroup` giúp tập hợp các kết nối đã được chấp nhận và đóng chúng đồng loạt ở cuối quá trình drain. Hãy thêm child channel vào group ngay trong `ChannelInitializer`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup clientChannels =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            clientChannels.add(channel);
            channel.pipeline().addLast(new RequestHandler(gate, service));
        }
    });

Channel serverChannel = bootstrap.bind(port).sync().channel();
```

Đoạn code giả định `bossGroup`, `workerGroup`, `gate`, `service` và `port` đã được khởi tạo. `ChannelGroup` tự loại channel đã đóng khỏi tập hợp. Trong hệ thống cần phân biệt kết nối nội bộ, kết nối quản trị hoặc nhiều listener, hãy dùng group riêng cho từng nhóm để chính sách đóng rõ ràng.

Đóng `ServerChannel` không đóng các child channel đã được chấp nhận. Ngược lại, đóng `clientChannels` trước khi drain xong sẽ ngắt các response đang chạy. Vì vậy, chỉ đóng group sau khi drain hoàn tất hoặc khi deadline buộc phải kết thúc.

## 9. Điều phối shutdown với deadline

Thread nhận tín hiệu dừng nên điều phối lifecycle. Không thực hiện `sync()`, `await()` hoặc `Future.get()` trên EventLoop đang phục vụ request. Chờ trên EventLoop có thể chặn chính callback cần chạy để request hoàn tất, tạo deadlock hoặc làm I/O ngừng tiến triển.

Ví dụ điều phối sau minh họa thứ tự và timeout. `readiness`, `cancelOutstandingWork()` và logger thuộc ứng dụng:

```java
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.group.ChannelGroup;
import io.netty.util.concurrent.Future;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class NettyLifecycle {
    private final Channel serverChannel;
    private final ChannelGroup clientChannels;
    private final EventLoopGroup bossGroup;
    private final EventLoopGroup workerGroup;
    private final DrainGate gate;
    private final Readiness readiness;
    private final AtomicBoolean stopping = new AtomicBoolean();

    public NettyLifecycle(
            Channel serverChannel,
            ChannelGroup clientChannels,
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup,
            DrainGate gate,
            Readiness readiness) {
        this.serverChannel = serverChannel;
        this.clientChannels = clientChannels;
        this.bossGroup = bossGroup;
        this.workerGroup = workerGroup;
        this.gate = gate;
        this.readiness = readiness;
    }

    // Gọi từ lifecycle thread hoặc shutdown-hook thread, không gọi từ EventLoop.
    public void stop(Duration gracePeriod) throws InterruptedException {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        readiness.markNotReady();
        CompletableFuture<Void> drained = gate.beginDrain();

        // Ngừng accept kết nối mới; child channel hiện có vẫn còn hoạt động.
        boolean completed = false;
        try {
            serverChannel.close().sync();
            drained.get(gracePeriod.toMillis(), TimeUnit.MILLISECONDS);
            completed = true;
        } catch (TimeoutException timeout) {
            cancelOutstandingWork();
            logDrainTimeout(gate.inFlightCount());
        } catch (ExecutionException failure) {
            logDrainFailure(failure.getCause());
        } catch (InterruptedException interrupted) {
            cancelOutstandingWork();
            Thread.currentThread().interrupt();
            throw interrupted;
        } finally {
            // Sau drain hoặc deadline, đóng mọi kết nối còn lại.
            clientChannels.close().awaitUninterruptibly();

            Future<?> workerStop =
                workerGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS);
            Future<?> bossStop =
                bossGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS);

            workerStop.syncUninterruptibly();
            bossStop.syncUninterruptibly();
        }

        if (!completed) {
            logForcedShutdown();
        }
    }

    private void cancelOutstandingWork() {
        // Hủy DB/RPC/task nếu API phụ trợ hỗ trợ cancellation.
    }

    private void logDrainTimeout(int remaining) {
        // Ghi metric và log số lease chưa hoàn tất.
    }

    private void logDrainFailure(Throwable cause) {
        // Ghi nhận lỗi của cơ chế drain.
    }

    private void logForcedShutdown() {
        // Ghi nhận shutdown phải đóng cưỡng bức.
    }
}
```

Các phương thức log và hủy tác vụ là điểm tích hợp của ứng dụng, không phải API Netty. Trong code production, cần xử lý `InterruptedException` theo chính sách của ứng dụng: giữ cờ interrupt, vẫn thực hiện cleanup bắt buộc trong `finally`, và không nuốt tín hiệu interrupt. Có thể tách phần đóng group thành một hàm cleanup riêng để kiểm soát lỗi khi một bước đóng thất bại.

`shutdownGracefully(0, 5, TimeUnit.SECONDS)` yêu cầu không chờ quiet period và đặt timeout 5 giây cho việc kết thúc executor. Tham số này không phải thời gian drain request; drain đã được điều khiển riêng bởi `gracePeriod`. Giá trị phù hợp tùy số lượng task cleanup, transport và ngân sách kết thúc tiến trình.

## 10. Chọn deadline và chia ngân sách thời gian

Deadline của ứng dụng phải ngắn hơn thời gian tối đa mà môi trường triển khai cho phép tiến trình kết thúc. Hãy chia ngân sách thay vì dùng một timeout lớn không rõ mục đích:

```text
Thời gian kết thúc tiến trình được cấp
|--------------------------------------------------|
  cập nhật readiness
  |----|
       đóng listener và drain request
       |------------------------------|
                                      đóng channel
                                      |----|
                                           dừng EventLoop và executor
                                           |------|
```

Ví dụ, nếu môi trường cấp 30 giây để kết thúc, ứng dụng có thể dành 1 giây cho readiness propagation, 20 giây cho drain, 2 giây cho đóng kết nối và 3 giây cho executor cleanup, còn lại là khoảng đệm. Đây chỉ là ví dụ; phải đo thời gian thực tế của dịch vụ và cấu hình bộ điều phối tương ứng.

Mỗi request nên có deadline riêng ngắn hơn hoặc bằng deadline drain còn lại. Nếu request có thể chạy 60 giây trong khi server chỉ được phép drain 20 giây, request đó không thể được bảo đảm hoàn tất. Hãy truyền deadline xuống DB/RPC thay vì chỉ chờ ở tầng Netty.

Không dùng vòng lặp polling hoặc `Thread.sleep` trên EventLoop để chờ bộ đếm. `CompletableFuture` ở trên cho phép lifecycle thread chờ một tín hiệu hoàn tất. Nếu cần chờ readiness propagation, dùng scheduler hoặc cơ chế lifecycle bên ngoài EventLoop.

## 11. Xử lý request mới trên kết nối cũ

Đóng listener chỉ ngăn kết nối TCP mới. Với một kết nối keep-alive đã tồn tại, client có thể gửi request tiếp theo trong lúc server đang drain. `DrainGate` phải kiểm tra mọi request ở ranh giới trước khi gọi nghiệp vụ.

Khi không cấp được lease:

- HTTP/1.1 có thể trả `503 Service Unavailable` và `Connection: close`, sau đó đóng channel sau khi response được flush.
- Giao thức TCP tùy biến có thể trả mã `SERVER_DRAINING` nếu protocol hỗ trợ, hoặc đóng kết nối theo quy ước đã công bố.
- Không đưa request mới vào executor hoặc queue nền rồi mới kiểm tra trạng thái; như vậy công việc đã lọt qua cổng drain.

Nếu pipeline có nhiều handler, hãy đặt kiểm tra tại một vị trí bảo đảm mọi đường đi request đều đi qua. Decoder có thể tiếp tục đọc byte trong lúc drain; điều cần chặn là việc tạo công việc nghiệp vụ mới. Có thể giảm `AUTO_READ` hoặc đóng kết nối sớm, nhưng vẫn giữ gate vì dữ liệu đã nằm trong buffer hoặc đã được decode có thể tiếp tục đi qua pipeline.

Với HTTP pipelining, nhiều request có thể đã được decode từ một lần đọc socket. Gate phải áp dụng riêng cho từng request. Với HTTP/2, đơn vị cần drain là stream; đóng một TCP channel sẽ kết thúc tất cả stream trên kết nối đó.

## 12. HTTP/1.1 keep-alive

HTTP/1.1 thường tái sử dụng một kết nối cho nhiều request. Trong trạng thái draining, server nên:

1. Từ chối request chưa được cấp lease.
2. Với response cuối cùng của request đang chạy, gửi `Connection: close` nếu protocol handler cho phép cấu hình header đó.
3. Đóng channel sau khi response đã flush.
4. Khi hết deadline, đóng các kết nối còn lại.

Không đóng socket ngay khi nhận request cuối nếu response chưa được ghi. Nếu handler tự quản lý `HttpRequest` và `FullHttpResponse`, phải tuân thủ ownership của `ByteBuf` và giải phóng message đúng quy tắc. Dùng `ChannelFutureListener.CLOSE` chỉ sau thao tác ghi response cuối, không gắn listener đóng vào một write trung gian.

## 13. HTTP/2 và giao thức multiplex

HTTP/2 có nhiều stream độc lập trên một TCP connection. Một stream có thể đang chạy trong khi stream khác vừa được mở. Đóng child channel sẽ ngắt toàn bộ stream, kể cả stream đang hoàn tất response.

Một server HTTP/2 cần phối hợp ở cấp connection và cấp stream:

- Ngừng nhận stream mới theo quy tắc protocol, thường thông qua GOAWAY.
- Theo dõi stream đang hoạt động và cho các stream đã được chấp nhận hoàn tất.
- Xử lý stream mới hoặc stream ID không được server tiếp nhận theo quy tắc HTTP/2.
- Sau khi các stream đã drain hoặc deadline hết, đóng connection.

GOAWAY có semantics riêng về last-stream-id và error code. Hãy dùng API của HTTP/2 codec/handler đang cấu hình trong pipeline và kiểm tra phiên bản Netty cụ thể. `DrainGate` ở tầng request vẫn hữu ích, nhưng một bộ đếm connection đơn lẻ không thể thay thế quản lý vòng đời stream.

## 14. WebSocket và kết nối dài hạn

WebSocket, tunnel TCP và các protocol streaming có thể giữ channel mở hàng giờ. Không thể giả định một request/response ngắn sẽ tự hoàn tất. Hãy định nghĩa chính sách cho phiên đang hoạt động:

- Phát tín hiệu server đang dừng ở tầng ứng dụng.
- Ngừng nhận lệnh hoặc stream mới.
- Cho phép client hoàn tất giao dịch đang chạy hoặc gửi close handshake.
- Đặt deadline cho thời gian chờ client phản hồi.
- Đến deadline, gửi close frame nếu còn khả năng và đóng channel.

Với WebSocket, close code `1001` thường biểu thị endpoint đang rời đi. Tuy nhiên, ứng dụng phải thống nhất cách client reconnect, resume hoặc khôi phục subscription. Nếu dữ liệu stream không thể phát lại, cần có offset/cursor hoặc cơ chế xác nhận để tránh mất dữ liệu.

## 15. UDP và datagram channel

UDP không có bước accept child connection như TCP. Server thường dùng một `DatagramChannel` duy nhất để nhận datagram. Khi dừng, đóng channel sẽ ngừng nhận datagram mới ở socket, nhưng các datagram đã được đưa vào pipeline hoặc tác vụ xử lý bất đồng bộ vẫn cần được tính đến.

Với UDP, hãy xác định:

- Có cần xử lý hết datagram đã nhận hay được phép bỏ khi dừng?
- Tác vụ xử lý đã được gửi sang executor nào và có giới hạn queue không?
- Response datagram đang chờ ghi có được tính vào drain không?
- Client có retry, sequence number hoặc cơ chế phát hiện mất gói không?

Không dùng `ChannelGroup` như thể UDP có child channel theo từng client. Hãy quản lý datagram channel và bộ đếm công việc ở tầng ứng dụng.

## 16. TLS và quá trình đóng kết nối

Nếu pipeline có `SslHandler`, đóng channel qua pipeline cho phép handler TLS tham gia quá trình đóng và phát TLS `close_notify` khi phù hợp. Tránh thao tác trực tiếp lên socket bên dưới pipeline khiến bước đóng TLS bị bỏ qua.

Một số lưu ý:

- Response cuối phải được ghi qua pipeline để được mã hóa trước khi transport đóng.
- Không tháo `SslHandler` khi còn outbound data hoặc handshake/close operation đang chờ.
- Đặt timeout cho TLS close handshake; peer có thể không phản hồi.
- Đóng cưỡng bức khi hết deadline và ghi nhận số kết nối TLS không hoàn tất handshake đóng.

Đừng nhầm việc `ChannelFuture` của response hoàn tất với việc peer đã xác nhận ở tầng TLS hoặc ứng dụng. Nó chỉ cho biết thao tác ghi local đã hoàn tất theo semantics của Netty.

## 17. ByteBuf và tài nguyên gắn với request

Trong lúc drain, request có thể nằm trong queue hoặc callback bất đồng bộ lâu hơn bình thường. Điều này làm lỗi ownership dễ xuất hiện hơn.

- Nếu giữ `ByteBuf` sau khi handler trả về, phải `retain()` trước khi chuyển quyền và `release()` đúng một lần khi xong.
- Nếu dùng `SimpleChannelInboundHandler`, nhớ rằng message thường được auto-release sau `channelRead0`.
- Không giữ `ByteBuf` trong một collection toàn cục mà không có chính sách dọn khi timeout.
- Khi hủy request, giải phóng buffer và permit ngay cả khi callback thành công không còn chạy.
- Không release response sau khi đã chuyển quyền sở hữu cho pipeline, trừ khi API cụ thể yêu cầu.

Lease của `DrainGate` và reference count của `ByteBuf` là hai loại tài nguyên độc lập. Giải phóng lease không tự release buffer; release buffer cũng không tự giảm in-flight counter. Mỗi loại cần một chủ sở hữu và một đường cleanup rõ ràng.

## 18. Hủy tác vụ phụ trợ khi hết deadline

Không phải tác vụ nào cũng có thể hủy. Một `CompletableFuture.cancel(true)` không bảo đảm thư viện DB hoặc RPC thực sự dừng I/O. Hãy kiểm tra semantics của API phụ trợ và truyền cancellation/deadline tới đúng tầng.

Một chính sách có thể là:

| Tác vụ | Khi hết deadline |
|---|---|
| DB query có API cancel | Gửi cancel, đóng/thu hồi statement theo driver |
| HTTP/RPC client có timeout | Hủy request và đóng response body còn mở |
| CPU task trong executor riêng | Đánh dấu cancellation, kiểm tra giữa các bước |
| Tác vụ không thể hủy an toàn | Ngừng chờ response, ghi nhận trạng thái và để cơ chế phục hồi xử lý |
| Ghi dữ liệu có side effect | Dùng idempotency key hoặc transaction để tránh thực hiện lặp khi client retry |

Không đánh dấu request đã drain chỉ vì đã gửi lệnh cancel. Hãy xác định lúc tài nguyên phụ trợ thực sự được thu hồi hoặc lúc ứng dụng đã chuyển giao trách nhiệm cho một cơ chế khác.

## 19. Tín hiệu dừng lặp lại và trạng thái lifecycle

Ứng dụng có thể nhận nhiều tín hiệu dừng: shutdown hook, endpoint quản trị, orchestrator hoặc một lỗi nội bộ. `stop()` cần idempotent. Ví dụ `AtomicBoolean.compareAndSet(false, true)` bảo đảm chỉ một thread điều phối quá trình đóng.

Một state machine đơn giản:

```text
RUNNING
   |
   | stop requested
   v
DRAINING
   |
   +---- in-flight = 0 ------> CLOSING
   |
   +---- deadline expired --> FORCING_CLOSE
                                |
                                v
                              CLOSING
                                |
                                v
                              STOPPED
```

Không cho phép chuyển ngược từ `DRAINING` về `RUNNING` sau khi listener đã đóng. Nếu cần hủy một yêu cầu dừng trước khi đóng listener, hãy định nghĩa rõ giai đoạn có thể rollback và đồng bộ với readiness, listener và gate. Sau khi đã từ chối request hoặc phát GOAWAY, khôi phục trạng thái phục vụ có thể tạo hành vi khó dự đoán.

## 20. Shutdown hook của JVM

Có thể nối lifecycle vào shutdown hook:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        lifecycle.stop(Duration.ofSeconds(20));
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    }
}, "netty-shutdown"));
```

Shutdown hook chạy trên thread riêng, vì vậy có thể chờ future ở đây nếu thời gian chờ hữu hạn. Không gọi `System.exit()` từ hook để cố kết thúc hook khác. Đừng tạo một hook cho từng channel; chỉ nên có một điểm điều phối lifecycle của server.

Shutdown hook không chạy trong mọi kiểu kết thúc tiến trình, ví dụ khi tiến trình bị kill cưỡng bức hoặc máy bị tắt đột ngột. Dữ liệu quan trọng phải được bảo vệ bằng transaction, durable queue hoặc cơ chế phục hồi, không dựa vào hook để bảo đảm tính bền vững.

## 21. Triển khai cùng readiness và load balancer

Readiness false báo cho hệ thống điều phối rằng instance không nên nhận traffic mới. Việc cập nhật readiness và việc đóng listener là hai hành động khác nhau: load balancer có thể cần thời gian để cập nhật endpoint, trong khi listener của Netty vẫn đang mở.

Một triển khai thường thực hiện:

1. Chuyển readiness sang false.
2. Chờ khoảng propagation có giới hạn nếu hạ tầng cần thời gian loại instance khỏi pool.
3. Đóng gate nhận request.
4. Đóng listener và drain request đã được nhận.

Thứ tự chính xác phụ thuộc vào hạ tầng. Nếu đóng gate ngay ở bước 1, traffic còn sót lại trong thời gian propagation sẽ nhận lỗi draining. Nếu muốn tiếp tục nhận traffic trong một khoảng chuyển tiếp, hãy giữ listener mở nhưng phải đặt một mốc rõ ràng để đóng gate. Dù chọn cách nào, không được để khoảng chờ readiness không có deadline.

Trong Kubernetes hoặc một process supervisor, thời gian `preStop`, thời gian drain ứng dụng và thời gian cleanup đều tiêu thụ cùng ngân sách kết thúc. Cấu hình `terminationGracePeriodSeconds` phải lớn hơn tổng ngân sách này và có khoảng đệm. Nếu không, orchestrator có thể kill process trước khi Netty hoàn tất.

## 22. Quan sát và metric

Các metric giúp phân biệt drain bình thường với shutdown bị treo:

| Metric/log | Ý nghĩa |
|---|---|
| `server_lifecycle_state` | RUNNING, DRAINING, CLOSING hoặc STOPPED |
| `server_inflight_requests` | Số lease chưa được giải phóng |
| `server_active_channels` | Số child channel đang mở |
| `server_drain_duration_seconds` | Thời gian từ lúc đóng gate đến khi drain hoàn tất |
| `server_drain_timeout_total` | Số lần phải kết thúc do hết deadline |
| `server_rejected_during_drain_total` | Request bị từ chối trong giai đoạn drain |
| `server_write_failures_during_drain_total` | Response write thất bại khi đang drain |
| `server_forced_closed_channels_total` | Số channel bị đóng khi hết thời gian |

Log nên có `shutdownId`, lý do dừng, thời điểm bắt đầu, deadline, số request còn lại và số channel còn mở. Không log payload hoặc dữ liệu nhạy cảm của request chỉ để điều tra shutdown.

Nếu in-flight không giảm, hãy phân nhóm theo thời gian chạy và dependency. Một số request lâu có thể là hợp lệ; một nhóm request cùng chờ một pool cạn hoặc một RPC không timeout thường là dấu hiệu lỗi thiết kế ở tầng phụ trợ.

## 23. Kiểm thử DrainGate

`DrainGate` là thành phần có thể kiểm thử độc lập mà không cần mở socket:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class DrainGateTest {
    @Test
    void waitsForExistingLeaseAndRejectsNewLease() {
        DrainGate gate = new DrainGate();
        DrainGate.Lease active = gate.tryAcquire();
        assertNotNull(active);

        CompletableFuture<Void> drained = gate.beginDrain();

        assertFalse(drained.isDone());
        assertNull(gate.tryAcquire());
        assertEquals(1, gate.inFlightCount());

        active.close();

        assertTrue(drained.isDone());
        assertEquals(0, gate.inFlightCount());
    }

    @Test
    void leaseCanOnlyBeReleasedOnce() {
        DrainGate gate = new DrainGate();
        DrainGate.Lease lease = gate.tryAcquire();
        assertNotNull(lease);

        lease.close();
        lease.close();

        assertEquals(0, gate.inFlightCount());
    }

    @Test
    void drainCompletesImmediatelyWhenNoRequestIsActive() {
        DrainGate gate = new DrainGate();

        CompletableFuture<Void> drained = gate.beginDrain();

        assertTrue(drained.isDone());
        assertNull(gate.tryAcquire());
    }
}
```

Ba trường hợp này xác minh các điều kiện nền tảng: lease đang chạy giữ drain chưa hoàn tất, request mới bị từ chối sau khi đóng gate và lease không thể giảm bộ đếm hai lần. Nên bổ sung kiểm thử đồng thời nhiều thread để xác minh không có request nào được cấp lease sau khi `beginDrain()` đã tuyến tính hóa.

## 24. Kiểm thử handler bằng EmbeddedChannel

`EmbeddedChannel` phù hợp để kiểm tra pipeline mà không cần mở TCP socket. Một test cho handler có thể giữ service future ở trạng thái pending, bắt đầu drain, rồi xác minh request mới không gọi service:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RequestHandlerDrainTest {
@Test
void handlerRejectsRequestAfterDrainStarts() {
    DrainGate gate = new DrainGate();
    AtomicInteger calls = new AtomicInteger();
    RequestService service = request -> {
        calls.incrementAndGet();
        return CompletableFuture.completedFuture(Responses.ok());
    };

    EmbeddedChannel channel = new EmbeddedChannel(
        new RequestHandler(gate, service));

    gate.beginDrain();
    channel.writeInbound(new Request("new-work"));
    channel.runPendingTasks();

    assertEquals(0, calls.get());
    channel.finishAndReleaseAll();
}
}
```

Test này minh họa hành vi ở gate; trong test thực tế, `Responses.unavailable()` phải được encode bằng outbound handler nếu muốn xác minh byte response. Hãy kiểm tra cả response và trạng thái channel, đồng thời release mọi `ByteBuf` còn lại khi kết thúc test.

Một test quan trọng khác giữ `CompletableFuture<Response>` chưa hoàn tất. Sau khi gọi `beginDrain()`, xác minh future drain vẫn pending. Hoàn tất service future, chạy pending task của `EmbeddedChannel`, hoàn tất write và xác minh lease được giải phóng. Nếu dùng encoder hoặc handler bất đồng bộ, phải chạy các task tương ứng trước khi assert.

## 25. Kiểm thử TCP tích hợp

`EmbeddedChannel` không kiểm tra việc kernel ngừng accept kết nối TCP, hành vi FIN/RST hoặc tương tác thực với TLS. Cần ít nhất một kiểm thử tích hợp dùng port cục bộ:

1. Khởi động server trên port ngẫu nhiên.
2. Mở client A và gửi request làm service chờ một latch.
3. Bắt đầu shutdown trên một thread lifecycle riêng.
4. Xác minh listener không nhận kết nối mới sau khi đóng.
5. Xác minh request mới trên kết nối A bị từ chối sau khi gate đóng.
6. Mở latch để request đã nhận hoàn tất và response được client đọc.
7. Xác minh shutdown hoàn tất, child channel đóng và EventLoopGroup kết thúc.
8. Lặp lại với latch không mở để xác minh deadline kích hoạt đóng cưỡng bức.

Nên bổ sung biến thể cho client đọc chậm, client ngắt kết nối giữa lúc xử lý, nhiều request trên keep-alive, lỗi write, TLS close handshake và nhiều tín hiệu dừng đồng thời. Test cần có timeout tổng để chính test không bị treo khi implementation sai.

## 26. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ gọi `serverChannel.close()` | Kết nối cũ vẫn gửi request mới | Có gate ở tầng request |
| Đóng child channel trước khi drain | Response đang chạy bị ngắt | Chờ in-flight hoặc deadline |
| Giảm counter ngay sau khi xử lý nghiệp vụ | Response có thể chưa được ghi | Gắn lease với write completion |
| Kiểm tra boolean rồi tăng counter riêng | Race với thời điểm bắt đầu drain | Đồng bộ kiểm tra và acquire |
| Chờ future trên EventLoop | EventLoop bị chặn, callback không chạy | Chờ trên lifecycle thread |
| Không có deadline | Một request treo giữ process vô hạn | Deadline và chính sách force close |
| Tin rằng cancel future dừng được DB/RPC | Tác vụ phụ trợ vẫn chạy | Dùng cancellation API và timeout của dependency |
| Đóng EventLoopGroup trước child channel | I/O và callback cleanup không còn nơi chạy | Đóng channel trước, dừng group sau |
| Bỏ qua ownership của ByteBuf | Leak hoặc double release | Gắn ownership vào từng request/lease |
| Chỉ kiểm thử bằng EmbeddedChannel | Không phát hiện lỗi accept/FIN/TLS | Bổ sung kiểm thử TCP tích hợp |

## 27. Phân tích một lần shutdown bị timeout

Giả sử log cho thấy:

```text
12:00:00.000 lifecycle= DRAINING inflight=18 channels=42
12:00:05.000 lifecycle= DRAINING inflight=4  channels=39
12:00:15.000 lifecycle= DRAINING inflight=4  channels=39
12:00:20.000 lifecycle= FORCING_CLOSE inflight=4 channels=39
```

Bộ đếm giảm từ 18 xuống 4 rồi đứng yên. Việc này cho thấy phần lớn request đã hoàn tất, nhưng bốn lease chưa được giải phóng. Hãy truy tìm request ID tương ứng, thời gian chờ ở dependency, callback nào chịu trách nhiệm đóng lease và liệu callback có bị đưa vào executor đã dừng hay không.

Nếu `inflight=0` nhưng shutdown vẫn chờ lâu, vấn đề có thể nằm ở bước đóng channel, TLS close handshake, write queue hoặc `EventLoopGroup.shutdownGracefully`. Nếu `inflight` tăng sau khi state đã là DRAINING, gate chưa thực sự bảo vệ mọi đường vào hoặc một handler khác đang tạo công việc ngoài gate.

Không nên giải quyết timeout bằng cách tăng deadline ngay lập tức. Trước hết xác định phần nào đang giữ tiến trình và liệu thời gian chờ đó có giá trị nghiệp vụ hay chỉ là một resource leak.

## 28. Ví dụ kịch bản vận hành

Một instance xử lý request A và B trên hai child channel. Khi nhận SIGTERM:

| Mốc | Hành động | Trạng thái |
|---|---|---|
| T+0 ms | Readiness chuyển false, gate đóng | A và B tiếp tục; request mới bị từ chối |
| T+20 ms | Listener đóng | Không accept TCP connection mới |
| T+500 ms | B ghi response thành công | Lease B được giải phóng |
| T+2 s | A nhận kết quả DB và ghi response | Lease A được giải phóng |
| T+2 s | Drain future hoàn tất | Có thể đóng child channel còn idle |
| T+2.1 s | Đóng child channel và dừng EventLoopGroup | Server kết thúc bình thường |

Nếu A không hoàn tất trước deadline, server gửi cancellation tới DB nếu có hỗ trợ, ghi nhận request bị timeout, đóng channel còn lại và dừng EventLoopGroup. Client cần retry theo chính sách idempotency của API. Việc retry không được làm lặp side effect đã commit trước khi response bị mất.

## 29. Checklist trước khi đưa vào production

- [ ] Có một lifecycle coordinator duy nhất và `stop()` idempotent.
- [ ] Readiness được cập nhật khi bắt đầu dừng.
- [ ] Mọi request mới đều đi qua một gate có đồng bộ.
- [ ] In-flight counter phản ánh đúng giai đoạn cần drain.
- [ ] Mọi nhánh success, error, timeout, write failure và cancellation đều giải phóng lease.
- [ ] Listener đóng trước khi EventLoopGroup dừng.
- [ ] Child channel chỉ đóng sau khi drain hoặc khi deadline hết.
- [ ] DB/RPC/executor có timeout và chính sách cancellation phù hợp.
- [ ] `ByteBuf` và message reference-counted được release đúng ownership.
- [ ] Không block EventLoop bằng `sync`, `await`, `get` hoặc thao tác chờ.
- [ ] Deadline ứng dụng nằm trong ngân sách kết thúc của orchestrator.
- [ ] Có metric in-flight, active channel, drain duration và forced close.
- [ ] Có unit test cho gate, `EmbeddedChannel` test cho handler và TCP integration test.
- [ ] Có chính sách reconnect/resume cho protocol kết nối dài hạn.

## 30. Bài tập thực hành

**Bài 1 — Gate và lease:** Hoàn thiện `DrainGate` với metric số request đang chạy. Viết test nhiều thread cùng gọi `tryAcquire()` trong lúc một thread gọi `beginDrain()`. Chứng minh không có lease mới được cấp sau điểm chuyển trạng thái.

**Bài 2 — Response đang ghi:** Tạo handler dùng `CompletionStage<Response>`. Giữ service future ở trạng thái pending, bắt đầu drain, rồi hoàn tất future. Xác minh drain chỉ hoàn tất sau khi `ChannelFuture` của response hoàn tất.

**Bài 3 — Keep-alive:** Dùng một kết nối TCP duy nhất gửi hai request tuần tự. Bắt đầu drain sau request thứ nhất đã được nhận. Xác minh request thứ nhất hoàn tất và request thứ hai bị từ chối theo protocol.

**Bài 4 — Deadline:** Làm service không bao giờ hoàn tất. Xác minh server đợi đúng giới hạn, ghi nhận số lease còn lại, kích hoạt cancellation và đóng child channel.

**Bài 5 — TLS hoặc HTTP/2:** Mở rộng bài thực hành để gửi response cuối qua TLS hoặc drain các stream HTTP/2. Quan sát thứ tự GOAWAY/close handshake, response cuối và việc đóng transport.

**Bài 6 — Vận hành:** Chạy hai instance sau load balancer. Dừng một instance trong lúc tải liên tục và xác minh traffic chuyển sang instance còn lại, request đã nhận hoàn tất trong deadline và không có instance nào tiếp tục nhận traffic sau khi readiness false đã được áp dụng.

## 31. Tiêu chí hoàn thành

Bạn hoàn thành bài học khi có thể giải thích và chứng minh được các điều kiện sau:

1. Request đã lấy lease trước khi gate đóng được tính vào drain.
2. Request đến sau thời điểm gate đóng không bắt đầu công việc nghiệp vụ.
3. Drain chỉ hoàn tất khi tất cả lease được giải phóng.
4. Response được ghi qua pipeline trước khi child channel đóng.
5. Hết deadline thì hệ thống có hành động cưỡng bức hữu hạn và có metric mô tả phần việc còn lại.
6. EventLoopGroup chỉ dừng sau khi listener và child channel đã được xử lý.

Khi các điều kiện này được kiểm thử trên cả handler lẫn TCP server, graceful shutdown trở thành một phần có thể quan sát và lặp lại của vòng đời Netty, thay vì một đoạn cleanup chỉ chạy khi ứng dụng may mắn không có request đang xử lý.
