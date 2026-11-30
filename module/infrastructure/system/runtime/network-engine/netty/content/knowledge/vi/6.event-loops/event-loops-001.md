# Một EventLoop quản lý nhiều Channel như thế nào

Trong Netty, **một `EventLoop` có thể quản lý hàng trăm hoặc hàng nghìn `Channel` mà không tạo một thread riêng cho từng kết nối**. Thay vì chờ từng socket một cách tuần tự hoặc dùng một thread bị chặn ở mỗi socket, EventLoop đợi thông báo I/O của nhiều channel, xử lý những channel đang sẵn sàng, chạy tác vụ đã xếp lịch rồi quay lại chờ sự kiện tiếp theo.

Đó là nền tảng của mô hình **Reactor** mà module `RUNTIME_NETWORK_ENGINE_NETTY` sử dụng để xây dựng client/server bất đồng bộ. Hiểu vòng lặp này giúp bạn thiết kế handler không chặn, quản lý `ByteBuf` đúng vòng đời, phối hợp codec, backpressure và TLS, đồng thời hiểu vì sao một thao tác chậm trên **một kết nối** có thể làm chậm **nhiều kết nối khác**.

## 1. Mô hình cốt lõi: multiplexing, không phải một thread cho mỗi socket

Giả sử server có ba kết nối TCP:

- `Channel A`: client đang gửi vài byte.
- `Channel B`: client không gửi gì, vẫn giữ kết nối.
- `Channel C`: client cần ghi tiếp phản hồi sau khi bộ đệm socket có chỗ.

Với mô hình **một thread trên mỗi kết nối**, ba thread có thể chờ các socket tương ứng. Với Netty sử dụng NIO transport, một thread thuộc `NioEventLoop` dùng cơ chế **I/O multiplexing** của Java NIO để biết socket nào sẵn sàng.

~~~text
                MỘT WORKER NIO EVENTLOOP
             ┌─────────────────────────────┐
             │ Thread: nioEventLoop-1      │
             │                             │
             │  Selector                   │
             │  ├── Channel A: readable    │
             │  ├── Channel B: not ready   │
             │  └── Channel C: writable    │
             │                             │
             │  I/O events + task queue    │
             └──────────────┬──────────────┘
                            │
               ┌────────────┴─────────────┐
               ▼                          ▼
        pipeline Channel A         pipeline Channel C
        channelRead(...)           xử lý write pending
               │
        handler ứng dụng

        Channel B không có I/O sẵn sàng:
        EventLoop không cần chờ riêng cho B.
~~~

EventLoop xử lý các sự kiện của từng channel theo lượt trên thread mà nó quản lý. Khi `Channel B` đang rảnh, việc chờ B không chiếm một thread riêng. Khi B có dữ liệu, nó được đánh thức qua cơ chế readiness và được xử lý ở một lượt của vòng lặp.

**Ba điều cần phân biệt:**

1. **Một EventLoop → nhiều Channel:** đúng trong mô hình vận hành thông thường; mỗi EventLoop được thiết kế để quản lý nhiều channel.
2. **Một Channel → một EventLoop tại một thời điểm:** channel được đăng ký với một EventLoop, thông thường giữ nguyên EventLoop đó trong suốt vòng đời đăng ký.
3. **Một EventLoop → một thread thực thi sự kiện tại một thời điểm:** các callback I/O của những channel gắn với loop được tuần tự hóa trên thread đó theo mặc định; không có nghĩa toàn hệ thống chỉ có một thread, hay một channel không bao giờ được tác vụ từ thread khác truy cập.

Tính chất thứ ba giúp đơn giản hóa **trạng thái riêng cho một channel**, nhưng không khiến trạng thái dùng chung giữa nhiều channel trở nên thread-safe. Đặc biệt, nếu pipeline có handler gắn với `EventExecutorGroup` riêng, callback của handler đó có thể chạy trên executor khác.

## 2. EventLoop, EventLoopGroup, Channel và Selector liên hệ ra sao?

