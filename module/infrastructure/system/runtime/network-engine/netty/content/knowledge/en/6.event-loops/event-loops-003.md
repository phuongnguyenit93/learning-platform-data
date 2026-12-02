# Sự kiện I/O, hàng đợi tác vụ và tác vụ hẹn giờ

Trong chương **EventLoop** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, ba nhóm công việc thường gặp trên một luồng EventLoop là **sự kiện I/O**, **các tác vụ được đưa vào hàng đợi** và **tác vụ được hẹn giờ**. Hiểu sự phối hợp của chúng giúp xây dựng client/server bất đồng bộ với Netty, xử lý đúng `Channel` và pipeline handler, đặt timeout/heartbeat, kiểm soát backpressure và tránh làm nghẽn nhiều kết nối chỉ vì một callback chạy quá lâu.

Một `EventLoop` trong Netty vừa tham gia theo dõi I/O của các `Channel` đăng ký với nó, vừa triển khai giao diện executor để chạy `Runnable` và các công việc có thời hạn. **Một EventLoop có thể phục vụ nhiều Channel, nhưng công việc chạy trên luồng EventLoop đó không thể đồng thời chiếm chính luồng ấy.** Vì vậy, task “ngắn và không chặn” là một yêu cầu kiến trúc, không đơn thuần là mẹo tối ưu.

## 1. Mục tiêu học tập và mô hình tư duy

Sau bài học, người học có thể:

1. Nêu ví dụ về sự kiện I/O từ Channel và phân biệt chúng với một `Runnable` do ứng dụng gửi vào executor.
2. Giải thích `eventLoop.execute(...)`, `eventLoop.schedule(...)` và những biến thể chạy định kỳ.
3. Chỉ ra nơi callback pipeline, task queue và timer được thực thi trong cấu hình Netty mặc định.
4. Phân tích vì sao task dài làm chậm I/O và vì sao timer không phải bộ hẹn giờ thời gian thực với độ chính xác tuyệt đối.
5. Viết TCP server có xử lý inbound message, task trì hoãn và heartbeat có thể hủy khi Channel đóng.
6. Kiểm thử và chẩn đoán các tác vụ của EventLoop, đồng thời tránh lỗi liên quan đến `ByteBuf`, thread safety và backpressure.

Trong Netty 4.x, `EventLoop` mở rộng năng lực của `EventExecutor`. Một EventLoop được kết hợp với các Channel đã đăng ký; handler mặc định trong `ChannelPipeline` thường sử dụng chính EventLoop ấy để nhận sự kiện. Transport NIO có thể dùng `Selector` để nhận biết readiness trên nhiều socket. Epoll/kqueue sử dụng cơ chế khác ở hệ điều hành nhưng vẫn cung cấp khái niệm EventLoop và các API task/timer tương tự.

```mermaid
flowchart TB
    OS["Socket / cơ chế I/O của OS"] --> IO["I/O ready events"]
    PRODUCER["Ứng dụng, thread khác, Netty internals"] --> TASK["Task queue: execute(Runnable)"]
    CLOCK["Thời điểm đến hạn"] --> SCHED["Scheduled tasks: schedule(...)"]
    IO --> LOOP["Một EventLoop thread"]
    TASK --> LOOP
    SCHED --> LOOP
    LOOP --> PIPE["ChannelPipeline / handler callbacks"]
    LOOP --> APP["Công việc ngắn của ứng dụng"]
    LOOP --> TIMER["Timeout / heartbeat callback"]
```

Sơ đồ thể hiện **ba nguồn công việc** hội tụ về một executor, không hứa hẹn thứ tự xử lý cứng giữa I/O, task thường và task đã tới hạn. Quyết định lập lịch cụ thể phụ thuộc implementation Netty, tình trạng I/O, số lượng task và thời gian chạy callback.

## 2. Sự kiện I/O: Channel có việc để xử lý

### 2.1. Từ dữ liệu mạng đến callback trong pipeline

Trong Java NIO, một selector giúp EventLoop nhận biết những socket **có khả năng** thực hiện thao tác I/O, như đọc, ghi, chấp nhận kết nối hoặc hoàn tất connect. “Ready” không đồng nghĩa một message ứng dụng đã đầy đủ, cũng không bảo đảm một thao tác sau đó luôn xử lý được mọi dữ liệu mà ứng dụng mong muốn.

Với TCP server, diễn tiến thường gặp:

```mermaid
sequenceDiagram
    participant CL as TCP Client
    participant OS as Socket / transport
    participant EL as Netty EventLoop
    participant PL as ChannelPipeline
    CL->>OS: Kết nối TCP
    OS->>EL: Sự kiện accept / đăng ký child Channel
    EL->>PL: channelRegistered, channelActive
    CL->>OS: Gửi byte
    OS-->>EL: Socket có dữ liệu để đọc
    EL->>PL: channelRead(ByteBuf / message)
    EL->>PL: channelReadComplete
    PL->>EL: writeAndFlush(response)
    EL->>OS: Ghi dữ liệu ra socket khi có thể
    OS-->>CL: Byte phản hồi
```

Một vài callback cần hiểu chính xác:

| Callback/sự kiện | Khi nào thường xuất hiện? | Điều **không** được suy ra |
| --- | --- | --- |
| `channelRegistered` | Channel được đăng ký với EventLoop | Không đồng nghĩa kết nối đã active |
| `channelActive` | Channel trở thành active | Không bảo đảm peer đã gửi thông điệp |
| `channelRead` | Netty chuyển một inbound message qua pipeline | Không đồng nghĩa một TCP packet bằng một request |
| `channelReadComplete` | Hoàn tất một lượt xử lý đọc | Không đồng nghĩa EOF hay kết thúc frame |
| `channelWritabilityChanged` | Trạng thái writable của Channel thay đổi | Không phải xác nhận peer đã nhận/đọc dữ liệu |
| `channelInactive` | Channel không còn active | Không có nghĩa mọi task ứng dụng tự tạo đã tự hủy |
| `exceptionCaught` | Ngoại lệ được truyền qua pipeline | Không nhất thiết mọi lỗi I/O đều đi qua một handler duy nhất |

Netty đọc socket rồi đưa dữ liệu vào `ChannelPipeline`. Với TCP, byte có thể được gom hoặc chia khác với các lần `write()` của bên gửi. Vì vậy muốn handler nhận từng request đúng ranh giới phải có codec/framing như `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder`.

### 2.2. I/O event không đồng nghĩa tạo thread mới

Khi mười Channel cùng có dữ liệu, EventLoop có thể phải phục vụ nhiều sự kiện trong các vòng xử lý kế tiếp. Netty **không tạo một platform thread mới cho từng `channelRead`**. Các callback mặc định của những Channel cùng EventLoop được phục vụ lần lượt bởi luồng EventLoop đó.

Ví dụ: Channel A, B, C dùng chung EventLoop. Nếu xử lý `channelRead` của A mất 300 ms, callback của B/C có thể phải chờ, dù byte của chúng đã đến socket. Điều tương tự áp dụng cho task `execute` và timer đến hạn trên cùng EventLoop.

**Tính tuần tự có phạm vi:** Nếu handler được đăng ký với một `EventExecutorGroup` riêng, `ctx.executor()` có thể khác `ctx.channel().eventLoop()`. Khi đó callback của handler có thể chạy trên executor riêng; đừng khẳng định mọi handler của mọi pipeline luôn chạy trên I/O thread. Các ví dụ bên dưới dùng cấu hình mặc định nếu không ghi chú khác.

## 3. Hàng đợi tác vụ: `execute(Runnable)`

`EventLoop` có API của executor. Ứng dụng có thể đưa công việc vào hàng đợi để EventLoop chạy khi tới lượt:

```java
EventLoop ioLoop = ctx.channel().eventLoop();

ioLoop.execute(() -> {
    // Chạy trên EventLoop của Channel khi task được phục vụ.
    if (ctx.channel().isActive()) {
        ctx.writeAndFlush("queued response\n");
    }
});
```

Ở đây `ctx` là `ChannelHandlerContext` còn hiệu lực và pipeline đã có outbound encoder cho `String`. Tác vụ chỉ ghi một message ngắn và kiểm tra Channel đang active.

Điểm quan trọng:

- `execute(...)` **gửi công việc cho executor**, không tạo một thread mới và không làm công việc song song trên cùng EventLoop.
- Task có thể được gửi từ **một thread khác**. Nếu nó cần thay đổi trạng thái sở hữu bởi EventLoop, việc tập trung cập nhật trạng thái trong callback của EventLoop giúp tránh race.
- Lời gọi `execute` thành công nghĩa là task được nhận để thực thi theo hợp đồng executor, **không bảo đảm task đã hoàn tất trước khi phương thức trả về**.
- Task có thể bị từ chối khi executor đang shutdown hoặc không thể nhận việc. Ứng dụng cần thiết kế vòng đời và xử lý từ chối khi điều này có thể xảy ra.
- Nếu task tự ném ngoại lệ, chính sách xử lý ngoại lệ thuộc executor/đoạn code chạy task; không được mặc định ngoại lệ trong một `Runnable` luôn tới `exceptionCaught` của một handler cụ thể.

### 3.1. Khi nào dùng `ctx.executor()` thay cho `channel.eventLoop()`?

`ctx.executor()` là executor gắn với **handler context**; `channel.eventLoop()` là executor phục vụ **I/O của Channel**.

```java
boolean isIoThread = ctx.channel().eventLoop().inEventLoop();
boolean isHandlerThread = ctx.executor().inEventLoop();
```

| Trường hợp | Executor phù hợp | Lý do |
| --- | --- | --- |
| Pipeline mặc định, muốn cập nhật Channel state nhẹ | `channel.eventLoop()` hoặc `ctx.executor()` | Thường là cùng một EventLoop |
| Handler được offload bằng `DefaultEventExecutorGroup` | `ctx.executor()` cho trạng thái riêng của handler | Giữ logic thuộc handler chạy trên đúng executor đã đăng ký |
| Muốn bảo đảm thao tác trên state chỉ sở hữu bởi I/O EventLoop | `channel.eventLoop()` | Không dựa vào giả định executor của handler cũng là I/O thread |
| Phải làm JDBC blocking / tác vụ CPU nặng | Executor nghiệp vụ riêng với giới hạn | `execute()` vào **chính EventLoop** vẫn làm nghẽn I/O |

Không gọi `eventLoop.execute(() -> Thread.sleep(1000))` rồi cho rằng đã “offload”. `Runnable` vẫn chạy trên cùng thread EventLoop và sẽ chặn nhiều Channel trong thời gian ngủ.

### 3.2. Thứ tự: điều gì được bảo đảm, điều gì không?

Các callback/task chạy trên **cùng một executor đơn luồng** sẽ không thực thi chồng lên nhau trên hai luồng của chính executor đó. Đây là một nền tảng quan trọng để quản lý trạng thái theo Channel.

