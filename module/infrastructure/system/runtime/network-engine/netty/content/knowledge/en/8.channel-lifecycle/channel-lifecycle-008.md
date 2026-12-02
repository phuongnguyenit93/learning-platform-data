# write, flush và writeAndFlush

## 1. Vì sao server đã gọi write nhưng client vẫn chưa nhận phản hồi?

Một TCP server Netty nhận lệnh `PING`. Handler thực hiện:

```java
ctx.write("PONG\n");
```

Không có lỗi Java và lời gọi có thể trả về một `ChannelFuture`. Tuy nhiên, phía client vẫn đang đợi dữ liệu. Khi đổi thành:

```java
ctx.writeAndFlush("PONG\n");
```

client lại nhận được phản hồi. Nguyên nhân là **`write` và `flush` là hai thao tác khác nhau** trong mô hình outbound của Netty.

- **`write(message)`:** đưa thông điệp vào đường xử lý outbound và yêu cầu ghi. Thông điệp có thể được encode rồi xếp vào bộ đệm ghi chờ của channel. Thông thường, chưa có yêu cầu flush thì byte còn nằm trong hàng chờ.
- **`flush()`:** yêu cầu đẩy những thông điệp đã `write` nhưng còn chờ flush xuống transport. Netty cố gắng gửi dữ liệu theo khả năng hiện tại; nếu socket không ghi hết, phần còn lại tiếp tục được theo dõi.
- **`writeAndFlush(message)`:** thực hiện thao tác write và yêu cầu flush trong cùng một lời gọi tiện ích. Nó tương đương về mục đích với `write(message)` rồi `flush()` ở cùng điểm outbound, nhưng thuận tiện cho việc gửi ngay một thông điệp.

Trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`, phân biệt ba thao tác này giúp xây dựng client/server bất đồng bộ với `EventLoop`, `Channel`, `ChannelPipeline`, codec và TCP/UDP. Nó cũng quyết định cách quan sát `ChannelFuture`, quản lý `ByteBuf` và reference counting, triển khai backpressure, phối hợp TLS và kiểm thử qua `EmbeddedChannel` mà không chặn event loop.

**Mục tiêu của bài:** hiểu khi nào message được encode, xếp hàng, yêu cầu flush, ghi xuống kernel và có thể được phía nhận xử lý; chọn chính sách flush phù hợp độ trễ/thông lượng; biết cách kiểm tra lỗi và dọn tài nguyên khi channel đóng.

## 2. Ba API dưới góc nhìn của Channel và ChannelHandlerContext

| API | Giá trị trả về thông dụng | Ý nghĩa thực tế |
| --- | --- | --- |
| `channel.write(msg)` | `ChannelFuture` | Bắt đầu outbound write từ cuối pipeline; chưa chủ động flush |
| `channel.flush()` | `Channel` | Yêu cầu flush dữ liệu đã ghi qua channel; không có future riêng cho lệnh flush |
| `channel.writeAndFlush(msg)` | `ChannelFuture` | Write rồi flush từ cuối pipeline |
| `ctx.write(msg)` | `ChannelFuture` | Bắt đầu write từ vị trí context hiện tại, duyệt các outbound handler phía trước nó |
| `ctx.flush()` | `ChannelHandlerContext` | Flush theo đường outbound bắt đầu từ context hiện tại |
| `ctx.writeAndFlush(msg)` | `ChannelFuture` | Write và flush từ context hiện tại |

Các phương thức `write` có overload nhận `ChannelPromise` khi ứng dụng muốn cung cấp promise cụ thể. Trong hầu hết handler thông thường, overload trả `ChannelFuture` là đủ để đăng ký listener.

Một nhầm lẫn cần tránh: **`flush()` tự nó không trả về `ChannelFuture` của toàn bộ dữ liệu đang chờ**. Nếu muốn theo dõi kết quả từng message đã ghi, hãy giữ future do `write`/`writeAndFlush` trả về rồi quan sát khi flush và write hoàn tất.

### Ba kịch bản cơ bản

```java
// Kịch bản A: gửi từng phản hồi với yêu cầu flush ngay.
ChannelFuture f1 = ctx.writeAndFlush("ONE\n");

// Kịch bản B: gom hai thông điệp rồi yêu cầu flush một lần.
ChannelFuture f2 = ctx.write("TWO\n");
ChannelFuture f3 = ctx.write("THREE\n");
ctx.flush();

// Kịch bản C: mới write, chưa có flush.
// Với TCP, đừng kỳ vọng client nhận dữ liệu ngay lúc này.
ChannelFuture f4 = ctx.write("FOUR\n");

// Ở một sự kiện thích hợp sau đó:
ctx.flush();
```

Dù `f2`/`f3` được tạo trước khi gọi `flush()`, các future đó vẫn có thể hoàn tất ở thời điểm ghi thật về sau. Nếu gọi `flush()` trước rồi mới `write("FOUR\n")`, lời flush cũ **không tự flush** message mới.

## 3. Dữ liệu đi qua những tầng nào?

Để thấy rõ trách nhiệm từng tầng, giả sử handler ghi chuỗi `"PONG\n"` trên một TCP channel có `StringEncoder`.

```mermaid
flowchart TB
    A["Handler nghiệp vụ<br/>ctx.write('PONG\\n')"]
    B["Outbound handlers<br/>StringEncoder: String → ByteBuf"]
    Q["Netty outbound buffer<br/>ghi chờ, chưa flush"]
    F["ctx.flush()<br/>chuyển các write chờ sang trạng thái flushed"]
    T["Transport/EventLoop<br/>thử ghi byte vào socket"]
    K["Kernel TCP send buffer<br/>điều tiết theo socket và TCP"]
    N["Mạng và TCP phía nhận"]
    D["Decoder + handler của client"]
    A --> B --> Q --> F --> T --> K --> N --> D