| Thành phần | Vai trò | Ai quản lý? |
| --- | --- | --- |
| `Channel` | Đại diện một kết nối TCP, socket UDP, listening socket hoặc một transport khác | Netty cung cấp abstraction, ứng dụng quyết định cách sử dụng |
| `EventLoop` | Điều phối I/O và các tác vụ liên quan cho những channel được đăng ký với loop | Netty |
| `EventLoopGroup` | Tập EventLoop, chọn EventLoop khi đăng ký channel và quản lý vòng đời các loop | Netty, ứng dụng cấu hình quy mô |
| `NioEventLoop` | EventLoop của NIO transport, thường có một `Selector` để theo dõi nhiều Java NIO channel | Netty |
| `ChannelPipeline` | Chuỗi handler nhận các sự kiện đọc/ghi, lỗi và trạng thái kết nối | Netty điều phối; ứng dụng cấu hình handler, thứ tự và logic |
| `ChannelHandlerContext` | Ngữ cảnh của một handler trong pipeline, hỗ trợ truyền event, ghi dữ liệu và truy cập executor | Netty |
| `ChannelFuture` | Kết quả của thao tác bất đồng bộ như bind, connect, write, close | Netty cung cấp; ứng dụng xử lý kết quả |

Với NIO transport, EventLoop dùng `Selector` để theo dõi readiness thay vì gọi `read()` chặn tại mỗi socket. Java NIO sử dụng `SelectionKey` để biểu diễn các sự kiện như `OP_ACCEPT`, `OP_READ`, `OP_WRITE`. Netty quản lý chi tiết đăng ký key, chọn channel sẵn sàng và thực hiện đọc/ghi để handler chỉ cần xử lý callback đã được nâng lên mức cao hơn.

Không nên đồng nhất toàn bộ Netty với `Selector`: các transport như epoll/kqueue hoặc in-memory `EmbeddedChannel` có cách thực thi khác. Mô hình “EventLoop quản lý nhiều Channel” vẫn là điểm chung quan trọng, còn chi tiết theo dõi I/O phụ thuộc transport.

### Tại sao cần cả boss và worker EventLoop?

Trong TCP server điển hình, `ServerBootstrap` sử dụng **boss EventLoopGroup** để xử lý listening channel (chủ yếu là accept) và **worker EventLoopGroup** để xử lý những child channel đã được accept:

~~~text
                        ServerBootstrap
                              │
               listening Channel (cổng 9000)
                              │
                       boss EventLoop
                         accept TCP
                              │
                 child Channels A, B, C, D ...
                              │
                      đăng ký với worker
                              │
                     worker EventLoopGroup
                           /       \
                          ▼         ▼
                  worker Loop 1   worker Loop 2
                  ├── Channel A   ├── Channel B
                  └── Channel C   └── Channel D
                       │               │
                  pipeline A/C     pipeline B/D
~~~

Sơ đồ minh họa một **cách phân bố khả dĩ**; phân công thực tế phụ thuộc số worker và chiến lược chọn EventLoop của group. Khi một child channel được đăng ký, Netty gán nó vào một worker EventLoop. Channel đó không cần sở hữu thread riêng. Một worker có thể nhận thêm nhiều child channel khác.

Boss/worker là cách tổ chức thông thường của server dùng `ServerBootstrap`. Với client dùng `Bootstrap`, ứng dụng thường chỉ cần nhóm EventLoop phục vụ các connection chủ động tạo ra.

## 3. Một vòng chạy của EventLoop thực sự làm gì?

Ở mức ý tưởng, EventLoop phải phối hợp **hai nhóm công việc**:

1. **I/O readiness:** xử lý connect/accept/read/write của các channel đã đăng ký.
2. **Tác vụ trong hàng đợi:** chạy `execute(...)`, các tác vụ có lịch `schedule(...)` và các tác vụ nội bộ cần thực thi trên đúng EventLoop.

Có thể hình dung phiên bản giản lược:

~~~java
// PSEUDOCODE: mô hình ý tưởng, không phải mã nguồn Netty.
while (!shutdown) {
    waitForIoReadinessOrPendingTasks();

    for (Channel channel : channelsWithReadyIo) {
        processNonBlockingIo(channel);
        // Có thể kích hoạt channelRead(), channelActive(),
        // channelWritabilityChanged(), ... trong pipeline.
    }

    runPendingTasksWithConfiguredBudget();
    runDueScheduledTasksAsAppropriate();
}
~~~