Nhưng không nên biến điều này thành những khẳng định quá mức:

- Các task `execute` do một thread gửi nối tiếp được đưa vào queue theo thứ tự gửi, nhưng task có thể xen kẽ với I/O hoặc scheduled tasks theo chiến lược của implementation.
- Khi **nhiều thread** đồng thời submit task, ứng dụng không được giả định thứ tự nghiệp vụ nếu chưa tự tạo sequence hoặc cơ chế tuần tự hóa.
- Một timer đã tới hạn không được hứa chạy **trước** mọi I/O callback khác hay đúng tại một nanosecond đã chọn.
- Gửi `writeAndFlush` từ nhiều thread không có nghĩa dữ liệu ra socket mang “thứ tự theo timestamp ở thread nguồn” mà ứng dụng mong muốn. Khi cần, đưa tất cả lệnh thay đổi state và sắp message vào một điểm sở hữu duy nhất.

Ví dụ hai task cập nhật cùng bộ đếm trên EventLoop:

```java
final class SessionState {
    long nextSequence;
}

// Ví dụ giả định sessionState chỉ được truy cập trên ioLoop.
ioLoop.execute(() -> sessionState.nextSequence++);
ioLoop.execute(() -> sessionState.nextSequence++);
```

Nếu hai submit được thực hiện tuần tự từ cùng một nơi, callback của executor không đồng thời tranh chấp biến `nextSequence`. Nhưng nếu một thread khác đọc biến trực tiếp, hoặc nhiều EventLoop khác cùng sử dụng state đó, vẫn có rủi ro dữ liệu và visibility. **Thread confinement** chỉ có hiệu lực khi tất cả đường truy cập thực sự tuân thủ cùng phạm vi executor.

## 4. Tác vụ hẹn giờ: `schedule(...)` và task định kỳ

EventLoop hỗ trợ lập lịch, thường dùng cho timeout, heartbeat, retry delay, kiểm tra trạng thái hoặc bảo trì nhẹ:

```java
ScheduledFuture<?> future = ctx.executor().schedule(
    () -> {
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush("timeout check\n");
        }
    },
    2, TimeUnit.SECONDS
);
```

`ScheduledFuture<?>` thuộc `java.util.concurrent`, `TimeUnit` cũng nằm trong gói đó. `schedule(..., 2, SECONDS)` yêu cầu **không thực thi trước thời hạn tương đối** theo hợp đồng lập lịch thông thường; nó **không** bảo đảm callback chạy chính xác sau 2,000 ms. Khi EventLoop bận, thực thi thực tế có thể trễ hơn.

### 4.1. Ba cách phổ biến

| API | Ý nghĩa | Tình huống |
| --- | --- | --- |
| `schedule(task, delay, unit)` | Chạy một lần sau thời gian trễ được chỉ định | Timeout một request, trì hoãn retry |
| `scheduleAtFixedRate(task, initialDelay, period, unit)` | Lịch định kỳ theo mốc nhịp cố định (fixed rate) | Kiểm tra/heartbeat tuần hoàn với nhịp dự kiến |
| `scheduleWithFixedDelay(task, initialDelay, delay, unit)` | Lịch lượt sau dựa trên lúc lượt trước kết thúc và khoảng nghỉ | Bảo trì nhẹ, polling khoảng cách sau mỗi lượt |

Hai loại task định kỳ không tạo các lần chạy đồng thời của **cùng một periodic task** trên một EventLoop đơn luồng. Nếu một lượt chạy lâu, lần kế tiếp có thể đến trễ; không được giả định hệ thống có khả năng “bù thời gian đã mất” mà không ảnh hưởng công việc khác.

**Không tạo tác vụ lặp vô hạn không kiểm soát:** Nếu callback timeout/retry cứ lập lịch thêm task mới mà không có giới hạn, số lượng scheduled tasks và trạng thái giữ trong closure có thể tăng dần. Dùng một handle `ScheduledFuture` có thể hủy, và hủy nó khi không còn cần.

### 4.2. Hủy timer là một phần của vòng đời Channel

`ScheduledFuture.cancel(false)` yêu cầu hủy các lần thực thi chưa bắt đầu theo hợp đồng của Future. `false` có nghĩa không yêu cầu ngắt luồng đang chạy. Vì timer và callback `channelInactive` thường dùng cùng executor của pipeline mặc định, xử lý chúng theo vòng đời Channel giúp giảm race; tuy nhiên nếu có executor khác hoặc tác vụ đã bắt đầu, vẫn cần kiểm tra trạng thái trước khi xử lý kết quả.

Ví dụ điển hình:

```java
private ScheduledFuture<?> heartbeat;

@Override
public void channelActive(ChannelHandlerContext ctx) {
    heartbeat = ctx.executor().scheduleAtFixedRate(
        () -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush("ping\n");
            }
        },
        5, 5, TimeUnit.SECONDS);
    ctx.fireChannelActive();
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    if (heartbeat != null) {
        heartbeat.cancel(false);
        heartbeat = null;
    }
    ctx.fireChannelInactive();
}
```

Đoạn này là **một phần handler**, giả định `StringEncoder` đã có trong pipeline và đã import `ScheduledFuture`, `TimeUnit`. Heartbeat ở đây là **giao thức text minh họa**, không phải gói TCP keepalive hoặc HTTP/2 PING. Với production, cần xác định định dạng ping/pong, điều kiện coi peer còn sống, timeout, hạn mức gửi và xử lý kết nối chậm.

