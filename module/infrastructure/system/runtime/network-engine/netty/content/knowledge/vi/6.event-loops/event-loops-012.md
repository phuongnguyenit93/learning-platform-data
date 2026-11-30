# Khởi động, chia sẻ và dừng EventLoopGroup

> **Chương:** EventLoop  
> **Phạm vi module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server bất đồng bộ bằng Netty, quản lý EventLoop, Channel và pipeline handler cho TCP/UDP; tránh chặn EventLoop, xử lý ByteBuf/reference counting, backpressure, TLS và kiểm thử EmbeddedChannel.

`EventLoopGroup` là tài nguyên nền tảng của một ứng dụng Netty. Nó quản lý các `EventLoop` dùng để đăng ký Channel, thực thi thao tác I/O, gọi các handler và chạy những tác vụ ngắn được lên lịch. Cách **khởi tạo**, **chia sẻ** và **dừng** group quyết định số luồng của ứng dụng, mức độ cách ly tải, thời gian triển khai lại dịch vụ và khả năng giải phóng tài nguyên sau khi dừng.

Ba lỗi thường gặp đều đến từ việc hiểu nhầm vòng đời group: tạo một `EventLoopGroup` cho mỗi client khiến số thread tăng không kiểm soát; một thành phần gọi `shutdownGracefully()` trên group đang được thành phần khác dùng khiến kết nối đang hoạt động bị ảnh hưởng; và chỉ đóng listening socket nhưng quên chấm dứt group khiến JVM tiếp tục chạy. Bài này xây dựng quy trình quản lý vòng đời từ khi tạo group đến khi mọi Channel, tác vụ và thread được thu hồi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `EventLoopGroup`, `EventLoop`, `Channel` và `EventExecutorGroup`, biết mỗi thành phần chịu trách nhiệm gì.
2. Tạo group cho TCP server/client hoặc UDP bằng API khởi tạo phù hợp của Netty 4.2 và nhận biết mẫu Netty 4.1.
3. Giải thích hai vai trò **boss** và **worker**; lựa chọn số EventLoop theo tải và giới hạn tài nguyên.
4. Chia sẻ hợp lý một group giữa nhiều Channel, nhiều server/client hoặc nhiều thành phần cùng ứng dụng.
5. Thiết lập **quyền sở hữu tài nguyên**: đối tượng nào được tạo, dùng và gọi shutdown trên group.
6. Thực hiện dừng theo thứ tự **ngừng nhận việc → xử lý/đóng kết nối → dừng EventLoopGroup → chờ termination**.
7. Dùng `shutdownGracefully(quietPeriod, timeout, unit)`, `terminationFuture()` và `ChannelFuture` đúng cách, không chặn EventLoop.
8. Xác định cách kiểm tra thread leak, task bị bỏ quên và các lỗi shutdown dưới tải thực tế.

## 2. Mô hình tài nguyên: group, loop, channel

Một group thường chứa nhiều EventLoop. Trong cấu hình thông dụng, mỗi EventLoop có một luồng chuyên trách; một EventLoop có thể phục vụ **nhiều Channel**. Sau khi Channel được đăng ký, các callback I/O của Channel thường được xử lý tuần tự trên EventLoop đã chọn, giúp giảm nhu cầu khóa trong handler có trạng thái theo Channel.

~~~mermaid
flowchart TB
    A["Ứng dụng / Lifecycle owner"] --> G["EventLoopGroup"]
    G --> E1["EventLoop 1<br/>I/O + tasks"]
    G --> E2["EventLoop 2<br/>I/O + tasks"]
    G --> E3["EventLoop N<br/>I/O + tasks"]
    E1 --> C1["Channel A<br/>Pipeline"]
    E1 --> C2["Channel B<br/>Pipeline"]
    E2 --> C3["Channel C<br/>Pipeline"]
    E3 --> C4["Channel D<br/>Pipeline"]
    E3 --> C5["Channel E<br/>Pipeline"]
~~~

| Đối tượng | Vai trò | Vòng đời và phạm vi |
| --- | --- | --- |
| `EventLoopGroup` | Tập hợp/điều phối các EventLoop; có `next()`, `register(...)`, `shutdownGracefully(...)`. | Thường sống bằng **vòng đời ứng dụng hoặc một subsystem**. |
| `EventLoop` | Thực thi các sự kiện I/O và tác vụ gắn với những Channel đã đăng ký. | Thuộc một group; Channel thường gắn ổn định với một EventLoop trong suốt vòng đời đăng ký. |
| `Channel` | TCP client connection, listening socket, UDP socket hoặc transport khác. | Có thể đóng từng Channel mà **không dừng** EventLoopGroup. |
| `ChannelPipeline` | Chuỗi codec, TLS, handler và logic nghiệp vụ của một Channel. | Gắn với Channel; có thể tiêu thụ `ByteBuf`, phát outbound write bất đồng bộ. |
| `EventExecutorGroup` | Giao diện quản lý nhiều executor và vòng đời của chúng. | `EventLoopGroup` là một loại chuyên dùng cho I/O Channel. |
| `DefaultEventExecutorGroup` | Nhóm executor có thể dùng để xử lý handler không phụ thuộc I/O transport. | Nếu do ứng dụng tạo, cần được dừng **riêng**; không thay thế `EventLoopGroup` dùng cho Channel. |

**Một Channel không tương ứng một thread.** Mô hình thông dụng là *N Channel chia sẻ M EventLoop*, với `M` thường nhỏ hơn `N` rất nhiều. Vì vậy, tạo một group mới cho mỗi request/kết nối đi ngược lại mục tiêu sử dụng mạng bất đồng bộ.

## 3. Trạng thái vòng đời cần phân biệt

~~~mermaid
flowchart LR
    A["CREATED<br/>đã khởi tạo"] --> B["RUNNING<br/>đăng ký Channel / nhận task"]
    B --> C["DRAINING<br/>ứng dụng ngừng nhận việc"]
    C --> D["SHUTTING_DOWN<br/>shutdownGracefully()"]
    D --> E["TERMINATED<br/>terminationFuture hoàn tất"]
~~~

