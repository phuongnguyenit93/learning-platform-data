# Tác động của xử lý lâu tới các Channel cùng EventLoop

Netty dùng mô hình **event-driven I/O**: một `EventLoop` có thể phụ trách nhiều `Channel` thay vì cấp một thread chờ dữ liệu cho từng kết nối. Cách tổ chức này hiệu quả khi callback xử lý nhanh. Nếu một callback chiếm EventLoop quá lâu, những Channel **cùng chia sẻ EventLoop** phải chờ đến lượt, ngay cả khi dữ liệu của chúng đã sẵn sàng ở socket. Hiện tượng này thường được gọi là **head-of-line blocking ở mức lịch thực thi** hoặc **EventLoop starvation**.

Bài thuộc chương **EventLoop** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Hiểu tác động của callback kéo dài là điều kiện để xây dựng client/server mạng bất đồng bộ với Netty, tổ chức `ChannelPipeline` và codec, quản lý `ByteBuf` cùng reference counting, làm chủ backpressure/TLS, kiểm thử `EmbeddedChannel`, và quan trọng nhất là **không vô tình biến một worker EventLoop thành điểm nghẽn của nhiều kết nối**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một callback chạy lâu trên EventLoop khiến **các Channel khác được gán cho cùng EventLoop** bị chậm.
2. Phân biệt **callback đang chặn** với **EventLoop bận liên tục vì nhiều callback ngắn**; cả hai đều có thể làm tăng độ trễ.
3. Theo dõi trình tự các event đọc, ghi, timeout và task theo thời gian; nhận diện những việc bị trì hoãn sau một callback lâu.
4. Tái hiện hiện tượng bằng TCP server Netty có **một worker EventLoop** và hai kết nối; đo phản hồi trước/sau khi loại bỏ `Thread.sleep()`.
5. Chọn đúng cách khắc phục: hẹn giờ không chặn bằng `schedule()`, chuyển thao tác blocking/CPU nặng sang executor phù hợp, áp giới hạn tải và quay lại executor sở hữu trạng thái.
6. Tránh rò rỉ `ByteBuf`, phản hồi sai thứ tự, hàng đợi không giới hạn và timeout sai khi tách xử lý bất đồng bộ.

**Kiến thức đầu vào:** Java thread/executor, TCP stream, `Channel`, `ChannelPipeline`, `EventLoopGroup` và callback `channelRead()`. Ví dụ sử dụng API của dòng Netty 4.x.

## 2. Vì sao các Channel lại ảnh hưởng lẫn nhau?

Trong cấu hình Netty thông thường, một Channel được đăng ký với **một EventLoop**. EventLoop chạy I/O và các tác vụ được lên lịch trên thread tương ứng; **nhiều Channel có thể được đăng ký trên cùng EventLoop**. Callback inbound/outbound chạy trên executor được gán cho handler; nếu không chỉ định executor riêng, chúng thường chạy trên EventLoop của Channel.

~~~mermaid
flowchart TB
    subgraph Loop["Worker EventLoop E1 — một luồng thực thi"]
        Q["Hàng đợi tác vụ + I/O events"] --> Run["Xử lý callback lần lượt"]
    end
    A["Channel A"] --> Q
    B["Channel B"] --> Q
    C["Channel C"] --> Q
    Run --> HA["Handler của A"]
    Run --> HB["Handler của B"]
    Run --> HC["Handler của C"]
    X["Worker EventLoop E2 — luồng khác"] --- D["Channel D"]
~~~

Hai điều rất quan trọng:

- **EventLoop không có một thread riêng cho mỗi Channel.** Khi handler A đang thực thi trên E1, handler B của Channel B cũng cần E1 sẽ không thể chạy đồng thời trên chính thread đó.
- **Phạm vi ảnh hưởng phụ thuộc cách phân công Channel và executor.** Channel D trên E2 có thể tiếp tục làm việc, dù vẫn có thể bị ảnh hưởng gián tiếp qua CPU, GC, database, khóa hay tài nguyên dùng chung. Không nên suy rằng một callback chậm sẽ đóng băng *toàn bộ* server trong mọi cấu hình.

### 2.1. Sơ đồ thời gian cho hai Channel

Giả sử Channel A và B được gán vào **E1**, handler của A xử lý trong **2.000 ms**, trong khi B chỉ cần **3 ms** để trả lời PING. B gửi PING ngay sau khi A bắt đầu xử lý SLOW.

~~~text
Thời gian             0 ms                      2000 ms  2003 ms
                         |                           |       |
Worker E1:        [  handler A: SLOW 2 giây         ][ B: 3ms ]
Channel A:        request SLOW -> chạy callback ----- response
Channel B:          request PING -> chờ trong socket/queue
                                                      -> PONG
Worker E2:        [ các Channel khác vẫn có thể tiến triển ... ]
~~~

Trong tình huống minh họa, B có thể chịu **xấp xỉ 2 giây độ trễ bổ sung**, mặc dù chính handler B chỉ mất 3 ms. Đây là thời gian **chờ được chạy**, khác với thời gian xử lý trực tiếp của B.

**Không nên đọc hình như một bảo đảm thời gian chính xác.** Lịch I/O, buffer kernel, thứ tự nhận sự kiện và task queue có thể khiến phép đo thực tế khác; nếu event A chạy xong trước khi yêu cầu B đến thì B không phải đợi 2 giây.