### 4.3. Deadline và idle timeout khác nhau

- **Idle timeout:** đóng hoặc cảnh báo khi Channel không có hoạt động đọc/ghi trong một khoảng thời gian. Có thể dùng `IdleStateHandler`.
- **Request deadline:** một request phải hoàn tất trong tổng thời gian cho phép, dù dữ liệu đến từng phần liên tục; cần gắn timer với request/operation.
- **Retry delay:** hẹn thực hiện lại sau khi lỗi; phải giới hạn số lần, thời hạn tổng và thêm backoff/jitter khi nhiều client có thể retry cùng lúc.
- **Heartbeat:** định kỳ gửi dấu hiệu hoạt động và kiểm tra phản hồi theo giao thức; timer gửi ping **không tự xác nhận** remote còn sống.

Nếu chỉ cần phát hiện **Channel không có inbound data** trong khoảng thời gian cho trước, dùng handler có sẵn thường rõ ràng hơn việc tự quản lý nhiều ScheduledFuture:

```java
ch.pipeline()
  .addLast("idle", new IdleStateHandler(
      30, 0, 0, TimeUnit.SECONDS))
  .addLast("idle-action", new ChannelInboundHandlerAdapter() {
      @Override
      public void userEventTriggered(
              ChannelHandlerContext ctx, Object evt)
              throws Exception {
          if (evt instanceof IdleStateEvent
                  && ((IdleStateEvent) evt).state()
                      == IdleState.READER_IDLE) {
              ctx.close();
          } else {
              super.userEventTriggered(ctx, evt);
          }
      }
  });
```

Cần import các lớp trong `io.netty.handler.timeout` và `ChannelInboundHandlerAdapter`. Timeout ở đây dựa trên thời gian **không có sự kiện đọc dữ liệu** ở tầng handler; nó không giải quyết mọi kiểu chậm nghiệp vụ hoặc request nhỏ giọt. Đặt `IdleStateHandler` đúng vị trí trong pipeline theo tiêu chí hoạt động mà ứng dụng cần đo.

## 5. Ví dụ hoàn chỉnh: I/O, task queue và timer trên một TCP server

Chương trình sau dùng **Netty 4.x**, mở TCP server tại `127.0.0.1:9003`, nhận mỗi dòng text làm một request. Nó minh họa ba loại công việc:

1. Khi nhận dòng text, `channelRead0` được kích hoạt qua I/O/pipeline.
2. Một `Runnable` được gửi vào `ctx.executor().execute(...)` để ghi phản hồi.
3. Timer định kỳ phát heartbeat, và một timer một lần gửi thông báo trì hoãn sau request gần nhất.

Mã dùng một handler mới cho mỗi Channel và hủy scheduled tasks khi Channel inactive. Những tác vụ rất ngắn; ví dụ không thực hiện JDBC, truy cập file blocking hoặc tính toán dài trên EventLoop.

```java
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
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class EventLoopWorkDemo {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("handler", new WorkHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9003)
                .sync()        // Chờ trên main, không ở EventLoop callback.
                .channel();

            System.out.println("Listening on 127.0.0.1:9003");
            server.closeFuture().sync();
        } finally {
            worker.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class WorkHandler
            extends SimpleChannelInboundHandler<String> {

        private ScheduledFuture<?> heartbeat;
        private ScheduledFuture<?> lastDelay;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            trace("ACTIVE", ctx);

            // Định kỳ hẹn việc ngắn, chạy trên executor của handler.
            heartbeat = ctx.executor().scheduleAtFixedRate(() -> {
                if (ctx.channel().isActive()) {
                    trace("HEARTBEAT", ctx);
                    ctx.writeAndFlush("heartbeat\n")
                        .addListener(
                            ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
                }
            }, 5, 5, TimeUnit.SECONDS);

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            trace("IO READ: " + message, ctx);

            // Minh họa task queue; trong production có thể ghi trực tiếp
            // vì callback này vốn đã chạy trên đúng EventLoop.
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    trace("QUEUED TASK", ctx);
                    ctx.writeAndFlush("echo: " + message + "\n")
                        .addListener(
                            ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
                }
            });

            // Giữ chỉ một timer "thông báo cho request gần nhất".
            if (lastDelay != null) {
                lastDelay.cancel(false);
            }
            lastDelay = ctx.executor().schedule(() -> {
                if (ctx.channel().isActive()) {
                    trace("DELAYED TASK", ctx);
                    ctx.writeAndFlush("after 200ms: " + message + "\n")
                        .addListener(
                            ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
                }
            }, 200, TimeUnit.MILLISECONDS);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (heartbeat != null) {
                heartbeat.cancel(false);
                heartbeat = null;
            }
            if (lastDelay != null) {
                lastDelay.cancel(false);
                lastDelay = null;
            }
            trace("INACTIVE", ctx);
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }

        private static void trace(
                String label, ChannelHandlerContext ctx) {
            System.out.printf("%-18s channel=%s thread=%s inIoLoop=%s%n",
                label,
                ctx.channel().id().asShortText(),
                Thread.currentThread().getName(),
                ctx.channel().eventLoop().inEventLoop());
        }
    }
}
```

Ví dụ cần những dependency Netty tương thích (như cách quản lý `netty-all` hoặc các module Netty tương ứng trong build). Tất cả tên lớp dùng trong ví dụ thuộc Netty 4.x và JDK thông dụng.

