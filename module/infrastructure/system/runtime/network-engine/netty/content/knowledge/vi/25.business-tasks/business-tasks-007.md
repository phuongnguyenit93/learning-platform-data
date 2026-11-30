# Quyền sở hữu ByteBuf qua ranh giới luồng

> **Chương:** Tác vụ nghiệp vụ  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop.  
> **Trọng tâm:** Khi chuyển dữ liệu từ Netty `EventLoop` sang business worker, phải thiết kế **quyền sở hữu và thời điểm giải phóng `ByteBuf`**; đồng thời không tạo truy cập đồng thời không an toàn hoặc tích lũy buffer vô hạn.

## 1. Bài toán: request còn đang xử lý khi handler đã trả về

Giả sử TCP server nhận một frame nhị phân. Netty đọc socket và chuyển một `ByteBuf` đến `channelRead0()`. Để tránh chặn `EventLoop`, lập trình viên đẩy tác vụ phân tích frame hoặc gọi dịch vụ nghiệp vụ sang một worker thread. Worker chạy sau khi `channelRead0()` đã kết thúc.

Nếu handler đang dùng `SimpleChannelInboundHandler<ByteBuf>` với chế độ `autoRelease=true` (mặc định), Netty **tự gọi release** đối với message vừa xử lý khi `channelRead0()` trả về. Worker vẫn cố đọc đối tượng đã giải phóng, dẫn tới `IllegalReferenceCountException`, dữ liệu sai hoặc các lỗi khó tái hiện khi bộ nhớ pooled được tái sử dụng.

Ví dụ nguy hiểm:

```java
// SAI: SimpleChannelInboundHandler sẽ tự release msg sau channelRead0().
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> {
        // Worker có thể chạy sau khi msg.refCnt() đã về 0.
        int opcode = msg.readUnsignedByte();
        handle(opcode);
    });
}
```

Lỗi không được sửa bằng việc cho worker chạy nhanh hơn hoặc chỉ thêm `synchronized` quanh `msg`. Vấn đề cốt lõi là **vòng đời của bộ nhớ** và **ai được phép sử dụng nó**.

**Mục tiêu học tập:** sau bài này người học có thể phân biệt lifetime, ownership và thread safety; hiểu `retain()` / `release()`; chọn copy hay chuyển ownership; viết mã offload có cleanup ở mọi đường kết thúc; nhận biết rò rỉ memory và use-after-release; kiểm thử hành vi dưới concurrency, rejection và đóng Channel.

## 2. Ba khái niệm khác nhau: lifetime, ownership, thread confinement

| Khái niệm | Câu hỏi cần trả lời | Minh họa |
| --- | --- | --- |
| **Lifetime** | Dữ liệu còn hợp lệ trong bao lâu? | `refCnt() > 0` trước khi đọc; về 0 thì không được dùng |
| **Ownership** | Ai có nghĩa vụ giải phóng tham chiếu đã sở hữu? | Handler, queue, worker hoặc thành phần outbound |
| **Thread confinement** | Luồng nào đang được phép đọc/ghi vào buffer/state? | `EventLoop` nhận inbound; worker xử lý dữ liệu được bàn giao |

`Reference counting` quản lý **thời gian sống của bộ nhớ**, không tự biến `ByteBuf` thành cấu trúc dữ liệu thread-safe. Nhiều `ByteBuf` có các index như `readerIndex`, `writerIndex` và có thể cùng nhìn vào một vùng bộ nhớ. Khi hai thread đồng thời đọc/ghi hoặc thay đổi indexes của cùng object mà không có quy ước, việc `retain()` không ngăn data race.

Một giao thức ownership đơn giản và dễ kiểm tra:

1. Khi một thành phần **nhận** một reference-counted message mà nó có quyền sở hữu, nó phải tiếp tục chuyển quyền sở hữu hoặc giải phóng đúng một lần.
2. Nếu cần hai thành phần giữ message **đồng thời**, phải tạo thêm một phần ownership bằng cơ chế giữ tham chiếu thích hợp, và mỗi phần ownership được trả tương ứng.
3. Khi bắt đầu offload, xác định rõ **thời điểm handoff**. Sau đó chủ sở hữu cũ không truy cập dữ liệu mà worker có thể đang thao tác.
4. Nếu enqueue bị từ chối, chưa có worker nào nhận ownership; phía enqueue phải dọn phần reference đã giữ.
5. `close()` Channel không làm mọi task và buffer do application giữ tự được giải phóng. Cần thiết kế cleanup cho việc hủy, dừng pool và callback thất bại.

### 2.1. `ByteBuf` dùng reference counting ra sao?

`ByteBuf` thường khởi đầu với reference count dùng được, thường là 1 đối với một buffer vừa được cấp phát. Gọi `retain()` nhận thêm một phần tham chiếu; gọi `release()` trả bớt. Khi reference count chạm 0, các thao tác trên vùng nhớ đó không còn hợp lệ. Với pooled buffer, vùng nhớ có thể được tái sử dụng.