Đây là **state machine do ứng dụng tổ chức**, không phải tên toàn bộ trạng thái nội bộ Netty. `DRAINING` là bước bạn phải xây dựng: dừng nhận kết nối mới, ngừng tạo tác vụ mới, chờ request hiện có hoặc đóng connection theo chính sách. Chỉ gọi `shutdownGracefully()` không tự hiểu thế nào là một request nghiệp vụ đã xử lý xong.

Các tín hiệu cần tách biệt:

| Kiểm tra | Điều nó thực sự nói | Điều nó không bảo đảm |
| --- | --- | --- |
| `Channel.isActive()` | Trạng thái hoạt động hiện tại của Channel. | Ứng dụng đã xử lý xong toàn bộ request hoặc peer đã nhận phản hồi. |
| `Channel.closeFuture()` | Future hoàn tất khi Channel đóng. | Các Channel khác và EventLoopGroup đã dừng. |
| `EventLoopGroup.isShuttingDown()` | Group đang trong quá trình shutdown hoặc đã shutdown. | Tất cả thread đã kết thúc ngay. |
| `EventLoopGroup.isShutdown()` | Group đã ở trạng thái shutdown theo hợp đồng executor. | Mọi thao tác nghiệp vụ đã được xác nhận bởi client. |
| `EventLoopGroup.isTerminated()` / `terminationFuture()` | Các executor do group quản lý đã chấm dứt. | Executor khác, scheduler riêng, JDBC pool, HTTP client khác cũng đã đóng. |

Một điểm quan trọng: phần lớn I/O và task chỉ bắt đầu chạy khi EventLoop thực thi. Hàm khởi tạo group là bước tạo cấu trúc quản lý; việc thread được tạo/khởi động cụ thể có thể phụ thuộc implementation và thời điểm có Channel/task. Không dùng `Thread.activeCount()` ngay sau constructor để kết luận Netty đã thiếu thread.

## 4. Khởi tạo group: Netty 4.2 so với Netty 4.1

Trong **Netty 4.2**, cách được khuyến nghị là khởi tạo `MultiThreadIoEventLoopGroup` với `IoHandlerFactory` tương ứng transport:

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;

EventLoopGroup bossGroup =
    new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
EventLoopGroup workerGroup =
    new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());
~~~

Constructor có `int nThreads` nhận số EventLoop mong muốn; bỏ tham số này để Netty chọn **mặc định của implementation**. Nhiều bản Netty còn cho phép cung cấp `ThreadFactory`, `Executor` hoặc chiến lược chọn EventLoop, nhưng không nên thay cấu hình mặc định trước khi có số liệu.

Nếu triển khai trên transport khác, cần dùng đúng cặp factory và Channel class:

| Transport | IoHandlerFactory trong Netty 4.2 | TCP server Channel | Nền tảng |
| --- | --- | --- | --- |
| Java NIO | `NioIoHandler.newFactory()` | `NioServerSocketChannel.class` | Java/JVM đa nền tảng. |
| Linux epoll | `EpollIoHandler.newFactory()` | `EpollServerSocketChannel.class` | Linux, native library và classifier phù hợp. |
| macOS/BSD kqueue | `KQueueIoHandler.newFactory()` | `KQueueServerSocketChannel.class` | Hệ điều hành và native binary phù hợp. |
| Linux io_uring | `IoUringIoHandler.newFactory()` | `IoUringServerSocketChannel.class` | Netty 4.2, Java 9+ và kernel/native hỗ trợ. |

**Không trộn transport**: EventLoopGroup với `NioIoHandler` phải đi cùng các Channel NIO tương thích; không tạo `EpollSocketChannel` rồi cố đăng ký vào NIO group. Trước khi dùng native, kiểm tra `Epoll.isAvailable()`, `KQueue.isAvailable()` hoặc `IoUring.isAvailable()` và nguyên nhân không khả dụng trên máy đích.

Trong nhiều ví dụ **Netty 4.1** bạn sẽ gặp:

~~~java
// Phổ biến trong Netty 4.1:
EventLoopGroup workerGroup = new NioEventLoopGroup();

// Netty 4.2 khuyến nghị chuyển sang:
EventLoopGroup workerGroup42 =
    new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());
~~~

`NioEventLoopGroup` và các group chuyên transport kiểu cũ đã bị **deprecated trong Netty 4.2**. Khi học từ nhiều nguồn, luôn kiểm tra phiên bản dependencies thực tế; nội dung bài này dùng API **Netty 4.2** trong các ví dụ mới.

## 5. TCP server: boss group và worker group

TCP server thường có hai công đoạn:

- **Boss group** quản lý listening `ServerSocketChannel`, tiếp nhận các sự kiện accept.
- **Worker group** nhận các Channel đã accept, quản lý đọc, ghi và callback trong pipeline của từng kết nối.

~~~mermaid
flowchart TB
    X["Client 1...N"] --> L["Listening Channel :9000"]
    B["Boss EventLoopGroup<br/>thường 1 EventLoop cho ví dụ đơn giản"] -->|OP_ACCEPT| L
    L -->|accepted Channel| W["Worker EventLoopGroup"]
    W --> W1["EventLoop A → TCP Channels"]
    W --> W2["EventLoop B → TCP Channels"]
    W --> W3["EventLoop C → TCP Channels"]
    W1 --> P["ChannelPipeline: frame / TLS / handler"]
    W2 --> P
    W3 --> P
~~~

Ví dụ cấu hình:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new MyInboundHandler());
        }
    });

ChannelFuture bindFuture = server.bind(9000);
bindFuture.addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Server đã bind thành công");
    } else {
        System.err.println("Không bind được: " + future.cause());
    }
});
~~~

Đây là cấu hình minh họa: các import và `MyInboundHandler` cần được ứng dụng cung cấp. `bind(...)` trả về future vì bind có thể bất đồng bộ. Không xem group đã khởi tạo là **server đã sẵn sàng nhận request**; readiness của service chỉ nên được công bố sau khi listening Channel đã bind thành công và các thành phần bắt buộc khác đã khởi động.

### Khi nào có thể dùng cùng một group cho cả boss và worker?