Nếu môi trường có trình TCP text client `nc`:

```bash
nc 127.0.0.1 9003
hello
world
```

Phản hồi dự kiến khi gửi `hello` (thứ tự hiển thị giữa heartbeat và các thông điệp khác phụ thuộc thời điểm gửi):

```text
echo: hello
after 200ms: hello
heartbeat
```

**Cách đọc hành vi:**

- `IO READ` được log khi một dòng hoàn chỉnh vượt qua `LineBasedFrameDecoder` và `StringDecoder`.
- `QUEUED TASK` chạy khi EventLoop phục vụ Runnable. Lời gọi `execute` **không** tăng số thread I/O.
- `DELAYED TASK` có thể xuất hiện **sau khoảng 200 ms hoặc muộn hơn**. Nếu client gửi dòng mới trước khi timer cũ chạy, `cancel(false)` yêu cầu bỏ nhiệm vụ trì hoãn trước đó; chỉ giữ timer gần nhất.
- `HEARTBEAT` xuất hiện theo nhịp dự kiến 5 giây, không phải đồng hồ có độ chính xác tuyệt đối. Khi Channel đóng, `channelInactive` hủy timer heartbeat và timer còn lại.
- Vì handler dùng executor mặc định, log các loại việc của cùng Channel thường có `inIoLoop=true` và cùng tên worker thread.
- `ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE` cho phép chuyển lỗi ghi thành sự kiện exception trong pipeline, để `exceptionCaught` có thể đóng kết nối.

**Giới hạn mô hình:** Server dùng line protocol đơn giản, chưa có giới hạn connection tổng, TLS, xác thực, quota outbound hay cơ chế nhận pong. Một peer cố ý gửi nhanh có thể tạo nhiều task và nhiều write; demo đã hủy timer cũ nhưng vẫn cần kiểm soát tốc độ đọc/ghi nếu ứng dụng đưa vào vận hành.

## 6. Dòng thời gian: I/O và task không có thứ tự tuyệt đối

Giả sử một Channel vừa gửi dòng vào thời điểm gần với lúc heartbeat đến hạn. Có hai loại công việc:

```text
Thời gian                  t0        t1           t2
                            │         │            │
Socket:                  [bytes đến]  │            │
Task queue:                 │     [echo Runnable]   │
Timer:                      │         │      [heartbeat due]
                            ▼         ▼            ▼
EventLoop:             channelRead  queued task   heartbeat
```

Đây là **một lịch thực thi có thể xảy ra**. Nếu EventLoop đang bận, heartbeat có thể được xử lý trước hay sau những task khác tùy cách chúng được đưa vào và cơ chế lập lịch. Không suy ra từ thứ tự trên hình rằng Netty hứa luôn xử lý I/O trước task queue, hay task queue trước timer.

Một vài nguyên tắc thiết kế thực tế:

1. Nếu hai thao tác **phải có thứ tự**, đặt chúng vào cùng logic có trình tự rõ ràng, hoặc duy trì sequence number và điều kiện hoàn thành thay vì suy diễn thứ tự do sự kiện bên ngoài.
2. Nếu timer phục vụ timeout của request, kiểm tra trạng thái request **ngay lúc timer chạy**; request có thể đã hoàn tất, bị hủy hoặc Channel đã đóng.
3. Nếu reply được gửi từ kết quả của một pool bên ngoài, hãy xác định **ai sở hữu state, ai bảo đảm thứ tự và ai giải phóng buffer** khi completion xảy ra.
4. Các callback dài làm chậm tất cả nhóm công việc trên cùng executor; việc tăng timeout có thể che triệu chứng nhưng không xử lý được nút thắt gốc.

## 7. Vì sao một tác vụ blocking ảnh hưởng cả I/O lẫn timer?

Giả sử worker EventLoop phục vụ 2.000 Channel. Handler của một Channel thực hiện `Thread.sleep(500)`, `Future.get()`, JDBC blocking hoặc tính toán CPU liên tục trong 500 ms.

```mermaid
sequenceDiagram
    participant A as Channel A
    participant EL as Một EventLoop thread
    participant B as Channel B
    participant TIMER as Timer trên EventLoop
    A->>EL: channelRead: bắt đầu blocking 500 ms
    Note over EL: EventLoop bị chiếm
    B-->>EL: Byte đã đến socket, cần đọc
    TIMER-->>EL: Scheduled task tới hạn
    EL->>EL: Blocking trả về
    EL->>B: Đọc và chạy pipeline khi tới lượt
    EL->>TIMER: Chạy timer muộn
```

Ảnh hưởng nhìn thấy được có thể gồm độ trễ request tăng, heartbeat trễ, timeouts xuất hiện muộn, write completion chậm và task queue dài. **Không thể sửa vấn đề bằng cách gọi `ctx.executor().execute(() -> blockingCall())`** nếu `ctx.executor()` vẫn là EventLoop.

### 7.1. Cách cô lập công việc chậm

Một thiết kế điển hình:

```text
EventLoop
  nhận dữ liệu → decode frame → kiểm tra quota
                             │
                             ▼
                 bounded business executor
                  JDBC blocking / CPU nặng
                             │
                      completion callback
                             │
                             ▼
           đưa state update về EventLoop khi cần
                             │
                      writeAndFlush
```

Executor nghiệp vụ cần số worker, số task chờ và chính sách từ chối có giới hạn. Một pool có queue vô hạn có thể đổi hiện tượng “chặn EventLoop” thành “ngập bộ nhớ/độ trễ”. Khi Channel đóng hoặc request timeout, cần xác định cách bỏ kết quả cũ, giảm inflight và giải phóng buffer.