### 2.2. Bốn mốc cần phân biệt khi đo độ trễ

| Mốc | Câu hỏi | Ai có thể ảnh hưởng? |
| --- | --- | --- |
| Dữ liệu **đến kernel** | TCP segment đã tới host chưa? | Mạng, TCP, kernel |
| Dữ liệu **được Netty đọc** | EventLoop đã có cơ hội gọi xử lý I/O đọc chưa? | EventLoop bận, lịch I/O |
| Handler **bắt đầu xử lý** | Request đã qua framing/decoder và đến business handler chưa? | EventLoop/task queue, codec, executor được gán |
| Phản hồi **được ghi và đối tác xử lý** | Thao tác ghi đã hoàn tất? Client đã nhận và xử lý chưa? | Outbound queue, mạng, client, ACK ứng dụng |

Sự chậm trễ có thể tích tụ ở nhiều mốc. Không được xem `channelReadComplete()` là “toàn bộ request TCP đã hoàn tất”: callback này nói về một chu kỳ đọc, trong khi TCP không giữ ranh giới request.

## 3. Tác động dây chuyền của một callback lâu

Một callback trên EventLoop có thể bị kéo dài do `Thread.sleep()`, I/O đồng bộ, lock contention, tính toán CPU nặng, giải mã payload bất thường, logging chặn, hoặc vòng lặp không có giới hạn. Khi đó:

| Thành phần | Hệ quả có thể quan sát |
| --- | --- |
| **Channel khác cùng EventLoop** | `channelRead()` và `channelActive()` đến trễ; request đang chờ không được xử lý đúng thời điểm |
| **Channel đang chờ ghi** | Một số thao tác write/flush và listener chưa được chạy; future ghi có thể hoàn tất muộn |
| **Timer/scheduled task trên EventLoop** | Callback của timeout, heartbeat hoặc tác vụ đã hẹn có thể đến muộn |
| **Pipeline** | Framing, codec, TLS và các inbound/outbound handlers thường cùng chờ được thực thi |
| **Backpressure** | Hàng đợi outbound/inbound ứng dụng có thể dồn lại; phản hồi chậm có thể kích hoạt thêm retry |
| **Client** | Latency p95/p99 tăng, timeout, reconnect hoặc báo lỗi dù CPU handler của chính request nhỏ |
| **Server** | Kết nối vẫn mở nhưng phản hồi giật cục; khi EventLoop rảnh có thể xuất hiện đợt xử lý dồn |

Không phải mọi dữ liệu đều đứng im: kernel vẫn có thể nhận vào TCP receive buffer, và các EventLoop khác có thể tiếp tục. Nhưng callback bị chặn không thể điều phối các bước kế tiếp cho **những Channel nó phụ trách**.

### 3.1. Tình huống sản xuất thường gặp

Ví dụ một gateway Netty có 2.000 kết nối nhưng chỉ 4 worker EventLoop. Mỗi worker có thể phụ trách hàng trăm Channel.

- Request A gọi một HTTP client đồng bộ để truy vấn API phụ trong `channelRead0()`, chờ 700 ms.
- Trong thời gian đó, các kết nối B, C, D trên cùng worker không được callback I/O trên worker phục vụ như bình thường.
- Một số client hết hạn timeout và retry, làm số request tăng thêm.
- Khi gateway thoát khỏi lời gọi đồng bộ, EventLoop gặp hàng đợi I/O và task lớn, tiếp tục có đuôi độ trễ cao.

**Gốc vấn đề là nơi thực thi thao tác lâu.** Tăng số worker có thể giảm số Channel cùng chịu ảnh hưởng, nhưng không sửa việc một EventLoop vẫn có thể bị chiếm giữ bởi callback chặn. Nếu tất cả worker cuối cùng đều bị chặn, vấn đề tái xuất hiện ở quy mô lớn.

## 4. Phân biệt ba dạng “EventLoop chậm”

| Dạng | Ví dụ | Dấu hiệu | Cách xử lý chính |
| --- | --- | --- | --- |
| **Chặn thread** | `Thread.sleep`, JDBC/HTTP đồng bộ, `Future.get()`, lock chờ | EventLoop không quay lại xử lý event mới suốt khoảng thời gian chặn | Bỏ chờ, đổi sang API async hoặc chuyển blocking work sang executor |
| **CPU-bound quá lâu** | Nén/giải nén payload lớn, hash rất nặng, parse một khối khổng lồ | Một callback chạy dài và giữ CPU | Đặt giới hạn payload/công việc; đưa tính toán sang pool thích hợp |
| **Quá nhiều công việc ngắn** | Hàng triệu callbacks, logging, task queue không giới hạn | Không có callback “thủ phạm” duy nhất nhưng queue/latency tăng | Rate limit, backpressure, giảm lượng task, giới hạn concurrency và đo workload |

`Thread.sleep(2000)` làm **ngủ thread**; việc ngủ không tốn nhiều CPU nhưng vẫn giữ thread EventLoop, khiến Channel khác chờ. Ngược lại, tính toán CPU 2 giây có thể làm một lõi bận 100%, nhưng hậu quả đối với các callback cùng EventLoop vẫn là bị trì hoãn.