`ServerBootstrap.group(group)` cho phép một EventLoopGroup phục vụ cả hai vai trò. Cấu hình đó phù hợp với demo, một dịch vụ đơn giản hoặc workload nhỏ. Nhưng boss và worker khi đó **chia sẻ cùng ngân sách thread**; một handler xử lý chậm có thể ảnh hưởng đến tốc độ accept. Với dịch vụ production có tải đáng kể, hai group có vai trò riêng thường dễ đo và cách ly hơn.

Không phải server nào cũng cần số boss thread bằng số CPU: với ít listening sockets, **một boss EventLoop** có thể đủ, trong khi worker group xử lý nhiều kết nối và nhu cầu thực tế phải được benchmark.

## 6. TCP client và UDP dùng EventLoopGroup thế nào?

TCP client không có bước accept inbound. `Bootstrap.group(workerGroup)` chỉ cần group phục vụ Channel do client tạo:

~~~java
Bootstrap client = new Bootstrap()
    .group(workerGroup)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new MyClientHandler());
        }
    });

ChannelFuture connectFuture = client.connect("127.0.0.1", 9000);
connectFuture.addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("TCP connect failed: " + future.cause());
    }
});
~~~

Một group có thể quản lý **nhiều TCP client Channel**; không cần tạo mới mỗi lần `connect()`. Khi Channel đóng, group vẫn có thể phục vụ các client tiếp theo.

Với UDP, dùng `Bootstrap.group(...)` cùng `NioDatagramChannel` (hoặc DatagramChannel của native transport phù hợp). UDP socket gắn với EventLoop xử lý datagram đến và gửi ra; không có child Channel mới sau mỗi datagram. Mỗi datagram nhận qua pipeline có địa chỉ người gửi, và ứng dụng vẫn cần kiểm soát kích thước gói, `ByteBuf` reference counting và lưu lượng xử lý.

## 7. Chia sẻ EventLoopGroup: lợi ích và giới hạn

**Chia sẻ group** có nghĩa nhiều Bootstrap/ServerBootstrap/Channel dùng **cùng một đối tượng EventLoopGroup**. Các nhóm Channel không phải chia sẻ nội dung pipeline; chúng chia sẻ bộ executor, tài nguyên thread và năng lực xử lý I/O.

Các tình huống thường gặp:

| Cách chia sẻ | Khi nào hợp lý | Lưu ý |
| --- | --- | --- |
| Nhiều TCP Channel của cùng một client pool | Cùng transport, vòng đời chung. | Không tạo nhóm thread cho từng kết nối; quản lý reconnect, timeout và outbound queue riêng từng Channel. |
| Hai TCP server listener với cùng worker group | Cùng ứng dụng, sử dụng chung ngân sách thread I/O. | Có thể chung cả boss; nếu cần cách ly tải, tách worker group. |
| Server và outbound TCP client cùng worker group | Gateway/proxy làm cả inbound và outbound trên cùng transport. | Tải downstream chậm có thể tác động lên upstream; cần backpressure và quan sát. |
| TCP + UDP cùng NIO group | Các loại Channel đều tương thích với NIO IoHandler và chính sách vòng đời. | Theo dõi tính công bằng khi một luồng UDP datagram burst cạnh tranh với TCP. |
| Một group chia sẻ giữa nhiều component/library | Có **lifecycle owner** cấp ứng dụng và hợp đồng sử dụng rõ ràng. | Component chỉ được mượn group; không tự shutdown nó. |
| NIO và epoll/io_uring | **Không dùng chung** một IoHandlerGroup cho các Channel khác transport. | Dùng nhóm tương ứng từng transport; native có yêu cầu OS/kernel/JAR riêng. |

Chia sẻ tiết kiệm thread, memory và overhead khởi tạo; đồng thời tạo **miền ảnh hưởng chung**: một callback chặn EventLoop có thể làm trễ các kết nối khác trong group. Vì vậy, không tối ưu số group bằng mọi giá; hãy cân bằng sharing với isolation, QoS và khả năng quan sát.

### Ví dụ cùng một worker group phục vụ hai dịch vụ

~~~java
// bossGroup và workerGroup chỉ được khởi tạo MỘT lần.
ServerBootstrap apiServer = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ApiChannelInitializer());

ServerBootstrap adminServer = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new AdminChannelInitializer());

Channel apiListener = apiServer.bind(9000).sync().channel();
Channel adminListener = adminServer.bind(9001).sync().channel();
~~~

`ApiChannelInitializer` và `AdminChannelInitializer` là ví dụ các class cần tự cài; pipeline vẫn riêng cho từng accepted Channel. `bossGroup` và `workerGroup` trong cả hai Bootstrap là **cùng tham chiếu**. Khi admin server ngừng hoạt động, chỉ gọi `adminListener.close()`; việc gọi `workerGroup.shutdownGracefully()` tại đây sẽ ảnh hưởng tới API server còn sử dụng group.

## 8. Quy tắc sở hữu: ai tạo thì ai dừng?

Một kiến trúc dễ quản lý đặt việc tạo và dừng EventLoopGroup ở **composition root** (hàm `main`, một lifecycle bean hoặc đối tượng quản lý runtime của ứng dụng). Các thành phần khác nhận group qua constructor hoặc dependency injection:

~~~mermaid
flowchart LR
    O["ApplicationRuntime<br/>owns groups"] --> B["Boss group"]
    O --> W["Shared I/O worker group"]
    W --> A["ApiServer<br/>borrows"]
    W --> C["OutboundClient<br/>borrows"]
    W --> D["TelemetryDatagram<br/>borrows"]
    A --> CA["Channels / pipelines"]
    C --> CC["Channels / pipelines"]
    D --> CD["UDP Channel"]
~~~

Phân định trách nhiệm:

- **Owner** tạo group, chọn transport, số thread, tên thread, chiến lược monitoring và thời điểm shutdown. Owner cần biết mọi component đang mượn group.
- **Consumer** nhận group, đăng ký Channel và quản lý Channel do chính mình sở hữu; không shutdown group được truyền từ ngoài.
- **Shared service** đóng Channel/listener của nó khi dừng, nhưng group chỉ được owner dừng sau khi **tất cả** consumer đã hoàn thành hoặc bị rút quyền nhận công việc mới.
- Nếu một component **tự tạo group nội bộ** và không chia sẻ, component đó phải cung cấp `close()/stop()` để dừng group ở cuối vòng đời.