**Thứ tự và ngân sách chạy I/O/task cụ thể không cố định như pseudocode trên**: các phiên bản và transport của Netty có chiến lược phân phối thời gian, tối ưu hóa và xử lý wake-up riêng. Ý chính là một vòng lặp có thể xử lý nhiều channel **từng lượt**, xen kẽ việc thực hiện task thay vì dành trọn thread để chờ một channel.

Một ví dụ theo dòng thời gian:

| Thời điểm giả định | Trạng thái | Công việc của cùng EventLoop |
| --- | --- | --- |
| `t0` | A có dữ liệu | Đọc một số byte từ A, đẩy vào pipeline A |
| `t1` | B vẫn im lặng | Không cần gọi handler của B khi không có event |
| `t2` | C có thể ghi | Tiếp tục flush dữ liệu outbound còn chờ của C |
| `t3` | Task của A đã được xếp lịch | Chạy callback/tác vụ khi đến lượt |
| `t4` | B gửi dữ liệu | Đọc dữ liệu mới của B, gọi pipeline B |

Bảng chỉ biểu diễn **các lượt có thể xảy ra**, không cam kết thứ tự hoặc độ trễ cụ thể. Hệ điều hành có thể báo nhiều channel cùng sẵn sàng; Netty vẫn thực thi callbacks của từng channel theo trình tự trên cùng thread. Không có cam kết một channel được cấp một số mili giây cố định hay có ưu tiên công bằng tuyệt đối.

### Tại sao một lần đọc không tương ứng một thông điệp?

EventLoop đọc **byte** từ TCP socket khi socket sẵn sàng. TCP không lưu ranh giới giữa các lời gọi ghi của client. Một lượt `channelRead()` có thể chứa nửa bản tin hoặc nhiều bản tin. Pipeline cần frame decoder, ví dụ `LengthFieldBasedFrameDecoder`, trước khi đưa dữ liệu lên handler nghiệp vụ.

`channelReadComplete()` thông báo một chu kỳ đọc đã kết thúc, **không** có nghĩa đã đọc đủ một request. EventLoop quyết định khi nào đọc; giao thức ứng dụng quyết định khi nào một message hoàn chỉnh.

## 4. Vì sao Netty tránh được một thread cho mỗi connection?

Trong Java NIO thuần, bạn có thể tự xây vòng lặp `Selector.select()`, duyệt selected keys, gọi `read()`/`write()`, quản lý hàng đợi gửi chưa hết và trạng thái connection. Netty làm những công việc nền tảng đó và biểu diễn kết quả qua `Channel`, `ChannelFuture`, `ChannelPipeline`.

Giả sử 10.000 TCP connection đang mở nhưng chỉ một tỷ lệ nhỏ gửi dữ liệu tại một thời điểm:

- Với thread-per-connection, số thread rất lớn có thể tiêu thụ bộ nhớ stack và chi phí lập lịch đáng kể.
- Với EventLoop, một số lượng nhỏ worker thread có thể quan sát nhiều connection và chỉ xử lý socket có I/O sẵn sàng.
- Thời gian xử lý I/O của một EventLoop vẫn là **tài nguyên hữu hạn**. Nếu tất cả kết nối gửi dữ liệu liên tục, một worker vẫn có thể bị bão hòa.

Không có công thức “một EventLoop luôn phục vụ đúng N kết nối”. Năng lực thực tế phụ thuộc kích thước payload, lưu lượng, công việc của handler, codec/TLS, số core CPU, hệ điều hành, bộ nhớ và các chính sách quản lý tải.

## 5. Ví dụ thực hành: một worker EventLoop phục vụ nhiều client

Đoạn Java sau sử dụng Netty 4.x với **1 boss thread** và **1 worker EventLoop**. Mục tiêu cố ý là làm rõ mô hình chia sẻ: mở nhiều kết nối TCP đến cổng 9000 và quan sát rằng các child channel được điều phối bởi **cùng worker EventLoop**.