```java
ByteBuf buf = alloc.buffer(16);
try {
    buf.writeInt(42);
    // buf.refCnt() thường là 1.
    buf.retain();  // Có thêm một ownership cần được trả.
    try {
        use(buf);
    } finally {
        buf.release(); // Trả ownership bổ sung.
    }
} finally {
    buf.release();     // Trả ownership ban đầu.
}
```

Đoạn trên chỉ minh họa cân bằng reference count. **Đừng suy refCnt luôn chính xác bằng một giá trị cụ thể trên mọi dạng wrapper/derived buffer.** Hãy dựa trên hợp đồng của API đã sử dụng và quy tắc mỗi ownership phải được trả.

Nếu một component gọi `release()` quá ít, vùng nhớ sống lâu và có thể leak. Nếu release quá nhiều hoặc dùng sau release, ứng dụng có thể ném `IllegalReferenceCountException` và gây sai dữ liệu.

### 2.2. `SimpleChannelInboundHandler` và `ChannelInboundHandlerAdapter` khác nhau

`SimpleChannelInboundHandler<ByteBuf>` mặc định tự giải phóng message được chấp nhận sau khi `channelRead0()` kết thúc. Vì vậy, chỉ giữ reference bên ngoài callback nếu bạn chủ động giữ phần lifetime bổ sung.

```java
// Handler auto-release:
final class AutoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Chỉ dùng đồng bộ trong callback, không tự release msg ở đây.
        consumeNow(msg);
    }
}
```

Với `ChannelInboundHandlerAdapter`, Netty không tự giải phóng `ByteBuf` chỉ vì `channelRead()` trả về. Nếu handler tiêu thụ message, nó phải `release()` ở cuối; nếu chuyển xuống handler kế tiếp bằng `ctx.fireChannelRead(msg)`, quyền sở hữu được chuyển theo pipeline và handler hiện tại không được release sớm.

```java
// Handler tự quản lý release khi tiêu thụ ByteBuf.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        if (msg instanceof ByteBuf) {
            consumeNow((ByteBuf) msg);
        } else {
            ctx.fireChannelRead(msg); // Chuyển ownership tiếp.
            return;
        }
    } finally {
        if (msg instanceof ByteBuf) {
            ((ByteBuf) msg).release();
        }
    }
}
```

**Không** dùng `ctx.fireChannelRead(msg)` rồi release chính `msg` khi downstream vẫn đang sở hữu và cần xử lý. Nếu handler phải vừa sử dụng buffer độc lập vừa chuyển tiếp, cần thiết kế việc chia sẻ ownership cụ thể.

## 3. Các cách chuyển dữ liệu sang business worker

| Cách | Bộ nhớ và vòng đời | Khi phù hợp | Lưu ý |
| --- | --- | --- | --- |
| **Copy dữ liệu** thành `byte[]`/DTO | Worker sở hữu một bản độc lập, không cần `ByteBuf.release()` | Payload nhỏ/vừa; cần chuyển sang thư viện không dùng Netty | Tốn copy/heap, phải giới hạn kích thước |
| **`retainedDuplicate()`** | Tạo view cùng underlying bytes với lifetime được giữ cho worker | Payload lớn, xử lý read-only, muốn tránh copy | Không sửa dữ liệu gốc song song; worker `release()` |
| **`retainedSlice()` / `readRetainedSlice()`** | Giữ một vùng bytes được chọn | Chỉ cần một phần frame | Lifetime được giữ nhưng nội dung vẫn có thể chia sẻ |
| **Chuyển ownership nguyên vẹn** | Receiver chịu trách nhiệm `release()` cuối cùng | Pipeline custom/manual ownership rõ ràng | Handler auto-release phải được cấu hình/phân bổ khác |
| **`duplicate()` / `slice()` thuần** | View chia sẻ memory, không tự bảo đảm phần ownership bổ sung | Xử lý đồng bộ trong scope còn sống | Không dùng như giải pháp “giữ sống” qua handler auto-release |

**Copy và retain giải quyết hai vấn đề khác nhau.** Copy cung cấp nội dung độc lập, còn retain kéo dài lifetime của cùng storage. Nếu worker chỉ đọc, retained view thường phù hợp khi không có thread nào khác ghi lên storage. Nếu producer tiếp tục sửa buffer, copy sang dữ liệu bất biến là lựa chọn dễ chứng minh an toàn hơn.