Không thể dựa vào `finalize()` hoặc Garbage Collector để thu hồi thread Netty. Với Spring Boot hoặc framework DI khác, cần cấu hình lifecycle/destroy hook đúng thứ tự; trong đơn vị test phải gọi cleanup rõ ràng.

## 9. Chọn số lượng EventLoop và ThreadFactory

`new MultiThreadIoEventLoopGroup(1, factory)` có một EventLoop; `new MultiThreadIoEventLoopGroup(4, factory)` yêu cầu bốn. Constructor không có `nThreads` dùng mặc định của Netty, phụ thuộc runtime và các thiết lập liên quan. Chọn số thread là bài toán đo tải, **không thể chỉ lấy số socket nhân với một hằng số**.

| Tải | Gợi ý ban đầu | Cần đo lại |
| --- | --- | --- |
| Một TCP listener, vài kết nối thử nghiệm | Boss 1, worker ít thread. | Không dành nhiều thread hơn nhu cầu thực. |
| Nhiều kết nối giữ lâu, callback I/O ngắn | Worker theo năng lực CPU, đo p95/p99 và I/O throughput. | Tăng thread không tự cải thiện tốc độ mạng. |
| UDP nhận burst lớn | Kiểm soát tốc độ xử lý và quota mỗi EventLoop. | Datagram drops, CPU saturation và queue depth. |
| Proxy/gateway vừa server vừa client | Chia sẻ group nếu cùng vòng đời và đáp ứng isolation. | Độ trễ lan truyền giữa inbound/outbound, backpressure. |
| Nhiều dịch vụ có QoS độc lập | Có thể tách group để cách ly tài nguyên. | Đổi lại tăng thread, context switching và bộ nhớ. |

Có thể đặt tên thread để quan sát dễ hơn:

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.util.concurrent.DefaultThreadFactory;

EventLoopGroup workerGroup = new MultiThreadIoEventLoopGroup(
    4,
    new DefaultThreadFactory("netty-io-workers"),
    NioIoHandler.newFactory()
);
~~~

Tên thread xuất hiện trong thread dump và log; nó không quyết định hành vi scheduling hoặc mức ưu tiên I/O. Trước khi tuning, đo CPU usage, latency, số channel active, thời gian xử lý callback, task queue và GC/direct memory.

## 10. Lên lịch tác vụ qua đúng EventLoop

`EventLoop` có thể chạy những công việc ngắn, ví dụ cập nhật trạng thái của Channel, kích hoạt phản hồi hoặc lên lịch timeout. Mỗi Channel cung cấp `channel.eventLoop()`. Trong một handler, `ctx.executor()` là executor gắn với vị trí handler; thông thường chính là EventLoop, nhưng có thể khác khi handler được gán `EventExecutorGroup` riêng.

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    ctx.executor().execute(() -> {
        if (ctx.channel().isActive()) {
            System.out.println("Sẵn sàng xử lý Channel " + ctx.channel().id());
        }
    });
    ctx.fireChannelActive();
}
~~~

Gửi tác vụ qua `ctx.executor()` giúp cập nhật state của handler đúng ngữ cảnh, tránh dùng `synchronized` tràn lan. Tuy nhiên, nếu callback đã chạy trên executor đó, việc đặt thêm task sẽ thay đổi **thời điểm thực thi** (task vào queue), vì vậy không được giả định task chạy ngay trong cùng lời gọi.

### Lên lịch timeout và hủy đúng vòng đời

~~~java
import io.netty.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

// Trong handler khi bắt đầu một bước xử lý:
ScheduledFuture<?> timeoutTask = ctx.executor().schedule(() -> {
    if (ctx.channel().isActive()) {
        ctx.close();
    }
}, 30, TimeUnit.SECONDS);

// Khi thao tác hoàn thành sớm hơn timeout:
timeoutTask.cancel(false);
~~~

Đoạn này minh họa một timeout đơn giản; trong ứng dụng thật hãy lưu future trong state theo Channel và hủy khi xử lý xong, channelInactive hoặc handlerRemoved. Không tạo scheduler thread riêng cho từng connection khi EventLoop đã cung cấp scheduled tasks. Khi group shutdown, task mới có thể bị từ chối và task đang chờ có thể không còn ý nghĩa; cần có nhánh xử lý cancellation và lỗi phù hợp.

### Tránh chặn EventLoop

Các công việc sau có thể làm nhiều Channel bị trễ:

~~~java
// Không thực hiện trong channelRead()/handler callback của EventLoop:
Thread.sleep(1_000);
someBlockingHttpClient.execute(request);
someJdbcQuery();
channelFuture.sync();       // Chờ đồng bộ ngay trên EventLoop.
channelFuture.await();
~~~

Nên dùng API bất đồng bộ và listener; với công việc blocking thật sự, chuyển sang một executor thích hợp có **giới hạn concurrency/queue** rồi phản hồi lại qua EventLoop hoặc `ctx.executor()`. `DefaultEventExecutorGroup` và thread pool ứng dụng là tài nguyên **riêng**; owner phải shutdown chúng sau khi dừng các tác vụ liên quan.

## 11. Graceful shutdown hoạt động như thế nào?

Hai API chính:

~~~java
// Yêu cầu Netty ngừng group theo chính sách mặc định:
io.netty.util.concurrent.Future<?> finished =
    workerGroup.shutdownGracefully();

// Cấu hình chi tiết:
io.netty.util.concurrent.Future<?> controlled =
    workerGroup.shutdownGracefully(2, 15, TimeUnit.SECONDS);
~~~

`shutdownGracefully(...)` **khởi động quá trình dừng và trả về future**, không đồng nghĩa mọi thread đã kết thúc trước khi phương thức trả về. Future trả về chính là kết quả theo dõi kết thúc group; cũng có thể quan sát qua `terminationFuture()`.

Ý nghĩa tham số:

| Tham số | Diễn giải | Lưu ý |
| --- | --- | --- |
| `quietPeriod` | Khoảng thời gian group cần **yên lặng, không có task mới** trước khi đi tới kết thúc graceful. | Nếu có task đến trong quiet period và được chấp nhận, khoảng yên lặng bắt đầu lại. |
| `timeout` | Giới hạn thời gian Netty chờ graceful shutdown theo cơ chế của executor, dù còn task phát sinh trong quiet period. | **Không phải lệnh cưỡng chế ngắt tức thì** một tác vụ Java đang block mãi. |
| `unit` | Đơn vị thời gian của cả quietPeriod và timeout. | Chọn giá trị có ý nghĩa với thời gian xử lý/độ trễ trong ứng dụng. |

Hai tham số phải hợp lệ; quy tắc thực tế là `0 <= quietPeriod <= timeout`. Không chọn timeout nhỏ hơn quietPeriod hoặc nghĩ rằng timeout đảm bảo các luồng bị kill cưỡng bức nếu một callback cố tình chặn vô hạn.

Nếu background code tiếp tục nộp task trong giai đoạn shutdown, quiet period có thể được reset liên tục cho đến khi giới hạn timeout có hiệu lực. Điều này cho thấy **application drain phải ngăn nguồn task mới trước khi dừng group**.

### Chờ termination: đúng và sai

~~~java
// Đúng khi ở main thread / lifecycle thread (ngoài EventLoop):
io.netty.util.concurrent.Future<?> done =
    workerGroup.shutdownGracefully(2, 15, TimeUnit.SECONDS);
done.syncUninterruptibly();
System.out.println("Worker group đã dừng");
~~~

~~~java
// Sai khi chạy trong một handler của chính group đang được shutdown:
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Không được chờ chính EventLoop này dừng trong callback của nó.
    ctx.executor().shutdownGracefully().syncUninterruptibly();
}
~~~

Đoạn "sai" chỉ minh họa anti-pattern, **không sử dụng** làm ứng dụng thật. Chờ một future phụ thuộc vào tiến trình của chính EventLoop đang chạy có thể gây deadlock hoặc lỗi do Netty ngăn chờ trong EventLoop. Tương tự, đừng gọi `closeFuture().sync()` hoặc `writeAndFlush(...).sync()` bên trong handler của cùng Channel.

Nếu muốn nhận tín hiệu **không chặn**, có thể đăng ký listener:

~~~java
workerGroup.terminationFuture().addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Netty worker group đã terminated");
    } else {
        System.err.println("Shutdown thất bại: " + future.cause());
    }
});
workerGroup.shutdownGracefully();
~~~

Listener cho phép quan sát bất đồng bộ; không nên chứa thao tác blocking hoặc cleanup kéo dài trong thread gọi listener. Thành phần cần chờ tổng thể thường là main/lifecycle thread, không phải một handler.

## 12. Thứ tự dừng an toàn cho TCP/UDP

~~~mermaid
flowchart TD
    S["Nhận tín hiệu stop / chuẩn bị deploy"] --> G["Chặn việc mới: readiness off, stop producer"]
    G --> L["Close listening Channel(s)<br/>ngừng accept mới"]
    L --> D{"Đang còn request / outbound?"}
    D -->|Có, còn ngân sách| Q["Drain request; flush phản hồi; timeout có giới hạn"]
    Q --> D
    D -->|Không hoặc quá deadline| C["Close/cleanup TCP + UDP Channel"]
    C --> W["shutdownGracefully worker I/O groups"]
    C --> B["shutdownGracefully boss I/O groups"]
    W --> T["Chờ terminationFuture của tất cả groups"]
    B --> T
    T --> O["Dừng executor khác / hoàn tất lifecycle"]
~~~

Thứ tự này là **chiến lược vận hành ở tầng ứng dụng**, không phải một lời gọi Netty tự thực hiện tất cả:

1. **Dừng phát sinh việc mới.** Đánh dấu ứng dụng đang draining, gỡ khỏi load balancer/readiness endpoint, ngừng scheduler hoặc reconnect loop không còn cần thiết. Nếu không, các luồng nghiệp vụ tiếp tục tạo task và Channel mới.
2. **Đóng các listening Channel.** Việc gọi `serverChannel.close()` ngừng chấp nhận kết nối mới trên listener đó; các child Channel đã accept thường vẫn là Channel riêng. Đợi future đóng listener nếu cần bảo đảm cổng đã ngừng nghe.
3. **Drain lưu lượng đang xử lý.** Cho các request đã nhận có thời gian kết thúc, ngừng đọc thêm request khi phù hợp, gửi phản hồi cuối và theo dõi write future. Với TLS, tuân thủ đóng kết nối và `close_notify` theo yêu cầu giao thức; không mặc định đóng socket ngay là bảo toàn mọi dữ liệu cuối.
4. **Đóng kết nối còn lại.** Dùng `ChannelGroup` để quản lý Channel thuộc dịch vụ và đóng chúng khi hết thời gian drain, đảm bảo các handler xử lý `channelInactive` và giải phóng tài nguyên.
5. **Dừng mọi EventLoopGroup do ứng dụng sở hữu.** Có thể phát tín hiệu shutdown cho boss và worker gần nhau, sau đó chờ kết thúc tất cả. Nếu có nhiều service dùng chung worker group, phải bảo đảm chúng đều đã hoàn tất trước khi shutdown.
6. **Dừng các executor và tài nguyên khác.** Ví dụ `DefaultEventExecutorGroup`, thread pool ứng dụng, timer do ứng dụng tạo, client/DB pool và pipeline telemetry; thứ tự tùy phụ thuộc của các tác vụ cuối. Không dừng một dependency khi task đang drain còn cần nó.

**Quan trọng:** `Channel.closeFuture()` chỉ xác nhận Channel đã đóng; `writeFuture` chỉ xác nhận kết quả thao tác ghi ở Netty, **không chứng minh peer đã xử lý thành công**. Giao thức cần bảo đảm xử lý phải có ACK hoặc trạng thái nghiệp vụ riêng.

## 13. Ví dụ chạy được: hai TCP listener cùng chia sẻ group, dừng rõ ràng

