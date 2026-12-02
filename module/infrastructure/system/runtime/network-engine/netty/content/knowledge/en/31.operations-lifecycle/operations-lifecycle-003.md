# Dừng tiếp nhận kết nối mới trước khi kết thúc server

Một Netty server đang chạy có ít nhất hai vòng đời khác nhau: vòng đời của socket lắng nghe và vòng đời của các kết nối đã được chấp nhận. Muốn triển khai phiên bản mới hoặc tắt một instance mà hạn chế làm hỏng yêu cầu đang xử lý, phải điều khiển hai vòng đời này theo đúng thứ tự.

Đóng socket lắng nghe trước giúp server ngừng nhận kết nối mới. Sau đó server chuyển những kết nối hiện có sang trạng thái rút tải, chờ công việc đang xử lý hoàn tất trong một thời hạn, đóng các kết nối còn lại và cuối cùng mới kết thúc các `EventLoopGroup`.

Bài học thuộc phần **Vận hành và vòng đời** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Trọng tâm là server TCP bất đồng bộ sử dụng Netty: phân biệt `ServerChannel` với child `Channel`, phối hợp pipeline với quá trình dừng, quản lý giới hạn chờ và tránh chặn event loop.

## 1. Một socket lắng nghe và nhiều socket kết nối

Với server TCP dùng NIO, `ServerBootstrap.bind(...)` trả về một `ChannelFuture`. Khi bind thành công, `future.channel()` thường là `NioServerSocketChannel`. Đây là **parent channel** đại diện cho socket lắng nghe.

Mỗi kết nối TCP được chấp nhận tạo một child `SocketChannel`, thường là `NioSocketChannel`. Child channel có pipeline riêng và được đăng ký với một event loop thuộc worker group.

```text
ServerBootstrap
    |
    +-- ServerChannel: cổng 9000, nhận kết nối mới
            |
            +-- SocketChannel A: đang trả kết quả
            +-- SocketChannel B: giữ kết nối, chưa có yêu cầu mới
            +-- SocketChannel C: đang nhận một frame chưa hoàn chỉnh
```

Trong cấu hình quen thuộc, boss group xử lý việc chấp nhận kết nối; worker group phục vụ I/O của child channel. Đây là cách bố trí thông dụng, không phải yêu cầu mọi server phải dùng đúng hai group riêng biệt.

| Thao tác | Tác động trực tiếp | Điều chưa được bảo đảm |
|---|---|---|
| `serverChannel.close()` | Đóng channel lắng nghe và socket tương ứng | Các child channel đã tồn tại không tự đóng theo |
| `childChannel.close()` | Đóng một kết nối cụ thể | Những kết nối khác vẫn tồn tại |
| `children.close()` | Yêu cầu đóng các channel trong group theo ngữ nghĩa của group | Yêu cầu nghiệp vụ đang chạy chưa chắc đã hoàn tất |
| `workerGroup.shutdownGracefully(...)` | Bắt đầu kết thúc các event loop của group | Không tự thực hiện chính sách drain của giao thức/nghiệp vụ |

Vì vậy, `serverChannel.close()` là thao tác ngừng lắng nghe, không phải toàn bộ quy trình kết thúc server.

## 2. Vì sao phải ngừng tiếp nhận trước khi chờ hoàn tất?

Giả sử server đang có 20 yêu cầu cần thêm hai giây để hoàn tất. Nếu server vẫn nhận kết nối mới trong hai giây đó, số yêu cầu có thể tiếp tục tăng. Điều kiện “đợi đến khi không còn công việc” không có điểm kết thúc đáng tin cậy.

Ở chiều ngược lại, nếu kết thúc worker group ngay từ đầu, những callback cần chạy để hoàn thành yêu cầu, ghi phản hồi hoặc giải phóng tài nguyên có thể không còn cơ hội thực thi như mong muốn.

Quy trình cần tách rõ ba quyết định:

1. **Không nhận thêm kết nối:** ngừng lắng nghe trên parent channel.
2. **Không nhận thêm công việc:** áp dụng chính sách drain trên các kết nối hiện hữu.
3. **Kết thúc thực thi:** đóng child channel và kết thúc event loop sau khi đã chờ đủ lâu.

Điểm thứ hai đặc biệt quan trọng. Một kết nối TCP có thể chứa rất nhiều yêu cầu. Ngừng nhận kết nối mới vẫn cho phép client tiếp tục gửi yêu cầu qua kết nối keep-alive, HTTP/2 hoặc giao thức multiplexing đang mở.