Ví dụ **mẫu một phần**, giả định `businessPool` là `Executor` đã được giới hạn, `legacyService` và `request` là đối tượng tồn tại bên ngoài:

```java
// Được gọi khi đang ở EventLoop:
try {
    CompletableFuture
        .supplyAsync(() -> legacyService.query(request), businessPool)
        .whenComplete((result, error) -> {
            // Callback có thể chạy trên businessPool.
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return;
                }
                if (error != null) {
                    ctx.fireExceptionCaught(error);
                } else {
                    ctx.writeAndFlush(encodeResult(result));
                }
            });
        });
} catch (RejectedExecutionException overloaded) {
    // Áp dụng chính sách overload: trả lỗi/đóng/tạm ngừng đọc...
}
```

Đây **không phải ví dụ Java hoàn chỉnh có thể copy chạy**: cần thêm import, định nghĩa kiểu kết quả, timeout/cancellation và bảo đảm quyền sở hữu dữ liệu. Nếu result là `ByteBuf` hoặc message outbound có tài nguyên reference-counted, phải xử lý đường Channel đóng, lỗi hoặc từ chối để tránh leak.

Một lựa chọn khác là gán handler cho `DefaultEventExecutorGroup` khi thêm vào pipeline, nhưng các thread đó vẫn có giới hạn và các callback của handler sẽ chạy ở `ctx.executor()` khác với I/O EventLoop. Chỉ offload đúng công việc cần offload, và đo tải trước khi đưa toàn bộ pipeline sang executor khác.

## 8. Số lượng task, fairness và backpressure

EventLoop cần phục vụ cả Channel I/O lẫn task/timer. Vì thế **task queue của EventLoop cũng là một nguồn áp lực tài nguyên**. Một ứng dụng liên tục enqueue Runnable mà nhanh hơn tốc độ EventLoop chạy sẽ tích lũy công việc, giữ tham chiếu đến message/Channel và làm tăng độ trễ.

| Nguồn áp lực | Triệu chứng | Cách điều tiết |
| --- | --- | --- |
| Inbound của một client quá nhanh | Handler decode tốn CPU, xử lý các Channel khác trễ | Giới hạn frame, quota theo client, tạm ngừng đọc có kiểm soát |
| Outbound khi peer đọc chậm | Write buffer tăng, `isWritable()` chuyển false | Theo dõi `channelWritabilityChanged`, giảm tốc độ sản xuất message |
| `execute(...)` quá nhiều task | Queue dài, tăng tail latency, giữ nhiều closure | Giới hạn số tác vụ/inflight, gộp task hợp lý, từ chối có kiểm soát |
| `schedule(...)` tạo task không hủy | Timer giữ reference, memory và số callback tăng | Hủy `ScheduledFuture` theo vòng đời; tránh lập lịch trùng |
| Callback timer làm việc nặng | Lỡ nhịp heartbeat, chậm I/O | Timer chỉ kiểm tra/điều phối việc ngắn; offload phần nặng |
| Executor nghiệp vụ bị nghẽn | Completion chậm, app tích lũy pending requests | Bounded queue, timeout, circuit breaker và load shedding |

### 8.1. Backpressure ở tầng socket và ứng dụng

Netty cung cấp công cụ điều tiết:

- `channel.isWritable()` phản ánh trạng thái writable theo cơ chế write buffer/watermark; **không** bảo đảm peer đã đọc dữ liệu.
- `channelWritabilityChanged()` thông báo thay đổi khả năng ghi; có thể dùng để tạm ngưng nguồn tạo outbound message.
- `channel.config().setAutoRead(false)` có thể dừng tự động phát lệnh đọc; khi sẵn sàng mới bật lại hoặc chủ động gọi `read()`. Nó không ngăn byte đã gửi ngoài mạng hay kernel buffer lập tức biến mất.
- Đối với Reactive Streams ở tầng Reactor Netty/WebFlux, tín hiệu demand như `request(n)` hỗ trợ điều tiết publisher; không vì thế mà bỏ qua quota socket, giới hạn buffer hoặc request deadline.

Tránh hai cực đoan: để EventLoop xử lý khối lượng vô hạn, hoặc tạm tắt `autoRead` nhưng không bao giờ bật lại. Luôn định nghĩa điều kiện trở lại trạng thái đọc bình thường và bảo vệ trường hợp Channel đóng khi công việc đang chờ.

### 8.2. `setIoRatio(...)` có phải nút thần kỳ?

Một số EventLoop implementation như `NioEventLoop` trong Netty 4.x có cơ chế phân bổ thời gian I/O và task, và `NioEventLoopGroup` cung cấp cấu hình liên quan như `setIoRatio(...)`. Đây là tham số triển khai/scheduling, **không chuyển một callback blocking thành bất đồng bộ**, không bảo đảm fairness tuyệt đối giữa các Channel và không thay thế giới hạn task/queue.

Nếu thật sự cần tinh chỉnh, trước tiên hãy đo event-loop lag, tail latency, CPU, số Channel, độ dài queue, tỉ lệ idle và thời gian handler. Chỉ thay đổi tham số khi đã xác định nút thắt và kiểm thử với đúng transport/phiên bản.

## 9. Vòng đời và xử lý lỗi của task/timer