Ví dụ dưới đây sử dụng **Java 17 + Netty 4.2 + NIO**. Hai cổng TCP cùng sử dụng một boss group và một worker group. `ChannelGroup` theo dõi các accepted Channel, giúp đóng các kết nối đang hoạt động lúc dừng. Phần demo **đóng các client hiện có khi dừng**, không triển khai request drain có deadline; phần đó cần bổ sung theo yêu cầu giao thức.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class SharedGroupsDemo {
    public static void main(String[] args) throws IOException {
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            4, NioIoHandler.newFactory());

        // DefaultChannelGroup tự gỡ Channel khỏi group khi Channel đóng.
        ChannelGroup clients = new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
        Channel listenerA = null;
        Channel listenerB = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        clients.add(ch);
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                    ChannelHandlerContext ctx, ByteBuf msg) {
                                    // Inbound auto-release khi callback kết thúc.
                                    // Outbound phải giữ reference của msg.
                                    ctx.writeAndFlush(msg.retain());
                                }

                                @Override
                                public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                    System.err.println(cause);
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // Hai listener tạo từ MỘT ServerBootstrap, MỘT bộ group.
            listenerA = server.bind(9000).syncUninterruptibly().channel();
            listenerB = server.bind(9001).syncUninterruptibly().channel();
            System.out.println("Echo TCP :9000 và :9001. Nhấn Enter để dừng.");

            // Chỉ luồng main chờ input; không chặn các EventLoop.
            System.in.read();
        } finally {
            try {
                // 1. Ngừng accept thêm kết nối.
                if (listenerA != null) {
                    listenerA.close().syncUninterruptibly();
                }
                if (listenerB != null) {
                    listenerB.close().syncUninterruptibly();
                }

                // 2. Đóng các accepted Channel; chờ chúng đóng.
                clients.close().awaitUninterruptibly();
            } finally {
                // 3. Dù bước close có lỗi, vẫn yêu cầu dừng cả hai group.
                io.netty.util.concurrent.Future<?> workerDone =
                    workers.shutdownGracefully(2, 15, TimeUnit.SECONDS);
                io.netty.util.concurrent.Future<?> bossDone =
                    boss.shutdownGracefully(2, 15, TimeUnit.SECONDS);

                // 4. Chờ ở main thread, kể cả khi một future thất bại.
                try {
                    workerDone.syncUninterruptibly();
                } finally {
                    bossDone.syncUninterruptibly();
                }
            }
        }
    }
}
~~~

**Thử nghiệm:** biên dịch với Netty BOM/artifact phù hợp, chạy `SharedGroupsDemo`; từ hai terminal khác dùng `nc 127.0.0.1 9000` và `nc 127.0.0.1 9001`. Gửi byte ở cả hai kết nối và quan sát phản hồi; nhấn Enter trong terminal server để đóng listener, child Channel rồi shutdown cả boss/worker. Phần I/O của demo là TCP **byte stream**; chưa có framing nên không suy rằng mỗi `channelRead0` là một message ứng dụng.

**Những điểm quan trọng của ví dụ:**

- `ServerBootstrap.bind(...)` có thể dùng lại cùng cấu hình để tạo nhiều listener. Hai listener có Channel riêng nhưng **mượn cùng các group**.
- `clients.add(ch)` chỉ quản lý accepted Channel; listener được giữ riêng để ngừng accept trước khi đóng kết nối hiện tại.
- `SimpleChannelInboundHandler<ByteBuf>` tự release inbound sau callback; `msg.retain()` tăng reference count trước khi đưa chính buffer đó sang outbound. Đóng group không thay thế hợp đồng release của ứng dụng.
- Nếu bind cổng thứ hai thất bại, `finally` vẫn đóng listener đã bind, đóng client và yêu cầu dừng group. Đừng bỏ cleanup chỉ vì khởi động mới hoàn thành một nửa.
- Bất kỳ code nào phát sinh **request mới** khi demo đang dừng cũng cần được chặn trong ứng dụng thật; demo không có load balancer, readiness probe hoặc request drain.
- Khi áp dụng với TLS, thêm `SslHandler` trong pipeline và xử lý close handshake/timeout. `shutdownGracefully` không tự chứng minh TLS `close_notify` đã đến peer.

## 14. Khi muốn chia sẻ worker group với outbound client

Một gateway TCP vừa nhận kết nối client vừa tạo kết nối TCP ra backend có thể dùng:

~~~java
// workers là EventLoopGroup NIO do application owner tạo.
ServerBootstrap inboundServer = new ServerBootstrap()
    .group(boss, workers)
    .channel(NioServerSocketChannel.class)
    .childHandler(new FrontendInitializer());

Bootstrap outboundClient = new Bootstrap()
    .group(workers) // Mượn đúng group, không tự tạo một nhóm mới.
    .channel(NioSocketChannel.class)
    .handler(new BackendInitializer());
~~~

Với thiết kế này, **một worker group** quản lý Channel của frontend và backend. `FrontendInitializer` và `BackendInitializer` là các thành phần ứng dụng. Mỗi connection có pipeline, timeout và outbound buffer riêng; các Channel được chia sẻ nhóm thread chứ không chia sẻ nội dung request/response.

Nếu một backend chậm, request của frontend có thể tạo outbound queue lớn. Cần quan sát `Channel.isWritable()`, `channelWritabilityChanged()` và áp dụng backpressure giữa hai hướng thay vì chỉ tăng số EventLoop. Thông thường group xử lý tác vụ ngắn; nếu bridge handler gọi API blocking hoặc xử lý codec rất nặng, toàn bộ miền chia sẻ sẽ bị ảnh hưởng.

**Quyền sở hữu:** component outbound chỉ đóng **những Channel nó tạo ra**. Khi nó được disable hoặc reload, **không** gọi `workers.shutdownGracefully()` vì frontend server vẫn phụ thuộc vào workers. Owner của ứng dụng shutdown group sau khi frontend, outbound và các component khác đã hoàn tất.