### 3.1. Phương án A — copy sang `byte[]`

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // ByteBufUtil.getBytes() trả về bản sao độc lập.
    byte[] payload = ByteBufUtil.getBytes(
            msg, msg.readerIndex(), msg.readableBytes(), true);

    // Dùng queue bounded. Nếu bị reject, byte[] sẽ theo vòng đời GC.
    try {
        workerPool.execute(() -> processPayload(payload));
    } catch (RejectedExecutionException rejected) {
        rejectAndClose(ctx);
    }
    // Handler auto-release msg khi callback kết thúc.
}
```

Với payload đã copy, worker không cần gọi `release()` cho `msg`. Tuy nhiên copy cũng chiếm bộ nhớ; một hàng đợi vô hạn các `byte[]` lớn vẫn có thể gây OutOfMemoryError.

### 3.2. Phương án B — `retainedDuplicate()`

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf ownedByWorker = msg.retainedDuplicate();
    try {
        workerPool.execute(() -> {
            try {
                processReadOnly(ownedByWorker);
            } finally {
                ownedByWorker.release(); // Worker trả phần ownership.
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Chưa có worker nào nhận task: bên enqueue phải release.
        ownedByWorker.release();
        rejectAndClose(ctx);
    }
    // Netty tự release phần ownership inbound của msg.
}
```

Điểm cần tránh: `msg.duplicate()` chỉ tạo một view, **không** thay cho `msg.retainedDuplicate()` nếu muốn kéo dài lifetime qua `channelRead0()`. Tương tự, `readSlice()` không phải `readRetainedSlice()`.

### 3.3. Quy tắc an toàn đồng thời

- Chỉ một thread thao tác trên mutable indices của cùng một `ByteBuf` trong cùng thời điểm, trừ khi có giao thức đồng bộ rõ.
- Không ghi lại vào vùng nhớ có nhiều thread đang đọc bằng retained views; reference counting không ngăn thay đổi nội dung.
- Không cache raw `ByteBuffer` lấy từ `nioBuffer()` như thể đó là copy độc lập. View này có thể phụ thuộc lifetime underlying `ByteBuf`.
- Khi nghiệp vụ chỉ cần mã lệnh, metadata hoặc vài trường, có thể **parse thành DTO bất biến trên EventLoop** rồi chuyển DTO sang worker, tránh giữ cả frame.
- Không tự sửa `readerIndex` của object mà luồng khác đang dùng. Dùng `getXxx(index)` khi muốn đọc không đổi index, hoặc view/index riêng có lifetime được quản lý.
- Cần chứng minh điều kiện an toàn bằng **ownership + concurrency contract**, không chỉ bằng `refCnt() > 0` tại một thời điểm.

## 4. Luồng handoff chuẩn: ai release ở đường thành công và thất bại?

```mermaid
sequenceDiagram
    participant IO as Netty EventLoop
    participant Q as Bounded worker pool
    participant W as Business worker
    IO->>IO: Nhận ByteBuf trong channelRead0
    IO->>IO: owned = msg.retainedDuplicate()
    IO->>Q: execute(task(owned))
    alt Task được nhận
        Note over IO: SimpleChannelInboundHandler auto-release msg
        Q->>W: Chạy task
        W->>W: Đọc owned, tính kết quả
        W->>IO: Lên lịch gửi response
        W->>W: finally owned.release()
    else Queue đầy / pool shutdown
        Q-->>IO: RejectedExecutionException
        IO->>IO: owned.release()
        IO->>IO: Trả lỗi / đóng Channel
        Note over IO: Handler vẫn auto-release msg
    end
```

Hợp đồng cần được viết rõ:

- **Trước `execute()`:** handler sở hữu phần retain mới.
- **Sau khi `execute()` trả về bình thường:** worker task sở hữu phần retain mới, kể cả khi nó vẫn đang chờ trong queue; handler không được release phần đó.
- **Khi `execute()` ném `RejectedExecutionException`:** task chưa được nhận, handler giải phóng phần retain mới.
- **Khi worker hoàn tất hoặc ném lỗi:** khối `finally` giải phóng phần retain của worker.
- **Khi Channel đóng:** không mặc định refCnt đã được trả. Task đã enqueue vẫn cần chạy cleanup hoặc được hủy bằng cơ chế có cleanup tương ứng.
- **Khi callback gửi response không thể lên lịch:** trả ownership của buffer **vẫn phải xảy ra**; không để cleanup phụ thuộc vào callback thành công.

Một cách kiểm tra rất có ích là vẽ “sổ cái ownership” cho từng reference:

| Đường đi | Ownership inbound gốc | Ownership do retain | Kết quả |
| --- | --- | --- | --- |
| Xử lý đồng bộ, không offload | Handler auto-release | Không có | Đủ |
| Enqueue thành công | Handler auto-release | Worker `finally release` | Đủ |
| Enqueue bị từ chối | Handler auto-release | Handler release trong nhánh catch | Đủ |
| Worker ném ngoại lệ | Handler auto-release | Worker `finally release` | Đủ |
| Channel đóng trước khi worker xong | Handler auto-release | Worker vẫn release khi hoàn tất | Không gửi response; không leak |
| Task bị lấy khỏi queue và hủy | Handler auto-release | Thành phần hủy phải release | Phải thiết kế rõ |
| Cả worker và handler cùng release phần retain | Handler auto-release | Double release | **Lỗi** |
| Không bên nào release phần retain | Handler auto-release | Reference bị giữ mãi | **Leak** |