## 3. Chuỗi trạng thái vận hành

```mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> DRAINING: nhận tín hiệu dừng
    DRAINING --> LISTENER_CLOSED: đóng ServerChannel
    LISTENER_CLOSED --> WAITING: báo drain cho kết nối hiện hữu
    WAITING --> CLOSING_CHILDREN: hoàn tất hoặc hết hạn chờ
    CLOSING_CHILDREN --> STOPPING_EVENT_LOOPS: đóng child channel
    STOPPING_EVENT_LOOPS --> TERMINATED: termination futures hoàn tất
```

`DRAINING` nên được bật ngay khi bắt đầu dừng, trước khi đóng listener. Cờ này giúp những child channel đang trên đường đăng ký hoặc những yêu cầu vừa tới nhận ra trạng thái mới.

Một trình tự thực tế:

1. Đánh dấu instance không sẵn sàng nhận lưu lượng mới và bật cờ drain trong ứng dụng.
2. Đóng tất cả listener phục vụ lưu lượng cần dừng, rồi chờ kết quả đóng.
3. Báo drain cho những child channel đã có; đóng kết nối nhàn rỗi hoặc kết thúc chúng theo giao thức.
4. Chờ các yêu cầu đã được chấp nhận hoàn tất trong drain timeout.
5. Đóng cưỡng bức các child channel còn lại khi hết hạn.
6. Kết thúc các `EventLoopGroup` và executor mà server sở hữu; chờ các termination future trong ngân sách cho phép.

Nếu hệ thống có load balancer hoặc service discovery, thay đổi readiness cần thời gian lan truyền. Có thể có một khoảng chuyển tiếp có giới hạn trước khi đóng listener để giảm lỗi kết nối trong lúc định tuyến cập nhật. Khoảng này thuộc ngân sách shutdown chung. Việc rút instance khỏi định tuyến không thay thế việc đóng listener.

Không nên đồng thời đổi liveness thành lỗi chỉ vì đang drain: nền tảng vận hành có thể hiểu đây là lỗi cần cưỡng bức khởi động lại, làm mất khoảng thời gian dành cho hoàn tất yêu cầu.

## 4. Đóng listener đúng cách

Giữ lại channel mà thao tác bind trả về:

```java
Channel serverChannel = bootstrap.bind(9000).sync().channel();

// Chạy ở main thread hoặc một luồng quản lý vòng đời.
serverChannel.close().sync();
```

`close()` là bất đồng bộ. Future trả về cho phép quan sát việc đóng channel. `serverChannel.closeFuture()` cũng có thể dùng để chờ sự kiện channel đã đóng, kể cả khi thao tác đóng được khởi tạo từ nơi khác.

Không chỉ gọi `close()` rồi lập tức coi listener đã dừng. Các bước phụ thuộc vào kết quả đóng nên được nối bằng listener hoặc được chờ từ luồng quản lý vòng đời.

Không gọi `sync()`, `await()` hay một vòng đợi chặn trong callback của chính event loop cần thực hiện việc đóng. Chặn event loop có thể khiến các thao tác đang chờ không hoàn tất; một số cách chờ sẽ bị Netty phát hiện và từ chối.

Nếu muốn bắt đầu từ một handler, hãy chuyển việc điều phối chờ sang executor quản lý riêng:

```java
// lifecycleExecutor phải do ứng dụng quản lý và không phải worker event loop.
lifecycleExecutor.execute(() -> stopServer());
```

Một lựa chọn khác là xây toàn bộ chuỗi shutdown bằng các listener bất đồng bộ. Dù chọn cách nào, event loop vẫn phải được tự do chạy để xử lý I/O và callback.

### Đóng listener không phải một hàng rào cho mọi child channel

Có thể xảy ra thứ tự sau:

```text
boss:   accept kết nối X -> chuyển đăng ký sang worker -> đóng listener
worker:                              đăng ký X -> chạy child pipeline
```

Khi listener đã đóng, một child channel được chấp nhận trước đó vẫn có thể đang hoàn tất quá trình đăng ký. Vì vậy, chỉ duyệt danh sách child channel một lần sau khi listener đóng là chưa đủ để giải quyết mọi cuộc đua.

Cần phối hợp:

- Theo dõi child channel ngay trong `ChannelInitializer`.
- Cho handler kiểm tra trạng thái drain khi channel active và trước khi chấp nhận yêu cầu.
- Đóng group theo chế độ ngăn channel được thêm muộn tiếp tục sống sau bước đóng cuối cùng.

## 5. Theo dõi child channel bằng `ChannelGroup`

`ChannelGroup` giúp quản lý nhiều channel mà không phải tự xây một tập hợp đồng thời và tự loại bỏ channel đã đóng.

```java
AtomicBoolean draining = new AtomicBoolean(false);

ChannelGroup children = new DefaultChannelGroup(
        ImmediateEventExecutor.INSTANCE,
        true); // stayClosed

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        children.add(ch);

        ch.pipeline().addLast(new LineBasedFrameDecoder(4096));
        ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast(new StringEncoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast(new DrainAwareLineHandler(draining));
    }
});
```

Các lớp trên thuộc những package quen thuộc của Netty: `io.netty.channel`, `io.netty.channel.group`, `io.netty.channel.socket`, `io.netty.handler.codec`, `io.netty.handler.codec.string` và `io.netty.util.concurrent`; hai kiểu Java bổ sung là `StandardCharsets` và `AtomicBoolean`.

Ý nghĩa của `stayClosed = true`: sau khi group được yêu cầu đóng bằng `close()`, channel được thêm vào group sau đó cũng sẽ được đóng. Tùy chọn này không khiến group đóng ngay khi vừa tạo, không tự bật drain và không tự đợi yêu cầu hoàn tất.

`ImmediateEventExecutor.INSTANCE` ở đây phục vụ cơ chế future/listener của group; nó không thay thế event loop của từng channel. Callback gắn vào group future vẫn cần ngắn gọn và không được giả định luôn chạy trên một luồng quản lý riêng.

Nên tách group child channel khỏi listener để thứ tự shutdown thể hiện rõ trong code. Nếu đưa cả parent và children vào cùng một group rồi gọi `close()`, listener và kết nối hiện hữu có thể bị đóng cùng đợt, mất giai đoạn drain mong muốn.

## 6. Drain phải được hiểu ở cấp giao thức

Đối với một giao thức TCP đơn giản, có thể định nghĩa:

- Yêu cầu được chấp nhận khi handler quyết định bắt đầu xử lý nó.
- Khi bật drain, handler không chấp nhận thêm yêu cầu.
- Các phản hồi đã bắt đầu vẫn được phép ghi ra.
- Khi không còn phản hồi đang chờ, channel được đóng.

Với giao thức thực tế, cần điều chỉnh chính sách:

| Giao thức | Hướng xử lý drain |
|---|---|
| TCP request/response tự thiết kế | Định nghĩa rõ thông điệp ngừng phục vụ hoặc hành vi đóng kết nối; giữ các phản hồi đã chấp nhận đến hạn chờ |
| HTTP/1.1 | Ngừng nhận công việc mới theo chính sách server, báo kết thúc keep-alive thích hợp; xử lý cẩn thận yêu cầu đang đọc và pipelining |
| HTTP/2 | Dùng cơ chế graceful shutdown/GOAWAY của lớp HTTP/2; phân biệt stream đang có với stream mới |
| WebSocket | Dùng close handshake và thời hạn chờ phù hợp; xử lý riêng thông điệp nghiệp vụ đang chạy |
| Kết nối TLS | Nếu yêu cầu của hệ thống cần TLS shutdown có trật tự, cấu hình và kiểm tra đường đóng với `SslHandler` cùng timeout liên quan |

Không thể dùng một cờ boolean để thay thế toàn bộ các quy tắc giao thức này. Cờ chỉ báo trạng thái; pipeline và lớp nghiệp vụ phải biết cách phản ứng.

### Không tắt đọc một cách máy móc

`channel.config().setAutoRead(false)` có thể ngăn vòng đọc tự động tiếp tục nhận dữ liệu. Nó không rút lại dữ liệu đã đọc, frame đã giải mã hay callback đã xếp hàng.

Nếu một yêu cầu đã được chấp nhận nhưng còn cần đọc tiếp body, hoặc giao thức cần đọc thông điệp điều khiển để kết thúc có trật tự, tắt đọc quá sớm có thể ngăn chính yêu cầu đó hoàn tất. Hãy xác định ranh giới chấp nhận yêu cầu trước khi dùng cách này.