## 15. Lỗi vòng đời và anti-pattern cần tránh

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| JVM không thoát sau khi dừng server | Chỉ đóng listener, còn worker/boss group hoặc executor khác đang chạy. | Owner gọi `shutdownGracefully()` cho mọi group, theo dõi `terminationFuture()`. |
| Số thread tăng theo số client | Tạo `new EventLoopGroup()` trong mỗi lần kết nối/request. | Tạo group theo vòng đời ứng dụng/subsystem và tái sử dụng giữa nhiều Channel. |
| API server bỗng ngừng xử lý khi tắt admin server | Admin server gọi shutdown trên group dùng chung. | Consumer chỉ đóng Channel của mình, owner ứng dụng mới shutdown group. |
| Đã gọi shutdown nhưng thread vẫn chưa dừng | `shutdownGracefully()` là bất đồng bộ, quiet period đang được reset bởi task mới, callback chặn hoặc có resource khác. | Chặn nguồn task mới, ghi nhận future và chờ từ lifecycle thread; điều tra callback blocking. |
| `RejectedExecutionException` khi reconnect/deploy | Code nộp task hoặc tạo Channel sau khi group đang shutdown. | Dùng trạng thái lifecycle để ngừng producer/reconnect trước shutdown, không reuse group đã terminated. |
| `BlockingOperationException` hoặc treo khi dừng | Gọi `sync()/await()` trên future phụ thuộc chính EventLoop đang chờ. | Dùng listener; chờ blocking chỉ ở thread quản lý ngoài EventLoop. |
| Mất dữ liệu cuối phiên | Đóng Channel ngay khi còn outbound pending hoặc không chờ giao thức ACK. | Drain request, flush/await write future bằng callback, đóng theo timeout và giao thức. |
| ByteBuf leak tăng trong lúc dừng | Handler giữ buffer hoặc task offload bị bỏ dở mà không release. | Quy định ownership, xử lý `finally`/cancel, dùng leak detector trong test. |
| epoll Channel đăng ký vào NIO group bị lỗi | IoHandler và Channel class không cùng transport. | Chọn đúng bộ group/factory/channel/native dependency. |
| Ngắt một service khiến service khác tăng latency | Các service chia sẻ EventLoopGroup, một callback làm việc quá lâu. | Quan sát per-loop latency, offload blocking work hoặc tách group để cách ly tải. |
| Shutdown lâu dù không có kết nối | Scheduled task/reconnect loop tiếp tục nộp công việc trong quiet period. | Hủy hoặc dừng scheduler/producer trước khi gọi shutdown. |
| Test chạy riêng lẻ tốt nhưng cả suite bị treo | Mỗi test tạo group riêng và bỏ quên cleanup sau exception. | Dùng `try/finally` hoặc lifecycle fixture, đợi termination ngoài EventLoop. |

**Lưu ý về tính đúng đắn:** tăng số worker thread hoặc giảm quietPeriod xuống 0 có thể rút ngắn thời gian dừng trong một kịch bản, nhưng không sửa nguyên nhân backlog, callback blocking hoặc thiếu chính sách drain. Tùy chỉnh cần dựa trên điều kiện vận hành và phép đo thực tế.

## 16. Kiểm thử vòng đời và khả năng dừng

`EmbeddedChannel` hữu ích để kiểm tra thứ tự handler, framing/codec, sự kiện channelInactive và ByteBuf reference counting mà không mở socket. Tuy vậy, nó **không chứng minh** một nhóm thread I/O thật đã shutdown, hoặc một `ServerBootstrap` đã dừng accept.

Bộ kiểm thử tích hợp tối thiểu nên gồm:

1. **Start:** bind một hoặc nhiều cổng (ưu tiên port do OS tự chọn trong test), kiểm tra bind future thành công và client kết nối thật được.
2. **Sharing:** tạo hai server dùng cùng worker group, ngừng server A rồi xác nhận server B vẫn phục vụ request.
3. **Stop under load:** đang có client truyền dữ liệu thì bật draining, ngừng accept, chờ phản hồi có deadline, đóng child Channel và shutdown group.
4. **Failure halfway:** cố bind một cổng đang dùng, kiểm tra listener đã bind trước đó và mọi group thuộc owner vẫn được cleanup.
5. **No new work after stop:** đảm bảo không có reconnect/scheduled task nào tiếp tục tạo kết nối trên group đang shutdown.
6. **Termination:** kiểm tra `terminationFuture()` của boss, worker và các executor khác đã kết thúc; so thread dump trước/sau một số vòng start-stop để phát hiện thread leak.

Ví dụ kiểm tra hoàn tất shutdown ngoài EventLoop:

~~~java
// Mã kiểm thử/lifecycle thread:
io.netty.util.concurrent.Future<?> done =
    group.shutdownGracefully(1, 10, TimeUnit.SECONDS);
boolean terminated = done.awaitUninterruptibly(20, TimeUnit.SECONDS);
if (!terminated || !group.isTerminated()) {
    throw new AssertionError("EventLoopGroup chưa kết thúc đúng hạn");
}
if (!done.isSuccess()) {
    throw new AssertionError("EventLoopGroup shutdown thất bại", done.cause());
}
~~~

Thời gian chờ ở đây là giới hạn của **kiểm thử**; `timeout` của Netty và thời gian thực mà JVM cần kết thúc là các khái niệm khác nhau. Nếu test thất bại, thu thập thread dump, trạng thái Channel, task queue và handler đang chạy trước khi kết luận Netty bị leak.

### Quan sát trong môi trường vận hành

| Tín hiệu | Tại sao hữu ích |
| --- | --- |
| Thời gian `bind()` / `connect()` | Xác nhận thời gian khởi động và khả năng I/O thực tế. |
| Số Channel đang active, số listener | Biết đã ngừng accept và đã drain hết kết nối hay chưa. |
| p95/p99 thời gian xử lý handler | Phát hiện một handler giữ EventLoop quá lâu. |
| EventLoop pending tasks / scheduled tasks | Tìm queue tích tụ, reconnect loop và nguyên nhân shutdown bị kéo dài. |
| `Channel.isWritable()`, pending outbound bytes | Nhận diện backpressure và dữ liệu đang chờ gửi khi draining. |
| `isShuttingDown()` và `terminationFuture()` | Phân biệt đã yêu cầu stop với đã dừng xong. |
| Số thread có tên Netty còn sống | Giúp phát hiện ứng dụng quên dừng một group hoặc executor riêng. |

Không dựa vào một chỉ số riêng lẻ. Ví dụ, số Channel đang active về 0 vẫn chưa bảo đảm toàn bộ task của group đã chạy xong; ngược lại, group terminated cũng không tự xác nhận một message đã được peer xử lý ở tầng nghiệp vụ.