## 5. Ví dụ chạy được: Netty server chuyển ByteBuf sang bounded worker pool

Ví dụ dùng **Netty 4.1.x, JDK 17**. Protocol là TCP frame có **4 byte độ dài big-endian** theo sau bởi dữ liệu UTF-8. Client gửi một frame, server xử lý chữ hoa trên business worker rồi trả response với length prefix. Vì bài học tập trung vào ownership, worker được mô phỏng xử lý CPU nhẹ và giữ payload read-only; mã không dựa vào framework HTTP hay các message queue ngoài.

Server dùng `LengthFieldBasedFrameDecoder` để tách frame; `StringEncoder` và `LengthFieldPrepender` tạo response. `SimpleChannelInboundHandler<ByteBuf>` vẫn auto-release inbound, nên phải có `retainedDuplicate()` trước khi enqueue.

```text
Socket TCP
  -> LengthFieldBasedFrameDecoder
  -> HandoffHandler<ByteBuf> [EventLoop]
       |  retainedDuplicate() + execute()
       v
     ThreadPoolExecutor [worker] -> compute result (String)
       |  schedule response on EventLoop
       v
     StringEncoder -> LengthFieldPrepender -> TCP socket
```

### 5.1. Mã server

Tạo file `ByteBufHandoffServer.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class ByteBufHandoffServer {
    private static final int PORT = 9007;
    private static final int MAX_FRAME_BYTES = 16 * 1024;

    // Đặt giới hạn: 4 task running + 32 task trong queue.
    // AbortPolicy không chạy code blocking ngay trên EventLoop.
    private static final ThreadPoolExecutor BUSINESS =
            new ThreadPoolExecutor(
                    4, 4, 0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(32),
                    new ThreadPoolExecutor.AbortPolicy());

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup accept = new NioEventLoopGroup(1);
        NioEventLoopGroup io = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(accept, io)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                    .addLast("frameDecoder",
                                            new LengthFieldBasedFrameDecoder(
                                                    MAX_FRAME_BYTES,
                                                    0, 4, 0, 4))
                                    // Outbound đi ngược về phía socket.
                                    // StringEncoder phải chạy trước prepender.
                                    .addLast("lengthPrepender",
                                            new LengthFieldPrepender(4))
                                    .addLast("responseEncoder",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("business",
                                            new HandoffHandler(BUSINESS));
                        }
                    });

            Channel server = bootstrap.bind(PORT).sync().channel();
            System.out.println("ByteBuf handoff server on :" + PORT);
            server.closeFuture().sync();
        } finally {
            // Đây là đoạn main, không chạy trong EventLoop.
            // Cho tasks đã nhận cơ hội giải phóng buffer.
            BUSINESS.shutdown();
            if (!BUSINESS.awaitTermination(30, TimeUnit.SECONDS)) {
                System.err.println("Business tasks still running at shutdown");
            }
            accept.shutdownGracefully().syncUninterruptibly();
            io.shutdownGracefully().syncUninterruptibly();
        }
    }

    // Mỗi child Channel dùng một handler instance riêng.
    private static final class HandoffHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final ThreadPoolExecutor workers;

        HandoffHandler(ThreadPoolExecutor workers) {
            this.workers = workers;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            // Đảm bảo lifetime cho worker, chia sẻ bytes read-only.
            final ByteBuf owned = frame.retainedDuplicate();

            try {
                workers.execute(() -> {
                    try {
                        String response = processFrame(owned);

                        // ctx.executor() trong pipeline này là EventLoop.
                        try {
                            ctx.executor().execute(() -> {
                                if (ctx.channel().isActive()) {
                                    ctx.writeAndFlush(response)
                                            .addListener(
                                                ChannelFutureListener
                                                        .CLOSE_ON_FAILURE);
                                }
                                // Channel đóng: bỏ response, không dùng owned.
                            });
                        } catch (RejectedExecutionException eventLoopClosed) {
                            // Netty đang shutdown; vẫn release ở finally.
                        }
                    } catch (Exception businessFailure) {
                        try {
                            ctx.executor().execute(ctx::close);
                        } catch (RejectedExecutionException eventLoopClosed) {
                            // Callback không thể chạy; finally vẫn release.
                        }
                    } finally {
                        // Chỉ worker trả ownership được giữ bằng retain.
                        owned.release();
                    }
                });
            } catch (RejectedExecutionException poolFull) {
                // Task chưa được nhận. Worker sẽ không release.
                owned.release();
                // Protocol demo: trả lỗi ngắn rồi đóng để giảm tải.
                ctx.writeAndFlush("BUSY")
                        .addListener(ChannelFutureListener.CLOSE);
            }
            // Khi return: SimpleChannelInboundHandler auto-release frame.
        }

        private static String processFrame(ByteBuf owned) {
            // Chỉ worker đọc owned; không thread nào ghi vào bytes này.
            byte[] bytes = ByteBufUtil.getBytes(
                    owned, owned.readerIndex(), owned.readableBytes(), true);
            String text = new String(bytes, StandardCharsets.UTF_8);
            return "OK:" + text.toUpperCase(Locale.ROOT);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Transport or protocol failed: " + cause);
            ctx.close();
        }
    }
}
```