Một số kiểu bẫy khó nhận thấy:

- `CompletableFuture.join()`, `CountDownLatch.await()`, `synchronized`/lock chờ trên I/O thread.
- Gọi `ChannelFuture.sync()`/`await()` trong callback: thao tác này chặn; nếu future cần chính EventLoop hoàn tất, có thể deadlock hoặc bị Netty phát hiện blocking operation.
- `InputStream.read()`, file I/O đồng bộ, DNS resolution đồng bộ hoặc ORM/JDBC.
- Ghi console/log đồng bộ trong vòng lặp nhiều bản tin.
- Tạo quá nhiều đối tượng, dẫn tới GC pressure; GC pause ảnh hưởng rộng hơn một EventLoop.
- Parse frame không giới hạn kích thước; vòng lặp duyệt nội dung theo độ dài client khai báo thiếu kiểm tra.

## 5. Thực nghiệm: cố ý chặn một worker EventLoop

Đây là demo **cố tình chứa lỗi** để thấy tác động, **chỉ chạy trong môi trường học**. Tạo một boss và **một worker** để đảm bảo các TCP child Channel được đăng ký cùng worker. Có hai client A/B: A gửi `SLOW`, B gửi `PING` trong lúc A đang xử lý.

### 5.1. Server Java Netty có handler chậm

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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
import java.time.Instant;

public final class SharedEventLoopStallDemo {

    private static void trace(ChannelHandlerContext ctx, String event) {
        System.out.printf(
            "%s thread=%s channel=%s event=%s%n",
            Instant.now(),
            Thread.currentThread().getName(),
            ctx.channel().id().asShortText(),
            event
        );
    }

    private static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String command)
                throws Exception {
            trace(ctx, "start " + command);

            if ("SLOW".equals(command)) {
                // PHẢN VÍ DỤ: chặn worker EventLoop trong 2 giây.
                // KHÔNG đưa kiểu code này vào ứng dụng thật.
                Thread.sleep(2000);
                ctx.writeAndFlush("DONE\n");
            } else if ("PING".equals(command)) {
                ctx.writeAndFlush("PONG\n");
            } else {
                ctx.writeAndFlush("UNKNOWN\n");
            }

            trace(ctx, "end " + command);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            trace(ctx, "error " + cause.getClass().getSimpleName());
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup(1); // Chủ đích: 1 worker.

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("command", new CommandHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel(); // Chờ trên main; không ở I/O callback.

            System.out.println("Demo server on 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            worker.shutdownGracefully().sync();
        }
    }
}
~~~

**Giải thích code:**

- `new NioEventLoopGroup(1)` cho worker có đúng **một EventLoop**. Mọi child Channel của server này sẽ dùng cùng worker EventLoop theo cấu hình thử nghiệm.
- `LineBasedFrameDecoder` đợi newline nên cả `SLOW` và `PING` được phân khung theo dòng, không giả định mỗi `channelRead()` thô chứa đúng một request.
- `StringDecoder` biến frame thành `String`; `StringEncoder` mã hóa phản hồi `String`, còn `CommandHandler` thực hiện logic ứng dụng.
- `Thread.sleep(2000)` được gọi **bên trong `channelRead0()` trên worker**; các callback khác cần worker đó sẽ bị trì hoãn.
- `sync()` ở `main` chỉ dùng để đợi khởi động/dừng server; `sync()` trong handler I/O là một vấn đề khác.
- Lệnh `System.out.printf()` cũng có thể chặn trong môi trường tải thật; ở đây nó chỉ phục vụ quan sát.

### 5.2. Cách tạo kết quả rõ ràng

Có thể sử dụng hai cửa sổ TCP client hỗ trợ dòng (ví dụ netcat nếu đã cài) hoặc hai client Netty/Java khác. Quy trình:

1. Kết nối **cả A và B** đến `127.0.0.1:9000` trước khi gửi lệnh. Cả hai nằm trên cùng worker do cấu hình demo.
2. A gửi `SLOW\n`. Xác nhận log có `start SLOW` trên worker.
3. Trong khoảng A đang sleep, B gửi `PING\n`, đo thời gian từ lúc gửi đến khi nhận `PONG`.
4. Lặp lại với chỉ một client B gửi `PING` khi server không xử lý `SLOW`.
5. So sánh thread name, Channel ID và thời gian chờ; đừng dùng log giả lập làm bằng chứng đo thực.

Mẫu **hành vi kỳ vọng**, không phải kết quả đã chạy:

~~~text
12:00:00.000  worker-1  ch-A  start SLOW
12:00:00.100  client B gửi PING
12:00:02.002  worker-1  ch-A  end SLOW
12:00:02.003  worker-1  ch-B  start PING
12:00:02.004  worker-1  ch-B  end PING
12:00:02.005  client B nhận PONG
~~~

Số mili-giây và thứ tự thực tế có thể khác. Điểm cần quan sát là **B chờ lâu dù nhánh PING gần như không làm việc**, vì nó phải đợi EventLoop thoát khỏi callback của A.

### 5.3. Phân tích giới hạn thí nghiệm