Server trả lại **các byte đã nhận** (echo), không cố diễn giải mỗi `channelRead0()` là một thông điệp hoàn chỉnh. Với giao thức ứng dụng thực, hãy bổ sung framing/codec thích hợp.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class SharedEventLoopEchoServer {

    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup bossGroup = new NioEventLoopGroup(1);
        NioEventLoopGroup workerGroup = new NioEventLoopGroup(1);

        try {
            Channel server = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            // Một handler instance mới cho mỗi Channel.
                            ch.pipeline().addLast(new EchoHandler());
                        }
                    })
                    .bind(9000)
                    .sync()                 // Chỉ main thread đợi bind.
                    .channel();

            System.out.println("Echo server listening on port 9000");
            server.closeFuture().sync();     // Chỉ main thread đợi đóng.
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            Channel channel = ctx.channel();

            System.out.printf(
                    "active channel=%s loop=%s thread=%s%n",
                    channel.id().asShortText(),
                    channel.eventLoop(),
                    Thread.currentThread().getName());

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {

            // Netty gọi handler này trên worker EventLoop mặc định.
            // retainedDuplicate tăng reference count: outbound giữ
            // được buffer sau khi SimpleChannelInboundHandler tự
            // release msg gốc khi callback kết thúc.
            ctx.writeAndFlush(msg.retainedDuplicate())
                    .addListener(future -> {
                        if (!future.isSuccess()) {
                            ctx.close();
                        }
                    });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Trong production cần ghi log theo chính sách hệ thống.
            ctx.close();
        }
    }
}
~~~

**Khi chạy thử:** tạo nhiều kết nối TCP độc lập đến `localhost:9000` bằng client bất kỳ. Mỗi kết nối có `ChannelId` khác nhau; phần thông tin `loop` và tên worker thread được in ra giống nhau (với cấu hình một worker). Nếu thay bằng `new NioEventLoopGroup(2)`, nhiều channel có thể phân bố lên hai worker; không vì vậy mà mỗi channel có thread riêng.

Trong ví dụ, `System.out.printf(...)` chỉ dùng để quan sát bằng tay. Ghi log/console đồng bộ với tần suất cao cũng có thể ảnh hưởng EventLoop; với hệ thống thật nên sử dụng logging thích hợp và tránh thao tác I/O chặn trong handler.

### Điểm kỹ thuật của ví dụ echo

- Mỗi `SocketChannel` có `ChannelPipeline` riêng và một `EchoHandler` riêng, nên không cần chia sẻ trạng thái handler giữa các client.
- `channelActive()` chạy sau khi channel active; `ctx.fireChannelActive()` cho phép event tiếp tục đi tới inbound handler kế tiếp.
- `SimpleChannelInboundHandler<ByteBuf>` mặc định tự **release** message khi `channelRead0()` kết thúc. `retainedDuplicate()` tạo buffer chia sẻ nội dung nhưng có thêm một reference để gửi outbound; **không** release thủ công bản outbound vừa giao cho Netty.
- `writeAndFlush()` không chờ socket viết xong bằng cách chặn thread; nó trả về `ChannelFuture` để theo dõi hoàn tất thao tác ghi.
- `bind().sync()` và `closeFuture().sync()` được gọi ở **main thread** nên hợp lệ để tổ chức vòng đời demo. Không đưa các lời gọi chờ đó vào `channelRead0()` hoặc callback EventLoop.

## 6. Thread affinity: tại sao trạng thái của một Channel thường dễ quản lý?

Với pipeline mặc định không gán executor phụ, handler inbound của cùng một channel thường chạy trên **EventLoop thread đã đăng ký channel đó**. Các event `channelActive`, `channelRead`, `channelInactive` vì thế được thực thi tuần tự trên thread của EventLoop, giúp tránh việc hai callback I/O của cùng channel đồng thời sửa trạng thái local.

~~~text
Worker EventLoop: một thread
  │
  ├── channelRead(A) ──► cập nhật stateA
  │
  ├── channelRead(C) ──► cập nhật stateC
  │
  ├── task của A ──────► cập nhật stateA
  │
  └── channelRead(B) ──► cập nhật stateB

Các callback trong sơ đồ không chạy song song trên cùng worker.
~~~

Tuy nhiên, cần hiểu phạm vi:

- **State riêng mỗi Channel:** một handler mới cho mỗi channel và callback chạy trên EventLoop giúp tránh nhiều race condition nội bộ.
- **State chia sẻ giữa Channel A và B:** nếu chúng ở **hai EventLoop khác nhau**, hai thread có thể truy cập cùng map/counter; vẫn cần thiết kế đồng bộ hoặc cấu trúc dữ liệu concurrent.
- **Task từ thread khác:** callback của database, HTTP client hoặc executor có thể chạy ngoài EventLoop. Không được tùy tiện sửa state riêng của handler từ thread đó.
- **Handler có executor riêng:** nếu thêm handler bằng `pipeline.addLast(executorGroup, handler)`, callback của handler có thể chạy ở thread khác. Không suy luận mọi callback trong mọi pipeline đều chạy trên cùng worker thread.