## 17. Tình huống thực tế và câu hỏi tự kiểm tra

**Tình huống A — HTTP/TCP gateway có API và admin listener.** Hai server chạy cùng tiến trình, cùng transport NIO. Chọn một boss group và một worker group dùng chung nếu mức tải phù hợp. Khi admin listener cần restart, chỉ đóng/rebind Channel của admin; không shutdown worker group vốn đang xử lý request của API server.

**Tình huống B — ứng dụng có 20.000 TCP connection giữ lâu.** Không tạo 20.000 thread hoặc 20.000 group. Sử dụng một hoặc vài worker group với số EventLoop được đo theo CPU/network, giữ callback ngắn, theo dõi số byte pending và latency theo Channel. Nếu có nhiệm vụ nặng, offload có giới hạn.

**Tình huống C — container nhận SIGTERM và có 30 giây để dừng.** Ngừng readiness, đóng listener, drain request với thời hạn ngắn hơn deadline của container, đóng kết nối còn lại, sau đó `shutdownGracefully` từng group và chờ termination. Không đặt quiet period/timeout sao cho cộng dồn vượt ngân sách shutdown của tiến trình; luôn có kế hoạch dừng khi drain quá hạn.

**Tình huống D — client library tự tạo group nhưng cũng nhận group từ host.** Nếu host truyền group vào, library chỉ **mượn**, không shutdown group trong `client.close()`. Nếu library tự tạo vì host không cung cấp, library là **owner** và phải dừng group khi client được đóng. Chính sách này cần thể hiện rõ trong API và tài liệu.

**Bài tập thực hành:**

1. Từ `SharedGroupsDemo`, đổi hai TCP server sang hai port do OS chọn, in `localAddress()` và kiểm tra đóng listener A vẫn cho phép client gửi/nhận qua listener B.
2. Thêm một TCP client dùng `Bootstrap.group(workers)` để chia sẻ worker group với server. Thử đóng client rồi kiểm tra server vẫn hoạt động; sau đó dùng runtime owner dừng toàn bộ.
3. Thêm một `ScheduledFuture` timeout theo Channel, hủy khi Channel đóng và quan sát thời gian `shutdownGracefully` trước/sau khi hủy.
4. Chủ động gây lỗi `bind()` ở listener thứ hai, bảo đảm `finally` đóng listener thứ nhất và tất cả group được dừng.
5. Dùng client đọc chậm để tạo outbound pending; triển khai deadline drain, theo dõi write future và hạn chế tạo dữ liệu mới khi shutdown.
6. So sánh hai cấu hình: một group chung cho hai listener và hai group tách biệt. Đo thread count, latency và hành vi khi handler ở một listener cố tình chặn (chỉ thực hiện trong môi trường test).

**Câu hỏi kiểm tra nhanh:**

1. **EventLoopGroup có một thread cho mỗi Channel không?** Không. Một EventLoop thường xử lý nhiều Channel.
2. **Đóng `Channel` có tự shutdown `EventLoopGroup` không?** Không; nhóm có thể tiếp tục phục vụ các Channel khác.
3. **Có nên tạo group mới mỗi lần `Bootstrap.connect()`?** Không, trừ khi thật sự cần vòng đời/cách ly riêng và chủ động quản lý shutdown.
4. **Nếu hai dịch vụ cùng mượn group, dịch vụ nào được shutdown group?** Owner cấp ứng dụng, sau khi mọi consumer đã dừng.
5. **`shutdownGracefully()` trả về nghĩa là đã dừng xong chưa?** Chưa; cần theo dõi future/`terminationFuture()`.
6. **Quiet period để làm gì?** Chờ một khoảng không có task mới trước khi group đi tới kết thúc graceful, trong giới hạn timeout.
7. **Có thể gọi `shutdownGracefully().sync()` từ `channelRead(...)` của cùng group không?** Không; việc chờ blocking có thể deadlock hoặc khiến EventLoop không xử lý được tác vụ cần thiết.
8. **Dừng group có bảo đảm peer đã nhận mọi ByteBuf không?** Không; phải xử lý write future, application ACK và quyền sở hữu buffer theo giao thức.

**Tiêu chí hoàn thành:** Bạn có thể xác định owner của mỗi group, chọn đúng cặp transport–IoHandler–Channel, chạy được hai listener chia sẻ group, dừng một listener mà không làm ảnh hưởng listener còn lại, và thực hiện shutdown từ lifecycle thread với readback `terminationFuture()`/`isTerminated()`.

## 18. Tài liệu tham khảo chính thức

- [Netty 4.2 — `EventLoopGroup`](https://netty.io/4.2/api/io/netty/channel/EventLoopGroup.html) và [`EventLoop`](https://netty.io/4.2/api/io/netty/channel/EventLoop.html): cách đăng ký Channel, chọn EventLoop và phạm vi của chúng.
- [Netty 4.2 — `MultiThreadIoEventLoopGroup`](https://netty.io/4.2/api/io/netty/channel/MultiThreadIoEventLoopGroup.html): constructor, số EventLoop và IoHandlerFactory theo transport.
- [Netty 4.2 — `EventExecutorGroup`](https://netty.io/4.2/api/io/netty/util/concurrent/EventExecutorGroup.html): `shutdownGracefully`, quiet period, timeout và termination future.
- [Netty 4.2 — `Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html), [`ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html), [`ChannelGroup`](https://netty.io/4.2/api/io/netty/channel/group/ChannelGroup.html): đóng Channel, theo dõi future và quản lý nhiều kết nối.
- [Netty 4.2 Migration Guide](https://netty.io/wiki/netty-4.2-migration-guide.html): API `MultiThreadIoEventLoopGroup` thay cho các group theo transport bị deprecated trong 4.2.
- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): `ServerBootstrap`, `Bootstrap`, EventLoopGroup và trình tự shutdown trong ví dụ server/client.

> **Nguyên tắc ghi nhớ:** EventLoopGroup là tài nguyên **có chủ sở hữu và vòng đời**, không phải tiện ích tạo tùy ý cho từng Channel. Khởi tạo theo transport, chia sẻ có kiểm soát, dừng nguồn công việc trước, đóng Channel đúng giao thức và chỉ xác nhận shutdown khi các future kết thúc.