Để chứng minh tác động của **cùng EventLoop**, ta chủ động dùng một worker. Nếu thay bằng hai worker và gán A/B lên **hai EventLoop khác nhau**, B có thể không chịu độ trễ do A trực tiếp chặn thread. Tuy nhiên, tăng worker không bảo đảm tất cả request sẽ hết chậm: các Channel cùng một worker vẫn tranh thời gian xử lý; pool, CPU, GC và dịch vụ phụ thuộc có thể trở thành điểm nghẽn dùng chung.

`EmbeddedChannel` rất hữu ích để test decoder và handler, nhưng **không thay thế phép thử có TCP socket thật** để đo khả năng một worker EventLoop chia sẻ giữa nhiều Channel.

## 6. Cách sửa thứ nhất: chờ theo thời gian bằng schedule, không dùng sleep

Nếu yêu cầu nghiệp vụ là “trả lời sau 2 giây”, đó là **lịch hẹn**, không phải một tác vụ cần chiếm thread 2 giây. Dùng `ctx.executor().schedule(...)` để trả quyền điều khiển cho EventLoop ngay lập tức.

Thay nhánh `SLOW` trong `channelRead0()` bằng:

~~~java
if ("SLOW".equals(command)) {
    // Lên lịch callback trong tương lai, không giữ EventLoop để đợi.
    ctx.executor().schedule(() -> {
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush("DONE\n");
        }
    }, 2, TimeUnit.SECONDS);
    return;
}
~~~

Import `java.util.concurrent.TimeUnit`. Sau khi hẹn task, callback hiện tại kết thúc nhanh; EventLoop có thể xử lý PING từ B trong lúc đợi 2 giây.

**Lưu ý:** `schedule()` chỉ **trì hoãn lúc chạy một callback**. Nếu bản thân callback được lên lịch làm CPU nặng hoặc I/O đồng bộ trong 2 giây, nó vẫn chặn EventLoop khi đến lượt. Scheduled task trên EventLoop cũng có thể chạy muộn nếu EventLoop đang bận; timer không phải bảo đảm thời gian thực cứng.

Nếu Channel đóng trước lúc task được gọi, ví dụ đã kiểm tra `isActive()` để không ghi vào kết nối hết hiệu lực. Trong sản phẩm thực, nếu có nhiều tác vụ hẹn, cần giữ handle để hủy khi không còn cần, đặt giới hạn số task và xử lý lỗi.

## 7. Cách sửa thứ hai: chuyển tác vụ blocking hoặc CPU nặng ra khỏi I/O EventLoop

Khi phải gọi JDBC đồng bộ, SDK blocking hoặc tính toán lớn, hẹn giờ không giải quyết được. Hãy xử lý công việc ở executor thích hợp, để EventLoop **enqueue và tiếp tục** thay vì đợi kết quả.

~~~mermaid
sequenceDiagram
    participant A as Channel A
    participant Loop as Worker EventLoop
    participant Pool as Business executor
    participant B as Channel B
    A->>Loop: Nhận request A
    Loop->>Pool: Submit công việc blocking của A
    Note over Loop: Trả quyền điều khiển ngay
    B->>Loop: PING trên Channel B
    Loop-->>B: PONG (không chờ A)
    Pool-->>Loop: Kết quả A / lỗi
    Loop-->>A: Trả lời A nếu Channel còn active
~~~

### 7.1. Ví dụ: executor có hàng đợi giới hạn

Các đoạn sau minh họa bên trong một service. Tạo pool **một lần ở cấp service**, chia sẻ giữa các handler; không tạo thread pool cho mỗi Channel.

~~~java
// Imports:
// java.util.concurrent.ArrayBlockingQueue;
// java.util.concurrent.ThreadPoolExecutor;
// java.util.concurrent.TimeUnit;
// java.util.concurrent.RejectedExecutionException;
// java.util.concurrent.CompletableFuture;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(128),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Handler nhận `String` sau framing decoder và gửi kết quả bất đồng bộ:

~~~java
// Ví dụ trong channelRead0(ctx, request).
// blockingLookup(String) là phương thức nghiệp vụ do ứng dụng định nghĩa.
// businessPool được tạo ở cấp service, có vòng đời riêng.

final String requestCopy = request; // String immutable, an toàn để chuyển.
try {
    CompletableFuture
        .supplyAsync(() -> blockingLookup(requestCopy), businessPool)
        .whenComplete((reply, error) -> {
            // Kết quả thường hoàn tất trên thread của businessPool.
            // Quay lại executor của handler để xử lý Channel/state tuần tự.
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return; // Client đã đóng, không gửi nữa.
                }
                if (error != null) {
                    ctx.writeAndFlush("ERROR\n");
                } else {
                    ctx.writeAndFlush(reply + "\n");
                }
            });
        });
} catch (RejectedExecutionException overloaded) {
    // Pool/queue đã đạt giới hạn: từ chối có kiểm soát.
    ctx.writeAndFlush("BUSY\n");
}
~~~

**Giới hạn và trách nhiệm còn lại:**