EventLoop có vòng đời. Khi shutdown, executor có thể từ chối công việc mới hoặc dừng phục vụ task theo chính sách dừng của Netty. Mỗi task phục vụ một Channel cần xác định:

1. **Khởi tạo:** task bắt đầu lúc `channelActive`, lúc đọc request, hay khi kết nối đã được xác thực?
2. **Sở hữu:** task thuộc Channel, thuộc request hay thuộc service toàn cục?
3. **Điều kiện kết thúc:** một lần chạy, timeout, request thành công, Channel inactive, hay service shutdown?
4. **Hủy:** giữ reference `ScheduledFuture` và gọi `cancel(false)` khi không còn cần; tránh tự động chạy tiếp trên Channel đã đóng.
5. **Lỗi:** một Runnable ném exception không mặc định biến thành thông điệp inbound của handler; bao lỗi, log, cập nhật metric và định nghĩa chính sách đóng/tái thử phù hợp.
6. **Tài nguyên:** mọi message/`ByteBuf` giữ lại qua ranh giới callback hoặc queue đều phải có hợp đồng `retain()`/`release()` rõ ràng.

### 9.1. Bẫy `ByteBuf` khi đưa công việc sang task queue

`SimpleChannelInboundHandler<ByteBuf>` thường tự giải phóng reference inbound sau khi `channelRead0` kết thúc. Mã sai:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ctx.executor().execute(() -> {
        // SAI: input có thể đã được tự giải phóng trước khi task chạy.
        consume(input);
    });
}
```

Có thể thay bằng **copy dữ liệu cần thiết ngay trong callback** rồi đưa cấu trúc độc lập sang task. Nếu buộc giữ buffer, áp dụng reference count đúng vòng đời:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf retained = input.retainedDuplicate();
    try {
        ctx.executor().execute(() -> {
            try {
                consume(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException reject) {
        retained.release();  // Task không được nhận, tự thu hồi.
        throw reject;
    }
}
```

Đây là mã trích minh họa trong một handler, giả định `consume(...)` chỉ đọc hoặc tuân thủ ownership của `retained` và không tự `release` reference đã nhận. `retainedDuplicate()` tạo view có reference được giữ thêm, **không copy nội dung byte**; không được sửa dữ liệu gốc đồng thời. Nếu cần snapshot độc lập, cân nhắc `copy()` và giải phóng reference độc lập theo cùng nguyên tắc. Mọi trường hợp chuyển buffer outbound, huỷ request hoặc lỗi executor phải có đường release tương ứng.

## 10. Kiểm thử hành vi task/timer bằng EmbeddedChannel

`EmbeddedChannel` cho phép thử pipeline mà không cần mở socket TCP thật. Các phương thức `runPendingTasks()` và `runScheduledPendingTasks()` hỗ trợ thúc đẩy task của executor mô phỏng. Không nên dùng `Thread.sleep(...)` trong unit test để chờ một timer có thể điều khiển được.