Với ví dụ giao thức từng dòng dưới đây, khi bắt đầu drain, server chỉ hoàn tất các phản hồi đã được handler chấp nhận. Những dòng còn dang dở không được coi là yêu cầu đã chấp nhận. Chính sách này cần được công bố cho client để client có thể xử lý kết nối kết thúc trước phản hồi.

## 7. Ví dụ handler cho giao thức từng dòng

Ví dụ sau minh họa drain cho server trả một phản hồi ngắn với mỗi dòng. Tạo **một instance handler cho mỗi channel** vì bộ đếm là trạng thái riêng của kết nối.

```java
final class DrainAwareLineHandler
        extends SimpleChannelInboundHandler<String> {

    static final Object BEGIN_DRAIN = new Object();

    private final AtomicBoolean globalDraining;
    private boolean localDraining;
    private int pendingWrites;

    DrainAwareLineHandler(AtomicBoolean globalDraining) {
        this.globalDraining = globalDraining;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Bảo vệ cả child channel đăng ký muộn sau khi bắt đầu dừng.
        if (globalDraining.get()) {
            localDraining = true;
            ctx.close();
            return;
        }
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        // Dữ liệu đã nằm trong pipeline vẫn có thể đến sau khi bật drain.
        if (localDraining || globalDraining.get()) {
            beginDrain(ctx);
            return;
        }

        // Trong ví dụ này, đây là ranh giới chấp nhận một yêu cầu.
        pendingWrites++;
        ctx.writeAndFlush("OK " + request + "\n").addListener(future -> {
            pendingWrites--;
            if (!future.isSuccess()) {
                ctx.close();
            } else {
                closeIfDrained(ctx);
            }
        });
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
        if (event == BEGIN_DRAIN) {
            beginDrain(ctx);
        } else {
            ctx.fireUserEventTriggered(event);
        }
    }

    private void beginDrain(ChannelHandlerContext ctx) {
        localDraining = true;
        ctx.channel().config().setAutoRead(false);
        closeIfDrained(ctx);
    }

    private void closeIfDrained(ChannelHandlerContext ctx) {
        if (localDraining && pendingWrites == 0) {
            ctx.close();
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Ứng dụng thật cần ghi log/metric thích hợp tại đây.
        ctx.close();
    }
}
```

Các callback của handler và cập nhật `pendingWrites` trong ví dụ chạy trên event loop của channel. Nếu chuyển một phần pipeline sang executor khác hoặc hoàn thành nghiệp vụ trên thread pool, phải đưa cập nhật trạng thái liên quan trở lại executor sở hữu trạng thái đó.

Ví dụ đếm **write đang chờ**, phù hợp vì việc tạo phản hồi diễn ra ngay trong handler. Với truy vấn cơ sở dữ liệu hay tác vụ bất đồng bộ, cần đếm toàn bộ yêu cầu đã được chấp nhận: tăng trước khi giao việc, giảm sau khi công việc và bước ghi phản hồi kết thúc theo chính sách ứng dụng. Chỉ đếm số write sẽ bỏ sót yêu cầu đang chờ kết quả từ dịch vụ khác.

Cũng cần phân biệt việc hoàn tất `ChannelFuture` của write với việc client đã xử lý phản hồi. Write thành công không chứng minh rằng ứng dụng phía client đã nhận và áp dụng kết quả. Nếu nghiệp vụ cần mức xác nhận đó, giao thức phải có acknowledgment riêng.

Trong pipeline này, `StringDecoder` đã chuyển frame thành `String`, nên handler không giữ `ByteBuf`. Nếu handler thực tế giữ buffer để xử lý bất đồng bộ, drain và đường timeout phải vẫn thực hiện đúng quy tắc `retain()`/`release()`. Đóng channel không giải phóng thay mọi buffer mà code nghiệp vụ còn giữ.

## 8. Điều phối shutdown từ luồng quản lý

Đoạn mã sau sử dụng các đối tượng `draining`, `children`, `serverChannel`, `bossGroup` và `workerGroup` đã khởi tạo khi server chạy. Các group này được giả định thuộc sở hữu riêng của server.

Gọi phương thức sau khi bind thành công, từ main thread, shutdown hook hoặc executor quản lý riêng. Trường hợp dừng đồng thời với quá trình khởi động cần một bộ điều phối vòng đời bổ sung để bảo vệ việc tạo và công bố các tài nguyên.