```

Đây là **mô hình logic**, không phải cam kết mọi triển khai luôn sao chép dữ liệu qua chính xác các vùng bộ nhớ được vẽ. Netty có thể dùng heap/direct buffer, gather writes, native transport hoặc các kỹ thuật tối ưu khác tùy tình huống.

Các trạng thái cần phân biệt:

1. **Đã `write`:** message đã bước vào outbound pipeline. Encoder có thể chuyển một `String` thành `ByteBuf`. Ở tầng transport, dữ liệu có thể nằm trong các entry chưa flush.
2. **Đã `flush`:** Netty được yêu cầu đưa những entry đang chờ flush vào danh sách có thể ghi và thực hiện I/O khi phù hợp.
3. **Đã ghi thành công theo `ChannelFuture`:** thao tác ghi local được Netty báo hoàn tất; **không đồng nghĩa client đã đọc, decode hoặc xử lý message**.
4. **Đã được peer xử lý:** chỉ biết được nếu giao thức ứng dụng có cơ chế phản hồi xác nhận phù hợp, ví dụ ACK gắn request ID.

Thực tế, một phần dữ liệu có thể đã vào send buffer của kernel nhưng vẫn đang chờ TCP truyền, retransmit hoặc bên nhận đọc. Vì vậy, `flush` không phải lời cam kết “đã ra dây mạng” hay “đã đến application của peer”.

### ChannelOutboundBuffer: khái niệm cần biết

Netty quản lý các entry ghi pending của channel trong hạ tầng outbound, thường được nhắc tới qua `ChannelOutboundBuffer`. Ở mức khái niệm, có thể phân biệt **unflushed entries** và **flushed entries**:

```text
write(A), write(B)
    |
    v
[A, B] đang chờ flush
    |
    | flush()
    v
[A, B] đủ điều kiện để transport cố gắng ghi
    |
    | socket nhận được một phần byte
    v
[A còn một phần, B chưa hết] tiếp tục pending
    |
    | event loop tiếp tục ghi khi có khả năng
    v
[A, B hoàn tất local write] -> futures hoàn tất
```

Đây là mô hình nội bộ để hiểu hành vi, **không phải API để ứng dụng trực tiếp thao tác** với các entry. Handler chỉ cần dùng `ChannelFuture`, khả năng ghi của channel và quy tắc ownership.

## 4. Flush không tạo ranh giới bản tin trên TCP

Giả sử server thực hiện:

```java
ctx.writeAndFlush("HELLO");
ctx.writeAndFlush("WORLD");
```

Client TCP **không được bảo đảm** sẽ có đúng hai lượt `read()` là `"HELLO"` và `"WORLD"`. Nó có thể đọc `"HELLOWORLD"` trong một lần hoặc chia nhiều mảnh ở các lần khác.

TCP bảo toàn thứ tự byte của luồng kết nối, nhưng **không giữ ranh giới của `write`, `flush` hoặc `writeAndFlush`**. Hệ điều hành có thể gộp/tách TCP segments, còn client đọc lượng byte đang sẵn có vào buffer tại thời điểm gọi.

Để có ranh giới message, ứng dụng phải dùng framing:

- `LineBasedFrameDecoder` với dấu kết thúc dòng và giới hạn frame.
- `LengthFieldBasedFrameDecoder` với trường length đã được hai đầu thống nhất.
- Codec phù hợp HTTP, WebSocket hoặc giao thức nhị phân khác.

Ví dụ:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(8192),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new LineCommandHandler()
);
```

Nếu handler muốn gửi hai dòng, phải có delimiter rõ ràng:

```java
ctx.write("FIRST\n");
ctx.write("SECOND\n");
ctx.flush();
```

Client có thể đọc một buffer chứa cả hai dòng, nhưng `LineBasedFrameDecoder` sẽ tách thành hai message logic. **Số lượt flush không thay thế thiết kế framing.**

## 5. Đường outbound: Channel khác ChannelHandlerContext ở đâu?

Trong Netty, inbound thường đi từ **head tới tail**, outbound đi theo chiều ngược lại qua các outbound handler. Vị trí bắt đầu quyết định những handler nào xử lý thao tác ghi.

Xét pipeline:

```text
HEAD
  -> MetricsOutboundHandler
  -> StringEncoder
  -> BusinessHandler
  -> AuditOutboundHandler
TAIL
```

Nếu `BusinessHandler` thực hiện:

```java
ctx.writeAndFlush("OK\n");
```

Netty bắt đầu sự kiện outbound từ **context của BusinessHandler** rồi duyệt về phía HEAD. Nó có thể đi qua `StringEncoder` và `MetricsOutboundHandler`, nhưng **không đi qua `AuditOutboundHandler` nằm sau BusinessHandler** trong pipeline.

Trong khi đó:

```java
ctx.channel().writeAndFlush("OK\n");
```

bắt đầu tại **tail của pipeline**, vì thế outbound có thể đi qua `AuditOutboundHandler` rồi tới `StringEncoder` và `MetricsOutboundHandler`.