- `ArrayBlockingQueue<>(128)` chỉ là **một giới hạn hàng đợi minh họa**, không phải con số tối ưu cho mọi ứng dụng. Phải chọn theo memory budget, thời gian phục vụ, lượng request và chính sách từ chối.
- `RejectedExecutionException` khi submit cần được xử lý. Nếu shutdown làm `ctx.executor().execute(...)` không nhận task, bước hoàn trả kết quả cũng cần chính sách xử lý; ví dụ trên tập trung vào luồng thực thi chính.
- Cần timeout/deadline, khả năng hủy, giải phóng tài nguyên khi client đóng và tránh giữ request lâu trong queue.
- `CompletableFuture` không tự biến `blockingLookup` thành non-blocking; thao tác đó **vẫn chặn một thread của business pool**, nhưng không chiếm I/O EventLoop.
- Việc dùng `ctx.executor()` là có chủ đích: nếu handler có executor riêng, state của handler nên được xử lý trên executor tương ứng. Nếu yêu cầu chỉ thao tác Channel theo EventLoop, có thể cân nhắc `ctx.channel().eventLoop().execute(...)` theo thiết kế.
- Không dùng các collection mutable chia sẻ giữa EventLoop và pool nếu không có quy tắc đồng bộ/ownership rõ ràng.

### 7.2. Một lựa chọn khác: DefaultEventExecutorGroup

Netty cho phép gắn một handler vào `DefaultEventExecutorGroup`:

~~~java
// Khởi tạo và quản lý vòng đời ở cấp server, không tạo mỗi kết nối.
EventExecutorGroup businessExecutors =
    new DefaultEventExecutorGroup(4);

// Khi khởi tạo child Channel:
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast(businessExecutors, "business", new BlockingBusinessHandler());

// Khi shutdown: businessExecutors.shutdownGracefully().
~~~

Các import chính: `io.netty.util.concurrent.EventExecutorGroup` và `DefaultEventExecutorGroup` cùng các lớp handler tương ứng. `BlockingBusinessHandler` là handler do ứng dụng cung cấp.

Khi cấu hình như trên, Netty lên lịch callback của business handler trên executor group được gán. Codec đầu pipeline vẫn ở worker EventLoop nếu không gán executor khác.

**Không có phép màu:** Các Channel hoặc handler khác được gán chung một event executor trong `DefaultEventExecutorGroup` vẫn có thể ảnh hưởng lẫn nhau khi callback blocking. Pool chỉ **chuyển nơi xảy ra tranh chấp** từ I/O EventLoop sang nhóm executor nghiệp vụ; cần sizing, limit và quan sát tương ứng.

### 7.3. API bất đồng bộ thường có lợi hơn offload blocking

Nếu database driver, HTTP client hoặc service phụ thuộc cung cấp API thực sự bất đồng bộ, handler có thể đăng ký callback và trả quyền cho EventLoop thay vì chiếm một thread business pool trong lúc đợi I/O. Tuy nhiên callback hoàn tất có thể chạy trên thread khác; vẫn phải bảo đảm quản lý trạng thái, thứ tự, lỗi, timeout và lifetime của Channel.

**Không gọi `join()`/`get()` ngay sau khi khởi tạo `CompletableFuture` trên EventLoop**, vì như vậy lại biến lời gọi thành chờ đồng bộ.

## 8. Hai lỗi phát sinh sau khi sửa: thứ tự kết quả và ByteBuf ownership

### 8.1. Các request vào theo thứ tự nhưng có thể ra đảo thứ tự

Giả sử cùng Channel A gửi request `R1` và `R2`. EventLoop đọc R1 trước R2, nhưng khi cả hai được gửi tới executor:

~~~text
Inbound Channel A:     R1 --------------------> R2
Business executor:     R1 [lâu 500ms]
                       R2 [nhanh 20ms] -> trả R2 trước
Outbound Channel A:                  response R2 -> response R1
~~~

Nếu giao thức **yêu cầu phản hồi đúng thứ tự request**, cần một trong các chiến lược sau:

- **Tuần tự hóa xử lý** theo Channel, có giới hạn số request đang chờ.
- **Đánh số thứ tự hoặc request ID**, cho phép trả kết quả đảo thứ tự nếu client hiểu correlation.
- **Reorder buffer có giới hạn** lưu kết quả hoàn tất sớm đến khi các request trước hoàn tất; đặt deadline và cách xử lý request thất bại.

`ChannelPipeline` và `EventLoop` bảo đảm trật tự xử lý callback trong ngữ cảnh tương ứng, **không tự bảo đảm** công việc gửi sang executor ngoài hoàn thành đúng thứ tự.

### 8.2. ByteBuf không tự sống lâu chỉ vì đã được đưa vào executor

Một handler `SimpleChannelInboundHandler<ByteBuf>` mặc định **auto-release message được xử lý** sau `channelRead0()`. Nếu bạn giữ `ByteBuf` vào task chạy sau callback mà không tăng số tham chiếu, task có thể đọc vùng nhớ đã được giải phóng.

Cách dễ kiểm soát khi payload đã có giới hạn nhỏ là **sao chép byte trước khi offload**:

~~~java
// Trong SimpleChannelInboundHandler<ByteBuf>.channelRead0()
int size = msg.readableBytes();
// max frame đã được giới hạn trước khi vào handler.
byte[] requestData = new byte[size];
msg.readBytes(requestData); // Copy dữ liệu sang mảng riêng.

// Có thể đưa requestData sang executor. msg sẽ auto-release sau callback.
businessPool.execute(() -> processCopiedRequest(requestData));
~~~