Để cập nhật trạng thái channel trên EventLoop gốc khi một kết quả bất đồng bộ đến từ thread khác:

~~~java
// Ví dụ đặt trong callback hoàn tất của một tác vụ bất đồng bộ.
// response và error do kết quả nghiệp vụ cung cấp.
ctx.channel().eventLoop().execute(() -> {
    if (!ctx.channel().isActive()) {
        return; // Connection đã đóng trong lúc chờ.
    }

    if (error != null) {
        ctx.close();
        return;
    }

    ctx.writeAndFlush(response);
});
~~~

Đây là **đoạn minh họa** đặt trong handler có `ctx` và biến kết quả `response/error` phù hợp. `execute(...)` **xếp task** để EventLoop thực hiện khi đến lượt; nó không tạo worker thread mới và không biến phần code bên trong thành xử lý bất đồng bộ tự động. Tác vụ đưa vào EventLoop phải **nhanh**, tránh I/O chặn hoặc tính toán dài.

Netty cũng hỗ trợ gửi thao tác ghi từ thread khác, nhưng đưa phần **đọc/ghi trạng thái của ứng dụng theo connection** về cùng EventLoop làm quy tắc ownership rõ ràng hơn.

## 7. Một handler chặn có thể làm chậm nhiều Channel

Giả sử A và B cùng thuộc một worker EventLoop:

~~~text
Thời gian giả định    EventLoop đang làm gì?
0 ms                  channelRead(A)
5 ms                  handler A gọi database đồng bộ
5 - 505 ms            EventLoop bị chặn, B không được xử lý I/O
505 ms                handler A kết thúc
510 ms                EventLoop tiếp tục xử lý channelRead(B)
~~~

Dù B không liên quan đến request của A, B vẫn bị chậm vì callback của A giữ **thread chung**. Những nguyên nhân phổ biến:

- `Thread.sleep()`, đọc file lớn hoặc JDBC blocking trong `channelRead()`.
- `Future.sync()`/`await()` bên trong EventLoop, nhất là khi chờ một task cũng cần cùng EventLoop để hoàn tất.
- Mã hóa/giải mã hoặc nén dữ liệu rất lớn trên thread I/O mà không có giới hạn.
- Vòng lặp CPU dài, thao tác khóa tranh chấp hoặc logging đồng bộ mất nhiều thời gian.

**Mẫu xử lý phù hợp:** decode/validate nhẹ trên EventLoop, chuyển tác vụ chặn/nặng sang **executor có giới hạn**, rồi đưa kết quả ngắn trở lại EventLoop hoặc ghi phản hồi theo hợp đồng thread-safety của Netty.

~~~text
channelRead(A) trên EventLoop
       │
       ├── kiểm tra input, giới hạn in-flight
       │
       └── submit tới bounded business executor
                   │
                   ├── truy vấn DB / xử lý nặng
                   │
                   └── completion callback
                               │
                               └── EventLoop.execute(...)
                                         │
                                     writeAndFlush()
~~~

**Chú ý:** `EventLoop.execute(...)` không phải cơ chế offload. Nếu đặt tác vụ chặn vào chính EventLoop queue, bạn chỉ trì hoãn điểm nghẽn. Hàng đợi của business executor và số request in-flight phải có giới hạn; nếu không, việc chuyển việc nặng sang nơi khác có thể làm hệ thống hết bộ nhớ khi tải cao. Response hoàn thành không đúng thứ tự request cũng cần correlation ID hoặc chính sách đảm bảo thứ tự của giao thức.

## 8. I/O readiness, hàng đợi outbound và backpressure

Một EventLoop có thể phục vụ nhiều channel vì I/O của mỗi channel là **không chặn** ở transport phù hợp. Điều đó không có nghĩa mỗi lời gọi `writeAndFlush()` có thể ngay lập tức đẩy hết dữ liệu vào socket hoặc bên nhận luôn theo kịp.

Ví dụ peer của Channel C đọc chậm:

1. Ứng dụng tạo phản hồi và gọi `writeAndFlush()`.
2. Netty cố gắng ghi; nếu transport chưa ghi hết, dữ liệu còn lại được quản lý trong outbound buffer của channel.
3. EventLoop tiếp tục xử lý các channel và task khác; khi socket có thể ghi tiếp, Netty tiếp tục xử lý phần outbound pending.
4. Nếu ứng dụng vẫn tạo message nhanh hơn peer nhận, bộ đệm và hàng đợi có thể tăng.

**Netty cung cấp cơ chế, ứng dụng quyết định chính sách:**

| Công cụ | Ý nghĩa | Ứng dụng cần làm |
| --- | --- | --- |
| `Channel.isWritable()` | Trạng thái khả năng xếp thêm dữ liệu theo watermark và các điều kiện transport nội bộ | Giảm hoặc dừng producer khi false |
| `WriteBufferWaterMark` | Ngưỡng cao/thấp của pending outbound bytes trong Channel | Chọn ngưỡng và khống chế các hàng đợi **ngoài** Netty |
| `channelWritabilityChanged()` | Callback khi trạng thái writable thay đổi | Khôi phục/giảm tốc gửi theo chính sách |
| `ChannelConfig.setAutoRead(false)` | Ngừng các lần đọc tự động tiếp theo từ transport | Điều khiển nhu cầu inbound, nhớ khôi phục đọc hoặc `read()` đúng thời điểm |
| Frame decoder có giới hạn | Ngăn giữ frame bất thường quá dài | Chọn kích thước hợp đồng, xử lý lỗi frame |
| `IdleStateHandler` | Phát idle event dựa trên timeout cấu hình | Quyết định heartbeat hay đóng kết nối |

Ví dụ handler phản ứng khi writable thay đổi:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    boolean writable = ctx.channel().isWritable();

    // Đây là chính sách do ứng dụng triển khai:
    // writable == false: tạm dừng / hạn chế producer.
    // writable == true: xem xét tiếp tục producer.
    updateProducerState(ctx.channel(), writable);

    super.channelWritabilityChanged(ctx);
}
~~~

`updateProducerState(...)` là hàm ứng dụng cần tự viết. Watermark không tự dừng một Kafka consumer, database stream hay request producer nằm ngoài Netty. Một `isWritable() == true` cũng **không** chứng minh peer đã xử lý dữ liệu; nếu cần xác nhận nghiệp vụ, phải có phản hồi ở tầng giao thức.

**Về tính công bằng:** do một EventLoop xử lý nhiều channel, callback lâu hoặc lượng task lớn có thể khiến sự kiện từ channel khác chờ đến lượt. Hệ thống nên đo EventLoop lag, độ dài hàng đợi, băng thông, độ trễ handler và mức tiêu thụ bộ nhớ; không được giả định việc phân bổ CPU hoàn toàn công bằng giữa mọi channel.

## 9. Kiểm thử: EmbeddedChannel kiểm được gì về EventLoop?