**Lưu ý về thứ tự outbound:** Khi handler gọi `ctx.writeAndFlush(String)`, outbound chạy ngược pipeline: `StringEncoder` đổi `String` thành byte; `LengthFieldPrepender` thêm 4 byte độ dài; sau đó mới tới transport. Đặt các handler này sai thứ tự hoặc gọi `writeAndFlush()` từ context khác trong pipeline có thể thay đổi handler outbound đi qua.

**Lifetime của `owned` không phụ thuộc response:** Worker copy bytes cần thiết, tính ra `String` rồi đặt callback trả response. Worker gọi `owned.release()` trong `finally`; callback không giữ `ByteBuf`. Đây là cách giảm ràng buộc ownership giữa việc xử lý nghiệp vụ và việc ghi socket.

**Những giới hạn còn lại của demo:** chỉ có queue bounded toàn server; nếu một client gửi rất nhiều frame, nó có thể chiếm hết slot của pool. Hệ thống thật cần quota per-Channel, per-tenant, timeout và byte budget cho dữ liệu pending. Task đã được nhận nhưng chưa chạy vẫn giữ `owned`, dù client có thể đã đóng; khi cần hủy từ queue, phải có cơ chế cleanup cho task bị hủy.

### 5.2. Thử request theo giao thức length-prefixed