```java
void stopServer() throws InterruptedException {
    // Chặn hai nơi cùng khởi động một chuỗi shutdown.
    if (!draining.compareAndSet(false, true)) {
        return;
    }

    try {
        // Trong ứng dụng thật, cập nhật readiness ở đầu chuỗi này.
        ChannelFuture listenerClose = serverChannel.close();
        boolean listenerDone = listenerClose.await(3, TimeUnit.SECONDS);
        if (!listenerDone || !listenerClose.isSuccess()) {
            throw new IllegalStateException(
                    "Listener chưa đóng thành công", listenerClose.cause());
        }

        for (Channel ch : children) {
            // Chuyển việc thay đổi pipeline/trạng thái sang event loop của ch.
            ch.eventLoop().execute(() ->
                    ch.pipeline().fireUserEventTriggered(
                            DrainAwareLineHandler.BEGIN_DRAIN));
        }

        // Đây là snapshot các channel đang có trong group lúc tạo future.
        ChannelGroupFuture gracefulWait = children.newCloseFuture();
        boolean drained = gracefulWait.await(20, TimeUnit.SECONDS);
        if (!drained) {
            // Ghi metric/log: hết thời hạn drain, sẽ đóng các channel còn lại.
        }
    } finally {
        // Luôn thực hiện, kể cả khi bước chờ bị interrupt hoặc có lỗi.
        // close() cũng kích hoạt stayClosed cho các channel thêm muộn.
        ChannelGroupFuture forcedClose = children.close();
        boolean childrenDone = forcedClose.awaitUninterruptibly(
                3, TimeUnit.SECONDS);
        if (!childrenDone || !forcedClose.isSuccess()) {
            // Ghi nhận kết quả đóng chưa hoàn tất hoặc có lỗi.
        }

        io.netty.util.concurrent.Future<?> workerEnd =
                workerGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS);
        io.netty.util.concurrent.Future<?> bossEnd =
                bossGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS);

        boolean workersDone = workerEnd.awaitUninterruptibly(
                6, TimeUnit.SECONDS);
        boolean bossesDone = bossEnd.awaitUninterruptibly(
                6, TimeUnit.SECONDS);
        if (!workersDone || !bossesDone) {
            // Báo shutdown chưa hoàn tất; không công bố TERMINATED.
        }
    }
}
```

Các khoảng 3, 20, 3, 5 và 6 giây chỉ là giá trị minh họa. Mã này đặt giới hạn cho từng bước; hệ thống triển khai thật nên dùng một deadline tổng dựa trên đồng hồ đơn điệu như `System.nanoTime()` rồi truyền thời gian còn lại cho mỗi bước. Tránh để tổng các bước vượt thời hạn mà bộ điều phối cho phép tiến trình tồn tại.

Một số điểm cần hiểu đúng về đoạn mã:

- `newCloseFuture()` không đóng channel. Nó quan sát việc đóng của tập channel trong snapshot khi future được tạo.
- Snapshot không bao gồm mọi channel có thể xuất hiện sau đó. Cờ toàn cục trong handler và `stayClosed` ở lần `children.close()` cuối cùng xử lý phần còn lại của cuộc đua đăng ký.
- Một channel không nhận được thông báo drain kịp thời vẫn phải được đóng khi hết hạn. Thông báo drain là tối ưu để hoàn tất có trật tự; thời hạn đóng cuối cùng là giới hạn bắt buộc.
- Lần gọi `stopServer()` thứ hai trả về ngay trong ví dụ. Nó không đồng nghĩa lần dừng đầu tiên đã hoàn tất. Nếu nhiều nơi cần chờ, bộ điều phối nên công bố một shutdown future dùng chung.
- `finally` bảo đảm đi vào nhánh dọn dẹp, nhưng không bảo đảm mọi thao tác dọn dẹp thành công. Ứng dụng thật phải lưu kết quả lỗi, xử lý khả năng task bị từ chối khi có thành phần khác đang shutdown và báo trạng thái kết thúc chính xác.

### Quiet period không phải drain timeout

Trong `shutdownGracefully(quietPeriod, timeout, unit)`, quiet period là một phần cơ chế kết thúc executor của Netty. Nó không biết một yêu cầu HTTP đang chờ cơ sở dữ liệu, một giao dịch đã commit hay một phản hồi đã được client xác nhận hay chưa.

Ví dụ dùng quiet period bằng `0` sau giai đoạn drain để không cộng thêm một khoảng chờ yên lặng mặc định vào chuỗi minh họa. Điều này không có nghĩa mọi ứng dụng đều nên dùng `0`; phải xét các task còn cần hoàn tất và mô hình sở hữu executor.