```mermaid
flowchart RL
    T["TAIL / channel.writeAndFlush"]
    AU["AuditOutboundHandler"]
    BU["BusinessHandler context"]
    EN["StringEncoder"]
    ME["MetricsOutboundHandler"]
    H["HEAD / transport"]
    T --> AU --> BU --> EN --> ME --> H
```

Với `ctx.writeAndFlush` gọi **bên trong BusinessHandler**, đường đi bắt đầu tại `BU` và sang `EN`; các handler ở phía tail có thể bị bỏ qua.

**Tác động thực tế:**

- Nếu đặt encoder sai phía so với handler gọi `ctx.write(...)`, message kiểu `String` có thể không được chuyển thành `ByteBuf` như mong muốn, dẫn tới lỗi outbound.
- Nếu có handler audit, nén, đo lường, TLS hoặc transform, cần xác định chính xác nó nằm trên đường đi thực tế của `write` và `flush`.
- Không dùng `ctx.channel().write(...)` chỉ để “chắc ăn” mà bỏ qua thiết kế pipeline. Hai cách đều hợp lệ nhưng có **điểm xuất phát khác nhau**.
- Các sự kiện `write` và `flush` cũng là outbound events; một outbound handler có thể thay đổi logic hoặc thời điểm chúng được chuyển tiếp.

### Ví dụ outbound handler đếm message

```java
public final class WriteCountHandler
        extends ChannelOutboundHandlerAdapter {

    private final AtomicLong writes = new AtomicLong();

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) throws Exception {
        writes.incrementAndGet();
        ctx.write(msg, promise); // Tiếp tục write tới outbound handler trước đó.
    }

    public long totalWrites() {
        return writes.get();
    }
}
```

Các kiểu import tương ứng là `io.netty.channel.ChannelOutboundHandlerAdapter`, `ChannelHandlerContext`, `ChannelPromise` và `java.util.concurrent.atomic.AtomicLong`. Nếu đặt handler này trong nhiều pipeline, phải quyết định rõ mỗi instance theo một channel hay chia sẻ trạng thái; không đánh dấu `@Sharable` nếu không hiểu semantics và thread-safety.

Nếu handler custom **nhận ownership của message** nhưng không gọi `ctx.write(msg, promise)`, nó phải tự hoàn tất/fail promise và release/giải quyết message theo hợp đồng; quên chuyển tiếp có thể làm future không hoàn tất và gây memory leak.

## 6. Một ví dụ TCP server có batching theo đợt đọc

Server dưới đây dùng Netty 4.x với Java NIO. Mỗi dòng client gửi tạo một phản hồi `ACK: ...`. Thay vì flush ngay với mỗi message, handler gọi `ctx.write(...)` trong `channelRead0` rồi flush một lần tại `channelReadComplete()`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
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