Với payload lớn, việc copy cũng có chi phí bộ nhớ/CPU. Nếu chuyển quyền sở hữu trực tiếp, phải dùng `retain()` khi cần, và **`release()` đúng một lần cho phần sở hữu mới** trong mọi nhánh hoàn tất, lỗi, hủy hoặc từ chối submit. Đừng đồng thời để hai bên cho rằng bên kia sẽ release.

### 8.3. Ghi bất đồng bộ cũng cần backpressure

`ctx.writeAndFlush(reply)` không đồng nghĩa client đã đọc phản hồi. Future ghi thành công chỉ phản ánh kết quả thao tác Netty, không phải ACK nghiệp vụ. Khi client đọc chậm:

- Theo dõi `Channel.isWritable()`, `channelWritabilityChanged()` và `WriteBufferWaterMark`.
- Dùng hàng đợi ứng dụng **có giới hạn**, tránh tích lũy vô hạn kết quả từ business pool trong khi Channel không writable.
- Tạm ngừng hoặc giảm tốc nguồn sinh dữ liệu; có thể điều tiết inbound bằng `AUTO_READ` theo thiết kế có đường bật đọc trở lại.
- Đừng chặn EventLoop bằng `while (!channel.isWritable())` hoặc `Thread.sleep()` để “chờ writable”.

**Phân biệt:** `ByteBuf.isWritable()` là chuyện còn chỗ trong bộ đệm byte; `Channel.isWritable()` liên quan tới khả năng ghi và hàng đợi outbound của Channel. Chúng không thay thế nhau.

## 9. Timeout, heartbeat và TLS cũng bị tác động

Một EventLoop không chỉ xử lý dữ liệu ứng dụng. Nó còn chạy một số scheduled task và callback của các handler trong pipeline. Nếu bị giữ quá lâu:

- **Timeout và heartbeat**: callback `IdleStateHandler`, timer ứng dụng hoặc scheduled task dùng cùng EventLoop có thể thực thi muộn. Một số tác vụ có thể bị dồn chạy sau khi EventLoop rảnh, gây bùng tải.
- **TLS**: pipeline có `SslHandler` cần xử lý byte mã hóa/giải mã và các sự kiện handshake. Callback/tác vụ trên cùng EventLoop có thể đến trễ, khiến tiến trình TLS quan sát được chậm đi; thời điểm lỗi/timeout có thể không khớp với cảm nhận của client.
- **TCP đọc/ghi**: dữ liệu có thể nằm sẵn trong buffer hệ điều hành nhưng ứng dụng chưa được chạy để giải mã, gây giãn cách giữa packet arrival và `channelRead()`.
- **UDP**: một `NioDatagramChannel` được chia sẻ cho các nguồn datagram cũng có thể bị callback nặng gây trễ; gói UDP có thể bị mất khi queue kernel không chứa thêm được. Không có cơ chế retransmission tự động như TCP.

**Không nên giải thích một timeout muộn chỉ bằng “mạng chậm”.** Cần đo đồng thời độ trễ EventLoop, callback duration, task queue, GC và thời gian gọi các dịch vụ phụ thuộc. Timeout dùng cùng thread với công việc bị chặn có thể không phát đúng thời điểm dự kiến.

## 10. Quan sát và chẩn đoán EventLoop starvation

Chỉ nhìn tổng CPU hoặc số lượng kết nối thường không đủ. Một worker bị `Thread.sleep` có thể gần như không dùng CPU, trong khi latency của hàng trăm kết nối vẫn tăng.

| Chỉ số / dấu hiệu | Ý nghĩa chẩn đoán | Điều cần kiểm tra |
| --- | --- | --- |
| **EventLoop lag** | Task được lên lịch nhưng bắt đầu muộn | Callback dài, queue, GC, CPU contention |
| **Thời gian mỗi callback** | Một handler cụ thể giữ thread quá lâu | Profiling, log có sampling, tracing |
| **p95/p99 request latency** | Độ trễ đuôi tăng dù trung bình ổn | Cùng EventLoop, blocking dependency, retry |
| **Số pending task / queue** | Công việc được enqueue nhanh hơn xử lý | Giới hạn executor, nguồn sinh task, backpressure |
| **Channel writability** | Outbound queue có thể bị nghẽn | `isWritable()`, watermarks, slow client |
| **Timeout/heartbeat bất thường** | Task theo lịch không được thực hiện đúng lúc | EventLoop lag trước khi quy lỗi mạng |
| **GC pauses, thread dump** | Phân biệt GC, lock, sleep, CPU loop và blocking I/O | Stack trace của thread `NioEventLoop` |

### 10.1. Đo độ trễ EventLoop bằng tác vụ hẹn giờ

Ý tưởng: trên từng EventLoop, lên lịch một callback nhẹ sau một khoảng thời gian, đo **chênh lệch giữa thời điểm mong đợi và thời điểm thực thi**. Độ lệch lớn kéo dài là dấu hiệu EventLoop không được chạy kịp lúc.

Đoạn minh họa logic:

~~~java
long target = System.nanoTime()
    + TimeUnit.MILLISECONDS.toNanos(100);

eventLoop.schedule(() -> {
    long lagNanos = Math.max(0L, System.nanoTime() - target);
    recordLagNanos(lagNanos); // Không được block trong metric callback.
}, 100, TimeUnit.MILLISECONDS);
~~~