Timeout của executor cũng không thể cưỡng bức một handler đang chặn vô hạn quay về. Nếu code nghiệp vụ khóa event loop bằng I/O đồng bộ hoặc khóa không giới hạn, ngay cả quy trình shutdown đúng thứ tự vẫn có thể bị treo. Cần loại bỏ nguyên nhân chặn và có giới hạn cuối cùng ở tầng quản lý tiến trình.

Nếu worker group dùng chung cho nhiều thành phần, server chỉ đóng tài nguyên thuộc sở hữu của mình. Thành phần sở hữu group dùng chung mới được quyết định khi nào gọi `shutdownGracefully()`.

## 9. Giới hạn chờ và công việc còn dang dở

Một ngân sách shutdown có thể được phân chia như sau:

```text
Tổng thời gian được phép tồn tại sau tín hiệu dừng
  = thời gian rút khỏi định tuyến
  + thời gian đóng listener
  + thời gian drain yêu cầu
  + thời gian đóng kết nối còn lại
  + thời gian kết thúc executor và phần dự phòng
```

Cần xác định rõ khi hết drain timeout:

- Yêu cầu nào bị hủy hoặc không còn được gửi phản hồi?
- Công việc ngoài tiến trình có tiếp tục chạy sau khi channel đóng không?
- Callback đến muộn còn giữ buffer, permit hoặc tài nguyên nào cần giải phóng?
- Client được phép retry thế nào nếu không biết yêu cầu đã thành công hay chưa?

Ví dụ, một yêu cầu thanh toán có thể đã ghi kết quả vào cơ sở dữ liệu nhưng kết nối bị đóng trước khi client nhận phản hồi. Retry mù có thể tạo thao tác trùng. Idempotency key và truy vấn trạng thái giải quyết sự mơ hồ nghiệp vụ; việc đóng listener đúng thứ tự chỉ giúp giảm xác suất xảy ra, không loại bỏ hoàn toàn vấn đề này.

Không dùng timeout quá dài để che lấp việc thiếu hủy tác vụ. Nên có deadline của từng yêu cầu và cơ chế hủy/giải phóng riêng, rồi đặt drain timeout phù hợp với những deadline đó.

## 10. Theo dõi để biết server thực sự đang dừng

Các số liệu nên trả lời được tiến trình đang mắc ở bước nào:

| Số liệu hoặc log | Ý nghĩa vận hành |
|---|---|
| Thời điểm bắt đầu drain | Mốc tính ngân sách shutdown |
| Kết quả đóng từng listener | Xác nhận ngừng lắng nghe, kèm nguyên nhân nếu lỗi |
| Số child channel đang mở | Lượng kết nối còn phải xử lý hoặc đóng |
| Số yêu cầu đang thực thi | Lượng công việc nghiệp vụ còn chờ |
| Số channel/yêu cầu bị kết thúc do timeout | Mức độ shutdown phải dùng biện pháp cưỡng bức |
| Thời lượng từng giai đoạn | Phân biệt chậm do drain, close hay executor |
| Kết quả termination future | Căn cứ công bố vòng đời đã kết thúc |

Số kết nối bằng không chưa chắc số công việc nghiệp vụ bằng không: một task đã tách sang executor khác có thể tiếp tục chạy sau khi channel đóng. Ngược lại, số yêu cầu bằng không không có nghĩa mọi kết nối nhàn rỗi đã đóng.

Tránh ghi log mỗi lần duyệt một channel ở mức cao trong server có hàng trăm nghìn kết nối. Tổng hợp số lượng, thời lượng và mẫu lỗi thường giúp quan sát tốt hơn mà ít tạo thêm tải lúc shutdown.

## 11. Những lỗi thường gặp

### Chỉ rút instance khỏi load balancer

Kết nối đã mở hoặc client kết nối trực tiếp vẫn có thể tiếp tục dùng server. Cần chính sách drain và thao tác đóng listener trong chính ứng dụng.

### Chỉ gọi `serverChannel.close()`

Không còn listener nhưng child channel có thể sống rất lâu. Với kết nối giữ lâu, tiến trình vẫn chưa kết thúc hoặc cuối cùng bị bộ điều phối cưỡng bức dừng.

### Đóng mọi child channel ngay khi nhận tín hiệu dừng