`EmbeddedChannel` giúp kiểm thử handler, pipeline, `ByteBuf` ownership và tác vụ xếp lịch **mà không mở socket thật**. Với `EchoHandler` của server trên, kiểm thử sau xác nhận byte nhận được được trả ra và buffer outbound được release đúng trách nhiệm:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class SharedEventLoopEchoServerTest {

    @Test
    void echoByteBufVaGiaiPhongBufferOutbound() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new SharedEventLoopEchoServer.EchoHandler());

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                    "hello", StandardCharsets.UTF_8));

            ByteBuf echoed = channel.readOutbound();
            assertNotNull(echoed);
            try {
                assertEquals("hello",
                        echoed.toString(StandardCharsets.UTF_8));
            } finally {
                echoed.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test trên **không** chứng minh một `NioEventLoop` có thể điều phối nhiều socket cùng lúc, vì `EmbeddedChannel` có in-memory event loop và không sử dụng một `Selector` TCP thật. Nó chỉ kiểm chứng logic handler. Để xác thực trực tiếp cấu trúc chia sẻ EventLoop, cần **integration test** chạy server thật với `NioEventLoopGroup(1)`, mở nhiều connection đồng thời, rồi xác nhận các child channel có cùng tham chiếu `eventLoop()`. Để đo hiệu năng hoặc phát hiện callback chặn, phải chạy load test/soak test dưới lưu lượng đại diện.

Có thể bổ sung test cho `channelInactive()`, lỗi write future, read phân mảnh và gộp nhiều byte, các tác vụ trả kết quả sau khi channel đã đóng và giới hạn bộ nhớ khi peer nhận chậm.

## 10. Các hiểu lầm cần tránh

| Hiểu lầm | Giải thích đúng |
| --- | --- |
| “Mỗi Channel có một thread.” | Nhiều channel thường chia sẻ một EventLoop thread. |
| “Một EventLoop xử lý nhiều Channel song song trên cùng thread.” | Callback được xử lý **xen kẽ theo lượt**, không song song thật trên cùng thread. |
| “Channel nào cũng phải được đọc ở mỗi vòng lặp.” | Chỉ xử lý I/O khi có readiness hoặc tác vụ/đọc chủ động tương ứng. |
| “Một channel gắn với một EventLoop nên mọi dữ liệu đều thread-safe.” | State chia sẻ và callback từ executor khác vẫn cần kiểm soát concurrency. |
| “Đưa việc nặng vào `EventLoop.execute` là offload.” | Task vẫn chạy trên EventLoop và có thể chặn các channel khác. |
| “`channelReadComplete()` nghĩa là đủ một request.” | TCP là luồng byte; cần framing theo protocol. |
| “`writeAndFlush` đã xong là client đã xử lý xong.” | Write future khác với ACK nghiệp vụ từ peer. |
| “Có watermark thì bộ nhớ không thể tăng.” | Hàng đợi ứng dụng, inbound buffer và tác vụ đang chạy vẫn cần giới hạn. |
| “Thêm worker EventLoop vô hạn sẽ tăng throughput.” | CPU, chi phí chuyển ngữ cảnh, nghiệp vụ và mạng có thể là điểm nghẽn khác. |

### Tình huống thực tế: 5.000 kết nối TCP

Một dịch vụ nhận dữ liệu định kỳ từ 5.000 thiết bị. Phần lớn thiết bị im lặng nhiều giây, thỉnh thoảng mới gửi frame nhị phân. Netty có thể dùng một worker `EventLoopGroup` gồm số thread tương đối nhỏ để quản lý hàng nghìn `Channel`: EventLoop chỉ xử lý các connection xuất hiện I/O, sau đó decoder ráp frame và chuyển giao tác vụ nghiệp vụ.

Thiết kế đúng đòi hỏi:

- Đặt frame decoder với giới hạn byte để không diễn giải một lần `channelRead()` như một message.
- Xử lý nhẹ và nhanh trên EventLoop; offload lưu trữ, kiểm tra chữ ký tốn CPU hoặc database blocking sang executor/async API phù hợp.
- Đặt giới hạn request in-flight, timeout và hàng đợi; điều tiết producer khi outbound không writable.
- Xác định ownership `ByteBuf` khi chuyển sang tác vụ khác và giải phóng đúng thời điểm.
- Dùng TLS/`SslHandler` khi giao thức cần mã hóa, nhưng vẫn phải cấu hình chứng chỉ, quyền truy cập và quy tắc phiên.
- Kiểm thử `EmbeddedChannel` cho logic pipeline, test socket thật cho vòng đời, rồi đo số lượng connection và EventLoop lag khi tải tăng.

**Câu hỏi tự kiểm tra:** Server có 2 worker EventLoop và 1.000 child TCP Channel. Có phải 1.000 callback `channelRead()` sẽ đồng thời chạy trên 1.000 thread? **Không.** Theo cách cấu hình thông thường, mỗi child channel gắn với một trong hai worker EventLoop. Các callback I/O của nhiều child channel sẽ được xử lý theo lượt trên hai worker thread, trừ khi ứng dụng chủ động cấu hình các executor khác cho handler.

**Ghi nhớ:** Một EventLoop phục vụ nhiều Channel bằng cách **theo dõi I/O multiplexing và điều phối callback/tác vụ trên một thread của loop**. Netty quản lý Selector/transport, đăng ký channel, pipeline và outbound I/O. Ứng dụng phải giữ handler ngắn, tránh chặn EventLoop, quản lý `ByteBuf`/backpressure, cấu hình framing và đo tải thực tế để nhiều kết nối có thể chia sẻ tài nguyên một cách ổn định.