Đoạn trên đo **một lần**; muốn metric liên tục cần lặp lịch có kiểm soát, histogram và giới hạn tác động của instrumentation. `eventLoop` là EventLoop đã được lấy/được gán trong ứng dụng; `recordLagNanos` là hàm thu thập metric không chặn do ứng dụng cung cấp. Lag có thể chịu ảnh hưởng bởi việc hẹn task, độ chính xác đồng hồ, CPU scheduling hoặc pause GC, nên không thể khẳng định mọi spike đều do một handler cụ thể.

### 10.2. Thứ tự điều tra khi gặp latency cao

1. Tách **thời gian ở business handler** khỏi **thời gian chờ handler được chạy** và thời gian ghi phản hồi.
2. Xác định Channel chậm có cùng EventLoop không; log `channel.id()`, `eventLoop()`/thread name có sampling, tránh log quá nhiều trên EventLoop.
3. Lấy thread dump/profiler ở thời điểm sự cố để xem đang `sleep`, chờ lock, I/O blocking hay CPU-bound.
4. Kiểm tra database/HTTP dependency latency, executor queue, retry và rate limit.
5. Kiểm tra `ByteBuf` ownership, frame length, outbound buffer, backpressure và GC.
6. Chỉ sau khi xác định điểm nghẽn mới điều chỉnh số EventLoop, executor size, timeout hay kiến trúc xử lý.

**Một lưu ý đo đạc:** Không dùng `System.out.println` liên tục trong handler production để tự đo độ trễ, vì thao tác console/logging đồng bộ cũng có thể trở thành nguyên nhân làm EventLoop chậm.

## 11. Những cách khắc phục sai và hệ quả

| Cách làm | Vấn đề | Lựa chọn phù hợp hơn |
| --- | --- | --- |
| Tăng worker từ 4 lên 64 mà giữ JDBC đồng bộ trong handler | Mỗi worker vẫn có thể bị chặn; context switching và contention tăng | Offload/async I/O, sau đó đo để chọn số worker |
| Dùng `Thread.sleep` để đợi byte/frame | Chặn mọi Channel cùng EventLoop | Frame decoder tích lũy byte và trả callback về EventLoop |
| Gọi `future.sync()` ngay trong handler | Chặn EventLoop, có thể deadlock | `addListener()` hoặc callback async |
| Tạo `new Thread()` cho mỗi request | Không giới hạn concurrency, chi phí thread lớn | Managed executor có queue và giới hạn |
| Đẩy mọi request sang pool queue vô hạn | Chỉ chuyển memory backlog sang nơi khác | Bound queue, backpressure, timeout và từ chối |
| Dùng `DefaultEventExecutorGroup` rồi bỏ qua callback lâu | Các handler chia sẻ executor vẫn ảnh hưởng lẫn nhau | Đo trên executor; tách workload/giới hạn |
| Giữ `ByteBuf` để task đọc sau callback mà không `retain` | Có thể use-after-release | Copy có giới hạn hoặc ownership/retain/release rõ ràng |
| Trả kết quả async ngay khi xong không xét thứ tự | Response có thể đảo thứ tự | Correlation ID, serial processing hoặc reorder buffer |
| Cho rằng `ChannelFuture` thành công = client đã xử lý | Future phản ánh thao tác I/O, không phải ACK nghiệp vụ | ACK ở tầng ứng dụng, timeout và idempotency khi cần |

## 12. Kiểm thử để chứng minh đã khắc phục

### 12.1. Integration test: hai kết nối thật cùng worker

Tái sử dụng demo ở mục 5. Đo ít nhất ba vòng, không khẳng định kết quả từ một lần chạy:

| Trường hợp | Client A | Client B | Kỳ vọng định tính |
| --- | --- | --- | --- |
| **Control** | Không gửi `SLOW` | Gửi `PING` | B phản hồi nhanh theo tải hệ thống |
| **Blocking** | Gửi `SLOW` (sleep 2 giây) | Gửi `PING` trong khi A sleep | B bị chậm do cùng EventLoop |
| **Scheduled** | Gửi `SLOW` (schedule trả lời sau 2 giây) | Gửi `PING` trong lúc A đang đợi timer | B không phải chờ hai giây chỉ vì A |
| **Offload** | Gửi `SLOW` (I/O blocking ở business pool) | Gửi `PING` trong lúc A đang đợi backend | Worker vẫn có cơ hội xử lý B, nếu không có điểm nghẽn chung khác |

Để tránh phép thử thiếu chính xác, cần chắc rằng hai kết nối đã được thiết lập **trước** thử nghiệm và PING thực sự đến **trong khoảng** callback SLOW đang chạy ở trường hợp blocking. Dùng log mốc bắt đầu/kết thúc hoặc cơ chế phối hợp của test; so sánh latency theo phân phối, tránh giả định mức chênh tuyệt đối luôn bằng 2.000 ms.