Các yêu cầu đang chạy mất đường trả phản hồi. Nên dành một khoảng drain có giới hạn, sau đó mới đóng phần còn lại.

### Gọi shutdown worker group trước

Event loop có thể bắt đầu kết thúc khi ứng dụng vẫn cần nó để đóng listener, hoàn tất write hoặc xử lý callback. Hãy giữ hạ tầng thực thi hoạt động đến khi các bước sử dụng nó đã hoàn tất hoặc đã hết ngân sách.

### Dùng `AUTO_READ = false` trên listener thay cho đóng listener

Thay đổi khả năng đọc của parent channel có thể tác động vòng accept, nhưng vẫn giữ socket lắng nghe và không cung cấp cùng tín hiệu vận hành với việc đóng listener. Không coi đây là sự thay thế mặc định cho bước dừng lắng nghe cuối cùng.

### Coi server UDP giống server TCP

UDP không có quá trình accept tạo một child channel TCP cho mỗi client. Với `DatagramChannel`, cần định nghĩa ngừng nhận datagram mới, hoàn tất datagram/tác vụ đã được chấp nhận rồi đóng channel theo mô hình UDP. Không áp dụng nguyên xi quy trình parent/children của bài này.

## 12. Kịch bản kiểm thử nên có

Có thể dùng `EmbeddedChannel` để kiểm tra logic handler với một pipeline kiểm soát được: trước drain nhận yêu cầu, sau drain không tạo phản hồi nghiệp vụ mới, thông điệp không liên quan được chuyển tiếp. Tuy nhiên, `EmbeddedChannel` không tái hiện đầy đủ socket lắng nghe, accept backlog và cuộc đua boss/worker.

Để kiểm tra vòng đời server, cần thêm kiểm thử tích hợp trên TCP:

1. Mở nhiều kết nối và giữ một số kết nối nhàn rỗi; bắt đầu shutdown và kiểm tra listener thực sự đóng.
2. Giữ một phản hồi đang chờ; xác minh phản hồi có cơ hội hoàn tất trước khi channel đóng.
3. Thử gửi yêu cầu mới qua kết nối đã có sau khi drain bắt đầu; kiểm tra đúng hành vi mà giao thức công bố.
4. Tạo nhiều kết nối đồng thời ngay sát thời điểm đóng listener; kiểm tra không còn child channel sống sau bước đóng cuối cùng.
5. Giả lập client không đọc phản hồi hoặc tác vụ không hoàn tất; kiểm tra drain timeout kích hoạt và kết quả cưỡng bức được ghi nhận.
6. Gọi shutdown từ nhiều nơi; kiểm tra chỉ có một chuỗi điều phối và các bên chờ nhận cùng kết quả nếu API yêu cầu điều đó.
7. Kiểm tra termination future, executor nghiệp vụ và tài nguyên đã giữ; không chỉ kiểm tra cổng đã đóng.

Không dựa vào một lần `connect()` thất bại ngay sau khi bắt đầu shutdown để kết luận không còn kết nối nào có thể được xử lý. Những kết nối vừa được chấp nhận trước đó vẫn có thể đang hoàn tất đăng ký. Kiểm thử nên quan sát trạng thái cuối cùng và giới hạn thời gian của toàn quy trình.

## 13. Tự kiểm tra kiến thức

- Tại sao đóng `ServerChannel` không làm một phiên TCP đang mở tự đóng?
- Vì sao không thể chỉ chờ số kết nối hoặc số yêu cầu về không trong khi server vẫn nhận thêm công việc?
- Một child channel xuất hiện sau khi listener đóng có thể đến từ đâu?
- `stayClosed = true` bảo vệ bước nào, và vì sao vẫn cần cờ drain trong handler?
- Với tác vụ cơ sở dữ liệu bất đồng bộ, vì sao bộ đếm write là chưa đủ?
- Tại sao việc chờ future phải diễn ra ngoài event loop cần thực hiện chính thao tác đó?
- Điều gì chứng minh server đã kết thúc: cổng đóng, group rỗng hay termination future hoàn tất? Còn những executor nào khác do server sở hữu?

Nguyên tắc cần giữ xuyên suốt là: **ngừng nhận kết nối trước, ngừng nhận công việc mới theo giao thức, dành cơ hội hoàn tất cho phần đã chấp nhận, rồi đóng tài nguyên và kết thúc hạ tầng thực thi trong một ngân sách hữu hạn**.