Khi server đang chạy ở cổng 9007, một Java client nhỏ có thể gửi một frame và đọc response. Đây là ví dụ riêng, không cần một Netty client để chứng minh byte format:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class HandoffDemoClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9007);
             DataOutputStream out =
                     new DataOutputStream(socket.getOutputStream());
             DataInputStream in =
                     new DataInputStream(socket.getInputStream())) {
            byte[] payload = "netty".getBytes(StandardCharsets.UTF_8);
            out.writeInt(payload.length);  // 4 byte big-endian length.
            out.write(payload);
            out.flush();

            int length = in.readInt();
            if (length < 0 || length > 16 * 1024) {
                throw new IllegalStateException("Unexpected response length");
            }
            byte[] response = new byte[length];
            in.readFully(response);
            System.out.println(
                    new String(response, StandardCharsets.UTF_8));
            // Dự kiến: OK:NETTY
        }
    }
}
```

Server không giữ `ByteBuf` sau khi worker đã giải phóng. Client không cần biết về reference counting của Netty, vì với `Socket` thông thường nó đọc dữ liệu thành `byte[]`.

### 5.3. Tại sao code dùng worker thread nhưng không gọi Channel từ worker?

Nhiều thao tác `Channel.writeAndFlush` được Netty thiết kế hỗ trợ gọi từ thread khác và sẽ chuyển việc phù hợp về `EventLoop`. Tuy nhiên, **đưa callback về `ctx.executor()` trước khi thay đổi trạng thái của handler hoặc sắp thứ tự response** giúp reasoning dễ hơn và tránh đụng vào state chỉ được bảo vệ bằng thread confinement.

Trong ví dụ, `ctx.executor()` là `EventLoop` của Channel vì handler không được gắn một `EventExecutorGroup` riêng. Ở pipeline khác, `ctx.executor()` có thể là executor của handler; điều đó phải được hiểu đúng trước khi dựa vào nó để điều phối thread.

Nếu yêu cầu response đúng **thứ tự request**, việc chạy nhiều worker có thể khiến kết quả về đảo thứ tự. Dùng request IDs hoặc per-Channel serial processing, không suy từ TCP có thứ tự rằng completion của nhiều business tasks cũng có thứ tự.

## 6. Các đường lỗi, cancellation và trách nhiệm dọn tài nguyên

Nhánh thành công dễ viết; lỗi rò rỉ thường nằm ở đường ít xuất hiện.

### 6.1. Enqueue bị từ chối

Với `ThreadPoolExecutor` có `ArrayBlockingQueue` và `AbortPolicy`, `execute()` có thể ném `RejectedExecutionException` khi queue đầy hoặc pool shutdown. Phần buffer đã retain được tạo ra **trước** khi gọi execute, nên khi bị từ chối phải release ngay.

Không dùng `CallerRunsPolicy` vô thức: nếu `execute()` được gọi từ Netty `EventLoop` khi pool đầy, chính sách đó có thể chạy nghiệp vụ ngay trên `EventLoop` và gây nghẽn tất cả Channel cùng loop.

### 6.2. Worker ném ngoại lệ

`finally` phải release ownership kể cả khi parser hoặc nghiệp vụ ném lỗi. Không đặt `release()` chỉ sau dòng `processFrame()` bởi dòng đó có thể không chạy xong.

```java
ByteBuf owned = inbound.retainedDuplicate();
try {
    pool.execute(() -> {
        try {
            parseAndProcess(owned);
        } finally {
            owned.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    owned.release(); // Không được worker tiếp nhận.
}
```

### 6.3. Channel đóng trong lúc task đang chạy

Việc Channel đóng không đồng nghĩa task trên worker pool đã dừng. Nếu task đang giữ `ByteBuf`, nó phải release khi hoàn tất hoặc khi bị hủy thực sự. Trong demo, worker vẫn tính xong và release, sau đó callback kiểm tra Channel đã đóng thì bỏ response.

Nếu muốn dừng sớm, hãy cung cấp cancellation token và thiết kế điểm kiểm tra hợp lý ở worker. **Không release buffer đang được worker đọc** từ `channelInactive()`: làm vậy tạo race và use-after-release. Việc “dọn ngay” chỉ an toàn nếu đã chứng minh worker không còn sử dụng buffer.

### 6.4. Task bị bỏ khỏi hàng đợi trước khi chạy

Đây là đường dễ bị bỏ sót. Nếu gọi `shutdownNow()` hoặc hủy các task còn trong queue, tác vụ bị lấy ra có thể **không bao giờ chạy `finally`**, dẫn đến rò rỉ retained buffer. Với job có ownership, có thể thiết kế wrapper:

```java
final class OwnedJob implements Runnable {
    private final ByteBuf owned;
    private final AtomicBoolean finished = new AtomicBoolean();

    OwnedJob(ByteBuf owned) {
        this.owned = owned;
    }

    @Override
    public void run() {
        // Với thiết kế job chỉ được một worker run một lần,
        // doWork được phép dùng owned trong try; finally dọn.
        try {
            doWork(owned);
        } finally {
            releaseIfUnclaimed();
        }
    }

    // Chỉ gọi từ cơ chế hủy xác nhận job CHƯA bắt đầu.
    void cancelQueuedJob() {
        releaseIfUnclaimed();
    }

    private void releaseIfUnclaimed() {
        if (finished.compareAndSet(false, true)) {
            owned.release();
        }
    }
}
```

**Đây chỉ là khung minh họa ownership**, chưa phải cơ chế hủy đầy đủ. `AtomicBoolean` ngăn một lần `release()` bị gọi hai lần, nhưng **không đủ** để bảo đảm `cancelQueuedJob()` an toàn nếu worker đã bắt đầu đọc `owned`. Cần trạng thái job như `QUEUED → RUNNING → DONE`, thao tác chuyển trạng thái nguyên tử hoặc cơ chế đồng bộ/cancellation của executor để chỉ hủy được job chưa chạy; còn job đang chạy phải tự dọn sau khi ngừng truy cập buffer.

Một cơ chế shutdown production nên: ngừng nhận request mới, cho queued/running task hoàn tất trong deadline, hủy phần queued còn lại **có giải phóng ownership**, rồi đóng `EventLoopGroup` và tài nguyên liên quan. Nếu dùng pool có `Future.cancel()`, cũng phải xác định chính xác điều gì xảy ra với task chưa bắt đầu và task đã chạy.

### 6.5. Callback không chạy được khi EventLoop shutdown

Đã có trường hợp worker hoàn thành nhưng `ctx.executor().execute(...)` bị từ chối vì EventLoop dừng. Đừng đặt việc giải phóng `owned` trong callback gửi response; callback không chạy thì buffer sẽ leak. Tách như ví dụ: worker release trong `finally`, callback chỉ mang dữ liệu kết quả độc lập và kiểm tra `channel.isActive()`.

### 6.6. Outbound ByteBuf cũng có ownership

Nếu thay `StringEncoder` bằng tự tạo `ByteBuf` response:

```java
ByteBuf outbound = ctx.alloc().buffer();
outbound.writeInt(200);
ctx.writeAndFlush(outbound);
```

Khi gọi `writeAndFlush(outbound)` bình thường và message được pipeline chấp nhận, **ownership outbound đã được chuyển cho Netty**. Không release `outbound` ngay sau lệnh ghi và không release lại trong write-future listener; Netty chịu trách nhiệm xử lý message trong pipeline, kể cả khi ghi thất bại theo hợp đồng tương ứng.

Nếu tự tạo outbound buffer nhưng xảy ra lỗi **trước khi bàn giao**, code của bạn vẫn phải release. Khi viết decoder/encoder custom, đọc contract của từng handler để biết ai đang sở hữu message.

## 7. Tính toán đúng chi phí và backpressure

Handoff sang worker giúp `EventLoop` không bị chặn bởi nghiệp vụ, nhưng một queue dài có thể giữ hàng trăm hoặc hàng nghìn retained `ByteBuf`. Buffer được cấp phát ở direct memory hoặc pooled allocator có thể khiến hệ thống tăng áp lực bộ nhớ dù heap không phản ánh toàn bộ.

**Đặt giới hạn song song ở hai trục:**

- **Số request đang chờ/đang chạy:** bounded queue, giới hạn worker, global/per-Channel inflight quota.
- **Số byte đang giữ:** giới hạn frame size, tổng queued payload bytes, response outbound bytes và timeout cho request chậm.

Ví dụ: 32 task queued, mỗi task giữ 16 KiB frame, đã có thể giữ khoảng 512 KiB nội dung payload, chưa tính allocator overhead, objects, running tasks hoặc response. Nếu frame thực tế lớn hơn nhiều, cùng số lượng queue có thể tốn hàng trăm MB. Giới hạn theo số task **không** đủ nếu payload biến thiên lớn.

Có thể dùng `channel.config().setAutoRead(false)` khi pending đạt ngưỡng cao, rồi resume khi xuống ngưỡng thấp. Tắt autoRead không hủy các frame đã vào pipeline và không giải phóng buffer của task đang queued; vẫn phải có hard admission check. `Channel.isWritable()` phản ánh áp lực outbound write buffer, **không** trực tiếp đo business queue. Khi response chậm vì client không đọc, cần giữ ngân sách inflight cho đến khi request thực sự kết thúc.

Cùng nguyên lý áp dụng khi pipeline có TLS: `SslHandler` giải mã bytes trước khi giao application handler; dữ liệu được bàn giao sang worker là plaintext `ByteBuf` theo frame decoder. Việc TLS có mặt không thay đổi quy tắc `retain/release` ở ranh giới luồng.

## 8. Kiểm thử đúng ownership và tìm leak

### 8.1. Các ca thử tối thiểu

| Ca | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| Xử lý bình thường | Worker được nhận và trả response | Không leak và không double release |
| Queue đầy | Pool từ chối enqueue | Phần `retainedDuplicate()` được release ở nhánh catch |
| Worker ném lỗi | Parser hoặc business lỗi | `finally` release, Channel được đóng/báo lỗi phù hợp |
| Client đóng sớm | Channel inactive trước callback | Không gửi response qua Channel đóng; worker vẫn release |
| EventLoop shutdown | Không thể schedule callback | Ownership được trả dù callback không chạy |
| Task bị hủy trong queue | Worker không bao giờ chạy | Cơ chế cancel riêng phải release đúng một lần |
| Nhiều task cùng Channel | Completion đảo thứ tự | Không đọc/ghi chéo một `ByteBuf`; xử lý correlation/ordering |
| Dữ liệu lớn | Frame gần giới hạn | Queue capacity và byte budget không bị vượt |
| Giữ buffer rồi dùng sau release | Cố tình mô phỏng lỗi trong test | Phát hiện `IllegalReferenceCountException` hoặc vi phạm lifetime |

### 8.2. Dùng `EmbeddedChannel` đúng phạm vi

`EmbeddedChannel` hữu ích để kiểm tra handler nhận inbound và hành vi synchronous trong pipeline, chẳng hạn auto-release khi `SimpleChannelInboundHandler` xử lý xong. Tuy nhiên khi thực hiện worker thật bằng executor, cần điều khiển thời điểm enqueue/execute/release bằng executor có thể kiểm soát hoặc viết integration test; chỉ gọi `writeInbound()` chưa đủ chứng minh mọi task bất đồng bộ đã hoàn tất.

Ví dụ test nhỏ cho semantics auto-release:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;

// Minh họa trong một test method, không phải chương trình server.
ByteBuf input = Unpooled.buffer().writeByte(7);
EmbeddedChannel ch = new EmbeddedChannel(
        new SimpleChannelInboundHandler<ByteBuf>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx, ByteBuf msg) {
                if (msg.readUnsignedByte() != 7) {
                    throw new AssertionError("Unexpected byte");
                }
            }
        });
ch.writeInbound(input);
if (input.refCnt() != 0) {
    throw new AssertionError("Inbound ownership was not released");
}
ch.finishAndReleaseAll();
```

Ví dụ này chỉ kiểm tra *một* trường hợp synchronous. Đối với offload, bổ sung test executor trả lời `RejectedExecutionException`, kiểm tra reference count sau khi worker chạy `finally` và xác minh nhánh cancel queued task dọn ownership. Không chạy các kiểm thử này trong STEP 4; đây là hướng dẫn cho thực hành và QA tiếp theo.

### 8.3. Leak detector và bằng chứng vận hành

Trong môi trường test/staging, có thể đặt mức leak detection của Netty phù hợp qua thuộc tính cấu hình như `io.netty.leakDetection.level=paranoid` để điều tra lỗi khó, đồng thời theo dõi direct memory, pending tasks, queue depth và số lần reject. Chế độ theo dõi sâu có chi phí nên không mặc định bật mọi lúc ở production.

Khi phân tích leak, hãy tìm:

1. Mỗi điểm tạo `retain()`, `retainedDuplicate()` hoặc `retainedSlice()`.
2. Mọi đường kết thúc từ đó: worker success, exception, rejection, cancellation, timeout, Channel inactive, pool shutdown.
3. Đối tượng nào giữ reference qua thời gian dài: lambda trong queue, cache, context, pending `Promise` hoặc callback.
4. Có đoạn nào release hai lần hoặc chuyển ownership xong nhưng vẫn dùng hay không.
5. Dung lượng data giữ: số buffer và số byte, không chỉ `refCnt()` tại một thời điểm.

Đặt tên rõ ràng (ví dụ `ownedByWorker`, `retained`) và viết comment “caller releases on rejection; worker releases in finally” giúp review code nhanh hơn. Không suy rằng GC sẽ tự thu hồi đúng lúc vùng nhớ pooled/direct nếu reference counting bị dùng sai.

## 9. Những lỗi phổ biến khi bàn giao ByteBuf

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `IllegalReferenceCountException: refCnt: 0` | Worker dùng `msg` sau auto-release | Copy dữ liệu hoặc `retainedDuplicate()` trước handoff |
| Leak khi tải cao | Queue giữ retained buffers, không bounded | Bounded queue, giới hạn bytes và release ở reject |
| Leak khi `shutdownNow()` | Queued task bị hủy nên `finally` không chạy | Drain/cancel queued jobs cùng cleanup ownership |
| Data thay đổi khó hiểu | Nhiều threads sửa shared underlying bytes | Copy hoặc đảm bảo read-only/thread confinement |
| Reader index thay đổi ngoài ý muốn | Dùng cùng object `ByteBuf` giữa các threads | Tách view/index hoặc chuyển ownership rõ |
| Release hai lần | Handler và worker cùng trả một phần ownership | Viết ownership ledger, mỗi retain được release một lần |
| Không thấy leak nhưng request sai | Data race hoặc response completion sai thứ tự | Kiểm tra thread confinement và correlation IDs |
| EventLoop bị đứng | `CallerRunsPolicy` khi pool đầy hoặc worker code blocking trong handler | Abort/reject có kiểm soát, offload đúng chỗ |
| `ByteBuf` bị giữ sau `writeAndFlush` | Caller vẫn thao tác với outbound message đã chuyển Netty | Không dùng/release outbound sau handoff |
| Không có response sau đóng socket | Callback chạy muộn trên Channel inactive | Kiểm tra active, không gửi, giữ cleanup ở worker |

## 10. Bài tập thực hành

### Bài 1 — Phân tích sổ cái ownership

Với `SimpleChannelInboundHandler<ByteBuf>`, một handler gọi `msg.retainedDuplicate()` rồi `executor.execute(task)`. Hãy vẽ bảng ai sở hữu phần tham chiếu sau mỗi bước trong ba tình huống: enqueue thành công, enqueue bị từ chối và worker ném exception. Chỉ ra vị trí bắt buộc `release()`.

### Bài 2 — Lựa chọn copy hay retain

Một server nhận frame 256 byte hoặc 2 MiB, worker chỉ đọc và gọi thư viện yêu cầu `byte[]`. So sánh copy trực tiếp vào `byte[]` với giữ `ByteBuf` qua queue rồi copy ở worker, xét memory footprint, lifetime, queue size, timeout và leak risk. Đề xuất thiết kế phù hợp hai nhóm payload.

### Bài 3 — Hủy task an toàn

Thiết kế `OwnedJob` có state `QUEUED`, `RUNNING`, `DONE` và `CANCELLED` để chỉ release từ controller khi task còn queued. Nếu job đã chạy, worker phải là bên trả ownership. Chỉ rõ thao tác chuyển trạng thái nguyên tử và test race giữa cancel và run.

### Bài 4 — Chuyển ownership trong pipeline

Với `ChannelInboundHandlerAdapter`, sửa mã vừa gọi `ctx.fireChannelRead(msg)` vừa `msg.release()`, sao cho downstream nhận được reference còn sống. Sau đó cho handler giữ một bản độc lập để log metadata ngoài callback và giải thích vì sao cần release tương ứng.

### Bài 5 — Kiểm thử tải và leak

Tạo 100 client gửi frame cùng lúc vào server demo, giảm queue capacity xuống 2 để kích hoạt reject; đo queue depth, direct memory và số response `BUSY`. Xác minh mỗi retained buffer được giải phóng trên đường success/reject và server phục hồi sau burst.

**Điểm cần nhớ:** Bàn giao một `ByteBuf` qua ranh giới luồng là **bàn giao trách nhiệm về lifetime và quyền truy cập dữ liệu**. Dùng copy nếu cần dữ liệu độc lập; dùng `retainedDuplicate()` hoặc cơ chế ownership tương đương khi muốn giữ bytes qua callback; luôn release ở đúng chủ sở hữu, xử lý cả rejection, cancellation và shutdown. Trong Netty, làm rõ điều đó giúp offload nghiệp vụ mà vẫn tránh use-after-release, data race và direct-memory leak.