### 12.2. Unit test pipeline bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra framing, codec, handler và quản lý message mà **không mở socket thật**. Ví dụ kiểm tra hai lần nhận byte của một frame không khiến handler nghiệp vụ chạy trước khi đủ dòng:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PipelineFragmentTest {
    @Test
    void onlyEmitsMessageAfterNewline() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            assertFalse(ch.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8)));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8)));
            assertEquals("PING", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Kiểm thử này chứng minh **logic phân khung**, không tự chứng minh hiệu năng của nhiều Channel cùng `NioEventLoop`. Muốn đo tác động callback blocking lên Channel khác, hãy dùng integration test/socket thật hoặc môi trường mô phỏng scheduling có kiểm soát phù hợp.

### 12.3. Kiểm thử lỗi của phương án offload

Ngoài “PING không bị đợi”, cần kiểm tra:

- Khi business pool **đầy**, ứng dụng từ chối/cấp tín hiệu quá tải thay vì enqueue vô hạn.
- Client đóng Channel trong lúc backend đang xử lý: task hoàn tất không ghi vào Channel đã đóng và không giữ tài nguyên không cần thiết.
- Hai request trả kết quả đảo thứ tự: giao thức vẫn giữ đúng semantics.
- Task lỗi, timeout hoặc hủy: không mất response cần thiết và không rò rỉ `ByteBuf`/promise.
- Client đọc chậm: outbound queue và bộ nhớ giữ trong giới hạn; cơ chế pause/resume hoạt động.
- Graceful shutdown: pool và EventLoopGroup được dừng đúng trình tự, không để callback giữ thread vô hạn.

## 13. Câu hỏi tự đánh giá

1. Nếu có **1 worker EventLoop** và **500 Channel**, handler trên một Channel sleep 3 giây, các Channel khác có thể bị tác động thế nào?
2. Tại sao thêm `LineBasedFrameDecoder` giúp handler nghiệp vụ tránh phải **chờ đủ frame**, nhưng không tự khắc phục JDBC đồng bộ trong handler?
3. `schedule()` giải quyết loại “chờ” nào? Vì sao nó không phải cách offload tính toán CPU nặng?
4. Vì sao `CompletableFuture.supplyAsync(...).join()` ngay trong `channelRead0()` vẫn gây nghẽn?
5. Handler nào có quyền sửa state theo EventLoop khi công việc được đẩy sang một executor khác?
6. Một kết nối gửi R1 rồi R2, backend trả R2 trước: phải xử lý ra sao nếu giao thức yêu cầu thứ tự phản hồi?
7. Vì sao `Channel.isWritable()` và queue có giới hạn vẫn cần thiết sau khi đã offload?
8. `EmbeddedChannel` kiểm chứng được phần nào của bài và phần nào cần test socket thật?
9. CPU thấp có loại trừ được việc EventLoop bị chặn không? Vì sao?
10. Những chỉ số nào giúp phân biệt EventLoop lag với latency do backend hoặc GC?

**Đáp án định hướng:** Chờ lâu trong EventLoop khiến các callback cùng EventLoop bị hoãn; framing decoder giữ các mảnh byte rồi trả quyền điều khiển; timer là trì hoãn không chặn; blocking/CPU cần executor hoặc API async; state và ownership phải quay về đúng executor; kết quả ngoài EventLoop có thể đảo thứ tự; giới hạn tải, quan sát và cleanup vẫn bắt buộc.

## 14. Checklist dùng khi review một Netty handler

- [ ] Callback không gọi `sleep`, `get`, `join`, JDBC/HTTP đồng bộ hoặc chờ lock có thể kéo dài.
- [ ] Framing/codec giới hạn kích thước request và không parse message chưa đủ.
- [ ] CPU work có ngân sách hợp lý; công việc nặng được offload.
- [ ] Executor có số thread, queue, timeout, cancellation và chính sách overload rõ ràng.
- [ ] Sau offload, callback kết quả đi về đúng executor sở hữu Channel/handler state.
- [ ] `ByteBuf` có ownership, `retain()/release()` hoặc copy rõ ràng.
- [ ] Nếu giao thức yêu cầu, response giữ đúng thứ tự/correlation ID.
- [ ] Có backpressure qua `Channel.isWritable()`, bounded queue hoặc điều tiết nguồn.
- [ ] EventLoop lag, handler duration và p95/p99 latency được quan sát.
- [ ] Test đã chứng minh client B không bị A chặn sau khi sửa; không suy luận hiệu năng chỉ từ `EmbeddedChannel`.
- [ ] Shutdown giải phóng Channel, executor và task đúng vòng đời.

## 15. Tài liệu tham khảo

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): mô hình server, `EventLoopGroup`, Channel và pipeline.
- [`EventLoop` API](https://netty.io/4.1/api/io/netty/channel/EventLoop.html): mối quan hệ giữa EventLoop, task scheduling và Channel.
- [`NioEventLoopGroup` API](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html): worker EventLoop của NIO transport.
- [`ChannelFuture` API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): bất đồng bộ, listener và lưu ý chờ blocking.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html): thứ tự inbound/outbound và executor cho handler.
- [`DefaultEventExecutorGroup` API](https://netty.io/4.1/api/io/netty/util/concurrent/DefaultEventExecutorGroup.html): executor group cho handler.
- [`IdleStateHandler` API](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html): timeout/idle event trong pipeline.
- [Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): vòng đời `ByteBuf` khi chuyển ownership.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử logic pipeline.

*Ghi chú phiên bản:* Các ví dụ dùng API Netty 4.x và Java. Thread scheduling, latency và thứ tự event có thể phụ thuộc transport, phiên bản và tải hệ thống; hãy xác nhận bằng đo đạc ở môi trường triển khai thực tế.