Ví dụ đơn giản kiểm tra task queue và một timer delay bằng 0:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class EventLoopTasksTestExample {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger count = new AtomicInteger();

        try {
            channel.eventLoop().execute(count::incrementAndGet);
            channel.runPendingTasks();
            if (count.get() != 1) {
                throw new AssertionError("Queued task did not run");
            }

            channel.eventLoop().schedule(
                count::incrementAndGet, 0, TimeUnit.MILLISECONDS);
            channel.runScheduledPendingTasks();
            if (count.get() != 2) {
                throw new AssertionError("Scheduled task did not run");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Ở các phiên bản `EmbeddedChannel` có khả năng điều khiển thời gian mô phỏng, có thể dùng API đó để kiểm thử task trễ thực sự mà không dựa vào `sleep`. Bài test trên chỉ xác nhận task delay 0, **không chứng minh thời gian 200 ms/5 giây chính xác**.

Đối với handler giữ `ScheduledFuture` như `WorkHandler`, nên test thêm: hai request liên tiếp làm hủy timer cũ, Channel đóng làm hủy heartbeat, và không có outbound sau khi Channel inactive. `EmbeddedChannel` chủ yếu kiểm thử logic callback; việc chọn NIO/epoll/kqueue, socket, TLS, race giữa executors hay áp lực backpressure thực tế cần kiểm thử tích hợp riêng.

## 11. Quan sát và chẩn đoán

Khi hệ thống bị trễ dù CPU tổng thể chưa cao, hãy quan sát **từng EventLoop thread** và mối quan hệ giữa I/O callbacks, task và timers:

| Hiện tượng | Khả năng nguyên nhân | Bằng chứng cần thu thập |
| --- | --- | --- |
| Nhiều Channel cùng trễ trên một worker | Handler blocking hoặc CPU dài | Thread dump, profiling stack, thời gian callback |
| Heartbeat tới hạn nhưng chạy muộn | EventLoop bận hoặc task queue dài | EventLoop lag, timestamp dự kiến/thực tế, metric queue |
| Outbound memory tăng | Peer đọc chậm, ghi không kiểm soát | `isWritable`, write-buffer watermark, memory allocator |
| Số task/timer tăng liên tục | Lập lịch trùng, không hủy khi close | Số scheduled operations, Channel active/inactive, heap references |
| Không thấy callback sau shutdown | Task bị hủy/từ chối theo vòng đời executor | Logs shutdown, rejection, trạng thái group |
| Lỗi thứ tự reply | Completion từ nhiều worker hoặc thứ tự submit không rõ | Sequence number theo Channel, log enqueue/dequeue |
| Lỗi `IllegalReferenceCountException` | ByteBuf dùng sau release hoặc release hai lần | Resource leak detection, ownership trace, đường cancel/error |

Có thể đo **event-loop lag** bằng một tác vụ `schedule` rất nhẹ: ghi `System.nanoTime()` lúc lập lịch, rồi lấy thời điểm thực tế khi callback chạy để ước lượng độ trễ so với deadline dự kiến. Nhưng chính phép đo cũng tạo một lượng task, nên triển khai với tần suất phù hợp, tránh “đo tải” bằng hàng nghìn timer cho mỗi Channel.

Không có một con số thời gian callback “an toàn cho mọi ứng dụng”. Một nhiệm vụ vài mili-giây có thể đã quá dài nếu EventLoop phục vụ nhiều kết nối nhạy latency; ngược lại xử lý frame nhỏ trong microseconds có thể là bình thường. Nên đặt ngân sách theo SLO, throughput và kết quả đo thực tế.

## 12. Ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Mỗi sự kiện I/O tạo một thread” | EventLoop phục vụ nhiều Channel bằng một số ít thread |
| “`execute` nghĩa là chạy song song” | Task được đưa vào executor; trên cùng EventLoop không chạy song song với callback khác của chính thread ấy |
| “`schedule` tạo thread ngủ chờ” | Scheduled task được quản lý bởi executor/đồng hồ hẹn và phục vụ khi tới hạn, không yêu cầu một thread ngủ riêng cho mỗi timer |
| “Timer 200 ms sẽ chạy đúng ở 200 ms” | EventLoop bận có thể khiến callback trễ |
| “I/O luôn được xử lý trước task” | Không có cam kết thứ tự tổng quát cứng giữa các nguồn công việc |
| “Đưa JDBC blocking vào `execute` là đã offload” | Task vẫn chặn nếu được gửi vào cùng I/O EventLoop |
| “Channel đóng thì task tùy chỉnh tự biến mất” | Ứng dụng cần quản lý `ScheduledFuture`/request lifecycle và hủy có kiểm soát |
| “Thread-safe Channel API bảo vệ mọi biến của ứng dụng” | State chia sẻ qua nhiều executor vẫn cần confinement/đồng bộ hóa |
| “`writeAndFlush` thành công nghĩa là peer xử lý xong” | Future báo kết quả ở tầng Netty; muốn xác nhận nghiệp vụ cần application acknowledgment |
| “Native epoll sẽ sửa được handler blocking” | Transport không làm công việc blocking trở thành non-blocking |

## 13. Bài tập thực hành

1. **Quan sát ba nguồn việc:** Chạy `EventLoopWorkDemo`, mở ba client TCP, gửi request ở thời điểm khác nhau. Ghi các log `IO READ`, `QUEUED TASK`, `DELAYED TASK`, `HEARTBEAT` và `thread`. Khi hai Channel dùng chung EventLoop, chúng có chung worker thread không?
2. **Timer gần nhất:** Gửi `one` và `two` cách nhau dưới 200 ms. Giải thích vì sao timer của `one` có thể bị hủy và chỉ còn delayed response cho `two`. Nếu timer `one` đã thực thi trước lúc hủy thì sao?
3. **Blocking:** Chỉ trên môi trường thử nghiệm, thêm `Thread.sleep(500)` vào một callback `channelRead0` rồi quan sát timer bị trễ và response của Channel khác. Gỡ bỏ đoạn chặn sau khi đo.
4. **Offload:** Thay blocking call bằng executor nghiệp vụ có giới hạn. Vẽ nơi thông điệp đi từ EventLoop tới pool, nơi completion đi về EventLoop; xác định ai quản lý timeout, hủy, thứ tự và buffer.
5. **Idle timeout:** Thay timer heartbeat tự viết bằng `IdleStateHandler` trong pipeline. Tạo ca client im lặng và client gửi liên tục; phân biệt **read idle** với deadline tổng request.
6. **ByteBuf:** Viết unit test cho một handler nhận `ByteBuf` rồi lên lịch công việc. Cố ý không `retain()` để quan sát nguy cơ dùng sau giải phóng, sau đó sửa bằng cách copy dữ liệu hoặc giữ reference có `release` tương ứng; bảo đảm test giải phóng toàn bộ tài nguyên.
7. **Backpressure:** Tạo outbound producer gửi nhanh hơn peer có thể nhận. Theo dõi `isWritable()` và đặt chính sách tạm ngừng gửi; giải thích vì sao task queue và write buffer đều cần giới hạn.

Tự trả lời ba câu hỏi cuối: **Ai tạo ra I/O event? Ai quyết định khi một `Runnable` được thực thi? Ai chịu trách nhiệm hủy timer của một request đã hoàn tất?** Trả lời lần lượt là **transport/Channel cùng EventLoop**, **executor và cơ chế lập lịch của EventLoop**, và **phần ứng dụng/handler sở hữu tác vụ**. Khi cả ba loại công việc cùng chia sẻ một EventLoop, điều quan trọng nhất là giữ callback ngắn, tránh blocking và quản lý vòng đời/tải có giới hạn.

## Tài liệu tham khảo

- [Netty 4.x User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [Netty 4.1 API — EventExecutor](https://netty.io/4.1/api/io/netty/util/concurrent/EventExecutor.html)
- [Netty 4.1 API — NioEventLoopGroup](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html)
- [Netty 4.1 API — ChannelHandlerContext](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [Netty 4.1 API — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