public final class BatchingLineServer {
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
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    // Chưa flush riêng cho từng dòng.
                                    ChannelFuture write =
                                        ctx.write("ACK: " + line + "\n");
                                    write.addListener(
                                        ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void channelReadComplete(
                                        ChannelHandlerContext ctx) {
                                    // Đẩy tất cả write chờ từ đợt đọc hiện tại.
                                    ctx.flush();
                                    ctx.fireChannelReadComplete();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel listener = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on 9000");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

### Vì sao mã này hợp lý?

1. `LineBasedFrameDecoder` tách dòng TCP, giữ ranh giới message ở tầng giao thức.
2. `StringDecoder` chuyển inbound frame thành `String`; `StringEncoder` chuyển phản hồi `String` thành outbound bytes.
3. Mỗi `channelRead0` gọi `write`, tạo future để quan sát lỗi, **không ép flush ngay**.
4. `channelReadComplete` là mốc Netty thông báo một đợt xử lý đọc đã hoàn tất, thuận tiện để **gộp các write thuộc đợt đọc** thành một yêu cầu flush.
5. Handler chuyển tiếp `channelReadComplete` qua `ctx.fireChannelReadComplete()` để những inbound handler phía sau vẫn có thể nhận sự kiện.

**Quan trọng:** `channelReadComplete` **không phải ranh giới một message TCP**. Ranh giới message đã được decoder xác định trước đó. Một đợt đọc có thể chứa một, nhiều hoặc không có frame hoàn chỉnh.

### Rủi ro khi dùng batching này

Mẫu batching giả định đường xử lý inbound sẽ kết thúc bằng `channelReadComplete` như thường lệ. Nếu code khác chủ động tạo response ở **ngoài** đợt đọc (ví dụ kết quả truy vấn bất đồng bộ, tác vụ scheduled hoặc notification), không nên chỉ gọi `ctx.write(...)` rồi chờ một `channelReadComplete` không chắc sẽ xuất hiện. Với những response đó, hãy gọi `writeAndFlush(...)` hoặc thiết kế batch có điều kiện flush và timeout rõ ràng.

Khi exception/close xảy ra trước flush, write pending có thể thất bại hoặc bị loại bỏ theo vòng đời channel. **Không thiết kế giao thức dựa trên niềm tin rằng đóng channel sẽ tự flush mọi dữ liệu.**

## 7. ChannelFuture: write đã hoàn tất khi nào?

Các API write bất đồng bộ trả về `ChannelFuture`. Khi thực hiện:

```java
ChannelFuture future = ctx.writeAndFlush(response);

future.addListener(f -> {
    if (f.isSuccess()) {
        // Hoàn tất thao tác local write theo Netty.
    } else {
        Throwable cause = f.cause();
        // Ghi log phù hợp và xử lý lỗi.
        ctx.close();
    }
});
```

Callback sẽ được gọi khi future hoàn tất. Lời gọi `writeAndFlush()` **không đồng nghĩa future đã thành công tại thời điểm hàm trả về**.

Kết quả:

| Quan sát | Có thể suy ra | Không thể suy ra |
| --- | --- | --- |
| `write(...)` trả future | Đã bắt đầu một thao tác outbound | Message đã được flush |
| `flush()` được gọi | Có yêu cầu đẩy những write đang chờ | Mọi byte đã đến peer |
| `future.isSuccess() == true` | Netty đã hoàn tất thao tác local write | Peer đã đọc, giải mã hoặc commit nghiệp vụ |
| `future.cause() != null` | Thao tác write thất bại | Peer chắc chắn chưa nhận **bất kỳ** byte nào của message |
| Peer gửi ACK nghiệp vụ hợp lệ | Có thể xác nhận sự kiện theo hợp đồng giao thức | Tất cả side effect khác đã hoàn tất nếu hợp đồng ACK không định nghĩa |

### Vì sao không dùng sync trong handler?

`ChannelFuture.sync()` và `await()` là các thao tác **chờ chặn**. Trong callback chạy trên event loop, sử dụng chúng có thể làm nghẽn hoặc deadlock vì event loop còn phải xử lý chính I/O đang chờ.

**Sai:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String message)
        throws InterruptedException {
    ctx.writeAndFlush("ACK\n").sync(); // Không chặn event loop.
}
```

**Đúng:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String message) {
    ctx.writeAndFlush("ACK\n")
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

Trong luồng `main` dùng để điều phối startup/shutdown, ví dụ `bootstrap.bind(9000).sync()` có thể chấp nhận được vì không chạy trong I/O event loop.

### Lưu ý về nhiều future trong một batch

```java
ChannelFuture first = ctx.write("A\n");
ChannelFuture second = ctx.write("B\n");
ctx.flush();

first.addListener(...);
second.addListener(...);
```

Từng future đại diện cho **write tương ứng**, không phải một future tổng hợp của cả batch. Nếu muốn biết mọi write đã hoàn thành, ứng dụng cần theo dõi tất cả future, hoặc sử dụng cơ chế kết hợp promise phù hợp, thay vì chỉ quan sát một future rồi suy ra mọi message trong batch đã thành công.

## 8. Flush và partial write ở tầng socket

Sau `flush()`, không có cam kết rằng kernel có thể nhận hết toàn bộ byte ngay lập tức. Socket TCP non-blocking có thể chỉ ghi được một phần, hoặc tạm thời không ghi được thêm.

```text
Netty flush một buffer chứa 20 KB
             |
             v
Transport thử ghi: 8 KB được chấp nhận
             |
             v
12 KB vẫn pending ở phía Netty
             |
             v
EventLoop theo dõi khả năng ghi của socket
             |
             v
Lần ghi tiếp theo hoàn tất phần còn lại
             |
             v
ChannelFuture của write hoàn tất thành công
```

Netty quản lý phần lớn logic partial write ở transport; handler không phải tự viết vòng lặp `SocketChannel.write(ByteBuffer)`. Tuy nhiên, ứng dụng vẫn phải giới hạn lượng dữ liệu đang chờ nếu phía nhận không đọc kịp.

**Không nhầm các thao tác:**

- `write` không tương đương `SocketChannel.write` gọi ngay tại handler; có thể có encoder, thread handoff và queue ở giữa.
- `flush` không đồng nghĩa một system call `send` duy nhất.
- `writeAndFlush` không đồng nghĩa một TCP segment; TCP tiếp tục có thể gộp, tách hoặc truyền lại dữ liệu.
- TCP send buffer thuộc kernel khác với Netty pending outbound buffer.

### Trường hợp UDP

Với UDP, ứng dụng thường ghi một `DatagramPacket` qua `DatagramChannel`:

```java
DatagramPacket packet = new DatagramPacket(
    Unpooled.copiedBuffer("PING", StandardCharsets.US_ASCII),
    new InetSocketAddress("192.0.2.10", 9001)
);
channel.writeAndFlush(packet);
```

Lời gọi `writeAndFlush` yêu cầu đưa datagram ra transport, nhưng **không tạo ACK hay bảo đảm UDP datagram đã đến peer**. UDP giữ ranh giới datagram ở giao thức transport, khác TCP byte stream; dù vậy ứng dụng vẫn phải kiểm tra lỗi write và quản lý buffer đúng ownership.

## 9. Khi nào nên gộp nhiều write rồi flush một lần?

Việc flush từng message nhỏ có thể tăng overhead của outbound pipeline và các thao tác I/O, nhất là khi tần suất message cao. Gộp write cho phép Netty/transport tận dụng batching, nhưng **đổi lại có thể tăng độ trễ nếu giữ dữ liệu quá lâu**.

| Tình huống | Chính sách thường hợp lý | Lý do |
| --- | --- | --- |
| RPC phản hồi nhỏ, cần độ trễ thấp | `writeAndFlush(response)` | Yêu cầu flush ngay sau khi có response |
| Nhiều phản hồi phát sinh trong một đợt đọc | `write(...)` cho từng response, `flush()` ở `channelReadComplete` | Giảm số lần yêu cầu flush mà không phụ thuộc timer dài |
| Đẩy nhiều message trong một batch đã biết trước | Nhiều `write(...)`, một `flush()` sau batch | Thực hiện flush rõ ràng tại ranh giới batch |
| Streaming lượng lớn | Dựa vào chunking, quota, writability và chính sách flush phù hợp | Không chất vô hạn byte unflushed |
| Notification không có inbound trigger | `writeAndFlush(...)` hoặc batch có timer flush | Tránh giữ write mãi do không có readComplete |
| Shutdown có pending data | Quy trình drain/flush có timeout và quan sát future | Đóng channel ngay không bảo đảm peer nhận dữ liệu |

Ví dụ gửi một batch:

```java
for (String line : lines) {
    ctx.write(line + "\n");
}
ctx.flush();
```

Nếu danh sách cực lớn, vòng lặp này có thể làm tăng pending bytes và chiếm event loop lâu. Hãy chia thành các lô có giới hạn, kiểm tra backpressure và cho những channel khác cơ hội chạy. **Batching không phải lý do bỏ kiểm soát bộ nhớ.**

### Flush theo timer

Một hệ thống có thể flush mỗi vài mili-giây hoặc khi đạt ngưỡng byte nhất định. Chính sách kiểu này phải có **điều kiện flush chắc chắn**, xử lý khi channel đóng và hủy timer đúng vòng đời. Nếu timer chạy trên event loop, callback cần ngắn và không blocking.

Netty cũng có `FlushConsolidationHandler`, có thể hỗ trợ gộp một số yêu cầu flush trong pipeline tùy cấu hình và workload. Nó **không thay thế** giới hạn pending message hay hợp đồng latency của ứng dụng; cần benchmark trước khi dùng.

## 10. Backpressure: đã write nhưng channel chưa thể ghi kịp

Giả sử server đẩy dữ liệu nhanh hơn client đọc. Dù gọi `writeAndFlush()` liên tục, dữ liệu có thể dồn vào pending outbound queue.

```mermaid
flowchart LR
    P["Producer / business"]
    Q["Queue ứng dụng<br/>có quota?"]
    N["Pending writes Netty<br/>isWritable / watermarks"]
    K["Kernel TCP send buffer"]
    C["Client đọc chậm"]
    P --> Q --> N --> K --> C
```

Netty cung cấp:

- `channel.isWritable()`: tín hiệu channel hiện có thể tiếp tục nhận write theo các quy tắc writability.
- `channelWritabilityChanged(...)`: sự kiện khi trạng thái writability thay đổi.
- `ChannelOption.WRITE_BUFFER_WATER_MARK`: ngưỡng cao/thấp để phản ánh áp lực của pending bytes phía Netty.
- `channel.bytesBeforeUnwritable()` / `bytesBeforeWritable()` trên những API hỗ trợ: số byte ước tính đến khi thay đổi trạng thái, không phải lời hứa rằng kernel sẽ nhận tương ứng.

Ví dụ cấu hình:

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Một handler có thể quan sát thay đổi để dừng/tiếp tục producer:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        // Cho producer phía trên tiếp tục theo quota đã định.
        resumeProducing();
    } else {
        // Tạm dừng hoặc giảm tốc producer; không tích lũy vô hạn.
        pauseProducing();
    }
    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducing()` và `pauseProducing()` trong snippet là các hàm minh họa do ứng dụng tự định nghĩa. Chúng không phải API dựng sẵn của Netty.

**Đừng coi `flush()` là cách xóa backpressure.** Nó chỉ yêu cầu đẩy dữ liệu; nếu phía nhận không tiêu thụ hoặc mạng bị nghẽn, byte vẫn có thể pending. Ngược lại, `write` nhiều mà không `flush` sẽ giữ những entry chưa flush, và chúng cũng chiếm tài nguyên.

Writability ở phía Netty **khác** send buffer size `SO_SNDBUF` của kernel; quota của ứng dụng, Netty và socket phải được quản lý theo từng tầng. Một channel writable cũng không đồng nghĩa có thể ghi vô hạn mà không gặp backpressure ngay sau đó.

## 11. ByteBuf, reference counting và quyền sở hữu khi write

`ByteBuf` có thể dùng vùng nhớ heap hoặc direct và thường theo cơ chế **reference counting**. Khi truyền một `ByteBuf` vào đường outbound, application phải xác định rõ ai sở hữu nó.

### 11.1. Gửi một buffer mới

```java
ByteBuf payload = ctx.alloc().buffer();
payload.writeBytes(new byte[] {0x01, 0x02, 0x03});

// Chuyển ownership của payload cho đường outbound.
// Không tự release payload ngay sau lệnh writeAndFlush.
ChannelFuture f = ctx.writeAndFlush(payload);
f.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

Nếu lập tức gọi `payload.release()` sau khi trao buffer cho Netty, transport có thể dùng buffer đã bị giải phóng, gây `IllegalReferenceCountException` hoặc lỗi dữ liệu. Theo đường write thông thường, Netty có trách nhiệm giải phóng message khi ghi thành công hoặc bị loại bỏ do lỗi.

Không giữ buffer trong queue riêng sau khi trao ownership trừ khi đã chủ động `retain()` hoặc tạo copy theo đúng yêu cầu.

### 11.2. Echo lại inbound ByteBuf trong SimpleChannelInboundHandler

`SimpleChannelInboundHandler<ByteBuf>` có thể tự release message inbound sau `channelRead0` ở cấu hình mặc định. Để dùng dữ liệu làm message outbound bất đồng bộ, cần giữ thêm một reference.

```java
public final class ByteEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf incoming) {
        // retainedDuplicate giữ reference phù hợp cho outbound.
        ByteBuf response = incoming.retainedDuplicate();

        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
```

Trong ví dụ này:

- Inbound `incoming` được handler tự release sau callback.
- Outbound `response` đã được retain để còn hợp lệ sau callback; Netty tiếp nhận quyền sở hữu khi write.
- Một slice/duplicate có thể **chia sẻ vùng byte** với buffer gốc. Không thay đổi nội dung đang chờ gửi nếu muốn giữ dữ liệu ổn định; dùng `copy()` khi cần bản sao độc lập.
- Đừng vô tình retain vô hạn hoặc release hai lần. Cần biết mỗi handler/decoder chuyển ownership thế nào.

### 11.3. Một message được write hai lần?

Nếu gửi cùng một `ByteBuf` hai lần vào outbound mà không giữ thêm reference hoặc tạo bản sao, cả hai đường ghi có thể cùng tiêu thụ một đối tượng reference-counted, gây double-release hoặc dữ liệu sai.

**Cách an toàn:** tạo buffer riêng cho từng write hoặc dùng `retainedDuplicate()`/`copy()` đúng hợp đồng ownership. Đồng thời xét dữ liệu có bị thay đổi giữa hai lời ghi không. Với encoder có khả năng mutate reader index, chia sẻ cùng instance càng cần thận trọng.

## 12. Codec, TLS và flush: không phải chỉ có một bộ đệm

Trong một pipeline có TLS, việc ghi một message có thể đi qua nhiều bước:

```text
Business handler
   |
   | write(response)
   v
Ứng dụng encoder (String / JSON / protobuf → bytes)
   |
   v
SslHandler (TLS encryption)
   |
   v
Netty transport / ChannelOutboundBuffer
   |
   v
Kernel TCP socket
```

Trong thực tế, `SslHandler` có thể quản lý việc mã hóa và các trạng thái handshake/flush riêng theo giao thức TLS. Gọi `writeAndFlush` trên outbound business message yêu cầu đi qua toàn bộ đường outbound phù hợp; nhưng **không thể suy ra một message tương ứng chính xác một TLS record hay một TCP segment**.

TLS handshake còn có các thông điệp điều khiển riêng. Đừng kết luận “write future success” là peer đã xác thực chứng chỉ hoặc đã hiểu nội dung ứng dụng. Cần quan sát handshake future, kiểm tra chứng chỉ/hostname khi đóng vai trò client và thực hiện framing/codec sau lớp giải mã TLS.

### Thứ tự handler ảnh hưởng đến outbound

Giả sử pipeline được thêm:

```java
ch.pipeline().addLast(
    sslContext.newHandler(ch.alloc()),
    new LineBasedFrameDecoder(8192),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new BusinessHandler()
);
```

Khi `BusinessHandler` gọi `ctx.writeAndFlush(String)`, outbound đi ngược qua `StringEncoder` và `SslHandler` nằm phía trước, nên dữ liệu được encode rồi mã hóa. Nếu đặt encoder **sau BusinessHandler** và vẫn dùng `ctx.write...`, outbound có thể bỏ qua encoder.

## 13. Đóng channel, write lỗi và dữ liệu còn pending

Một lời gọi `channel.close()` có thể khiến các thao tác outbound pending chưa hoàn tất bị thất bại hoặc loại bỏ. Vì vậy không thể dựa vào mẫu:

```java
ctx.write("GOODBYE\n");
ctx.close();  // Không bảo đảm "GOODBYE" đã được ghi thành công.
```

Nếu cần cố gắng gửi một thông điệp cuối trước khi đóng, có thể sử dụng:

```java
ctx.writeAndFlush("GOODBYE\n")
   .addListener(ChannelFutureListener.CLOSE);
```

Listener đóng channel khi lời write hoàn tất **thành công hoặc thất bại**, tùy hợp đồng của listener đóng. Cách này cải thiện thứ tự local write-before-close nhưng **vẫn không bảo đảm** peer đã nhận hay xử lý `GOODBYE`. Muốn xác nhận nghiệp vụ phải chờ ACK phù hợp và đặt timeout cho quy trình shutdown.

### Những thứ cần quyết định trong teardown

- Có tiếp nhận thêm message từ producer hay không?
- Có giới hạn thời gian cho việc drain pending writes trước khi đóng không?
- Nếu peer chậm và write future không hoàn tất, làm sao hủy/gỡ request và giải phóng tài nguyên?
- Với TLS, có cần thủ tục đóng phiên TLS tương ứng trước khi đóng socket không?
- Các scheduled task, retry, heartbeat và business promise nào phải bị hủy/hoàn tất?
- ByteBuf/handler custom còn giữ quyền sở hữu buffer nào ngoài outbound queue?

Khi không thể drain trong deadline, lựa chọn đóng cưỡng bức có thể hợp lý, nhưng ứng dụng phải xử lý yêu cầu còn pending theo chính sách rõ ràng.

## 14. Kiểm thử write và flush bằng EmbeddedChannel

`EmbeddedChannel` cho phép chạy outbound pipeline trong bộ nhớ để quan sát hành vi `write` và `flush` mà không cần mở TCP socket.

**Chú ý khi viết test:** phương thức hỗ trợ `EmbeddedChannel.writeOutbound(...)` có thể thực hiện cả write và flush theo hành vi helper của nó. Nếu đang kiểm thử **sự khác biệt giữa write và flush**, hãy gọi trực tiếp `channel.write(...)` / `channel.flush()`.

Ví dụ JUnit 5:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WriteFlushTest {
    @Test
    void writeWaitsForFlushButWriteAndFlushExposesOutbound() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new StringEncoder(StandardCharsets.UTF_8));

        try {
            channel.write("A");
            channel.write("B");

            // Chưa yêu cầu flush, không có outbound message hoàn tất.
            assertNull(channel.readOutbound());

            channel.flush();
            channel.runPendingTasks();

            ByteBuf a = channel.readOutbound();
            ByteBuf b = channel.readOutbound();
            try {
                assertNotNull(a);
                assertNotNull(b);
                assertEquals("A", a.toString(StandardCharsets.UTF_8));
                assertEquals("B", b.toString(StandardCharsets.UTF_8));
                assertNull(channel.readOutbound());
            } finally {
                if (a != null) a.release();
                if (b != null) b.release();
            }

            // Với writeAndFlush, không cần một lời flush riêng.
            channel.writeAndFlush("C");
            channel.runPendingTasks();

            ByteBuf c = channel.readOutbound();
            try {
                assertNotNull(c);
                assertEquals("C", c.toString(StandardCharsets.UTF_8));
            } finally {
                if (c != null) c.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test này kiểm tra tính nhất quán của outbound pipeline và semantics của API trong `EmbeddedChannel`. Nó **không chứng minh** số TCP packet được phát ra, syscalls của kernel, hiệu quả batching ở production hay thời gian peer nhận dữ liệu. Đối với những điều đó cần integration test TCP thật và benchmark.

### Các tình huống nên kiểm thử thêm

| Tình huống | Kỳ vọng |
| --- | --- |
| Gọi `write` hai lần rồi `flush` | Cả hai message được đưa qua outbound theo thứ tự |
| `write` mà chưa `flush` | Không mặc định quan sát được dữ liệu đã hoàn tất transport |
| `writeAndFlush` một message | Outbound được yêu cầu flush ngay |
| Outbound encoder đứng sai phía so với `ctx.write` | Phát hiện lỗi thiếu encode hoặc handler không được gọi |
| Future ghi thất bại | Listener nhận cause; ứng dụng xử lý đóng/retry phù hợp |
| `ByteBuf` được gửi từ `SimpleChannelInboundHandler` | Retain/release cân bằng; không có `IllegalReferenceCountException` |
| Hai write pending rồi channel đóng | Không coi mọi future là thành công nếu chưa flush/hoàn tất |
| Client đọc chậm | Pending bytes có quota; channel writability được xử lý |
| `writeAndFlush` lặp với payload lớn | Không blocking event loop; đo latency/CPU/queue |
| Pipeline có TLS và codec | Outbound đi qua encoder và mã hóa đúng thứ tự |

## 15. Chọn chính sách flush theo mục tiêu hệ thống

Không có một lựa chọn duy nhất tốt nhất trong mọi trường hợp.

### 15.1. Dịch vụ RPC độ trễ thấp

Một RPC server thường tạo response rồi gọi `writeAndFlush(response)` để giảm thời gian phản hồi. Dù vậy, response cần encoder/framing đúng và `ChannelFuture` chỉ cho biết hoàn tất ghi local. Deadline end-to-end được xác nhận bởi response/ACK ở phía gọi, không phải bởi flush.

### 15.2. Gateway thiết bị có lưu lượng đều

Một gateway có thể nhận nhiều bản tin trong một đợt đọc, tính toán ACK nhanh rồi dùng `write` cho từng ACK và `flush` tại `channelReadComplete`. Cách này tiết kiệm overhead flush trong một chu kỳ nhưng vẫn cho ACK ra sớm sau khi đợt đọc hoàn tất. Cần tránh gọi database đồng bộ trên event loop và cần giới hạn queue khi thiết bị đọc chậm.

### 15.3. Streaming khối lượng lớn

Streaming dữ liệu dung lượng lớn cần chia chunk và quản lý tiến độ. Không nên dùng một vòng lặp tạo hàng triệu `ByteBuf` với `write` rồi cuối cùng mới flush; nó có thể làm tăng pending memory quá mức. Nên gắn producer với khả năng ghi của channel, giới hạn số byte chưa hoàn tất, hủy task khi channel đóng và theo dõi thất bại ghi.

### 15.4. TLS hoặc kết nối qua mạng chậm

Với TLS, việc flush quá thường xuyên có thể làm tăng chi phí xử lý record/đường outbound, còn batch quá lớn có thể tăng latency. Hãy đo trên workload và cấu hình thật, không suy đoán rằng một `flush` tương đương một TLS record hoặc một TCP packet.

## 16. Những lỗi phổ biến cần tránh

**Lỗi 1 — Gọi `write` rồi quên flush.** Message có thể mãi nằm trong hàng chờ. Giải pháp: xác định rõ sự kiện flush, hoặc dùng `writeAndFlush` khi cần gửi ngay.

**Lỗi 2 — Tưởng `flush()` gửi xong và peer đã nhận.** Flush chỉ là yêu cầu đẩy dữ liệu qua transport; phải chờ write future cho hoàn tất local và dùng ACK nghiệp vụ nếu cần xác nhận peer.

**Lỗi 3 — Gọi `flush` cho từng byte để tránh partial write.** Partial write là đặc tính I/O non-blocking và Netty xử lý ở transport. Flush liên tục không loại bỏ nó.

**Lỗi 4 — Coi một `writeAndFlush` là một message TCP ở bên nhận.** TCP không giữ ranh giới. Cần framing/codec.

**Lỗi 5 — Gọi `ctx.writeAndFlush` nhưng encoder nằm sai phía.** Outbound bắt đầu tại context và đi về HEAD; kiểm tra thứ tự handler.

**Lỗi 6 — Bỏ qua ChannelFuture.** Khi socket đóng hoặc write thất bại, không quan sát `cause()` khiến ứng dụng mất dữ liệu âm thầm hoặc không dọn request.

**Lỗi 7 — Gọi `future.sync()` trong event loop.** Có thể gây block/deadlock; dùng listener.

**Lỗi 8 — Release ByteBuf sau khi chuyển cho outbound.** Có thể làm transport dùng buffer đã giải phóng. Phải tuân thủ ownership và retain khi chia sẻ.

**Lỗi 9 — Gọi `writeAndFlush` không giới hạn trên client chậm.** Pending outbound memory vẫn có thể tăng; cần backpressure, quota và chính sách từ chối/đóng.

**Lỗi 10 — Đóng channel ngay sau một `write` chưa flush.** Không có bảo đảm pending data đã được gửi; cần chiến lược drain/close có quan sát.

**Lỗi 11 — Gộp batch nhưng không có điểm flush chắc chắn.** Với response sinh từ scheduler hoặc callback bất đồng bộ, có thể không còn `channelReadComplete` nào để kích hoạt flush; dùng explicit flush hoặc timer hợp lệ.

**Lỗi 12 — Dựa vào test EmbeddedChannel để kết luận về TCP packet.** EmbeddedChannel kiểm tra logic API/pipeline; mạng thật cần integration test và phép đo riêng.

## 17. Câu hỏi tự kiểm tra

1. `ctx.write(msg)` và `ctx.writeAndFlush(msg)` khác nhau ở thao tác nào?
2. `ctx.flush()` có trả `ChannelFuture` cho toàn bộ batch không? Vậy quan sát lỗi từng write bằng cách nào?
3. Tại sao `ctx.channel().writeAndFlush(msg)` có thể đi qua những outbound handler khác với `ctx.writeAndFlush(msg)`?
4. Một pipeline có `StringEncoder` **sau** handler nghiệp vụ. Vì sao handler gọi `ctx.writeAndFlush(String)` có thể gặp lỗi?
5. Tại sao hai lần `writeAndFlush` trên TCP không bảo đảm peer nhận hai lần `read`?
6. `ChannelFuture` thành công có thể bảo đảm peer đã xử lý message chưa? Nếu không, cần gì thêm?
7. Trong batch gồm ba `write` và một `flush`, future nào đại diện cho kết quả tổng của cả batch?
8. Vì sao flush tại `channelReadComplete` có thể giảm overhead? Khi nào chỉ dựa vào `channelReadComplete` là sai?
9. Một `SimpleChannelInboundHandler<ByteBuf>` muốn echo inbound buffer cần lưu ý gì về reference counting?
10. Vì sao `flush` không giải quyết được việc client nhận chậm và Netty outbound queue tăng?
11. Khi phải gửi thông điệp cuối rồi đóng channel, nên dùng pattern nào để quan sát thứ tự hoàn tất local write?
12. `writeAndFlush` cho UDP có nghĩa datagram đã đến peer không? Nếu chưa, giao thức cần cơ chế xác nhận nào?

**Bài thực hành:** tạo một `EmbeddedChannel` có `StringEncoder` và chứng minh `write("A")`/`write("B")` chỉ xuất hiện ở outbound khi `flush()`, còn `writeAndFlush("C")` không cần lệnh flush riêng. Sau đó xây dựng server TCP dòng văn bản dùng `channelReadComplete` để batch ACK; kiểm thử bằng nhiều dòng liên tiếp. Bổ sung lỗi write do đóng channel và kiểm tra listener, thử đặt encoder sai vị trí để hiểu outbound traversal; cuối cùng đo số byte pending khi client đọc chậm và áp dụng write buffer watermarks.

## 18. Ghi nhớ

**`write` thêm message vào đường ghi, `flush` yêu cầu đẩy những write còn chờ, còn `writeAndFlush` kết hợp cả hai**. Các thao tác này bất đồng bộ và đi qua `ChannelPipeline` theo hướng outbound; điểm gọi từ `Channel` hay `ChannelHandlerContext` quyết định các handler được duyệt. Dữ liệu có thể cần nhiều lần ghi non-blocking trước khi future hoàn tất; flush không tạo ranh giới message TCP và không xác nhận peer đã xử lý. Ứng dụng phải quản lý framing, `ByteBuf` ownership, backpressure, lỗi future và vòng đời channel. Dùng `writeAndFlush` khi ưu tiên độ trễ, dùng nhiều `write` rồi một `flush` khi có ranh giới batch rõ ràng, và luôn đo/kiểm thử hành vi thực tế trên workload phù hợp.
