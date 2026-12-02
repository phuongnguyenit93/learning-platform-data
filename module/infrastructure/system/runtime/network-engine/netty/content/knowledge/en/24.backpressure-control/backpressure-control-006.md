# Dừng và tiếp tục đọc bằng autoRead hoặc read theo yêu cầu

Một Netty server có thể đọc dữ liệu từ TCP nhanh hơn tốc độ nghiệp vụ xử lý. Ví dụ client gửi 20.000 request/giây nhưng worker chỉ ghi được 8.000 request/giây vào database. Nếu handler cứ nhận, copy và enqueue mọi request, hàng đợi sẽ tăng cho tới khi hết heap/direct memory, GC chậm hoặc server bị OOM. Netty cung cấp hai cơ chế quan trọng để điều tiết **việc phát sinh các lượt đọc mới từ Channel**: bật/tắt `ChannelConfig.isAutoRead()` và chủ động yêu cầu đọc bằng `Channel.read()` hoặc `ChannelHandlerContext.read()`.

Hai cơ chế đều liên quan tới **inbound read demand**, nhưng cách điều phối khác nhau. `autoRead=true` cho Netty tự tiếp tục các lượt đọc. `autoRead=false` cho phép ứng dụng kiểm soát thời điểm gọi `read()`. Chúng là những công cụ để tạo **backpressure**, không phải cơ chế xóa packet đang có trong kernel, không thay quota toàn hệ thống và cũng không thay flow control của TCP/HTTP/2.

Bài thuộc chương **Kiểm soát tải** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module hướng tới xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; rèn kỹ năng với ByteBuf, reference counting, backpressure, TLS, `EmbeddedChannel` và tránh chặn EventLoop. Chủ đề trực tiếp ở đây là **dừng và tiếp tục đọc bằng autoRead hoặc read theo yêu cầu**, kèm mô hình tài nguyên, ví dụ Java/Netty 4.x, test và lưu ý khi áp dụng cho TCP, TLS, HTTP/2, WebSocket và UDP.

## 1. Vì sao phải điều tiết inbound reads?

Một TCP connection có hai dòng dữ liệu độc lập về hướng:

~~~text
               Inbound direction
Peer TCP  ---------------------------->  Netty Channel
                                          |
                                          v
                                     Frame decoder
                                          |
                                          v
                                     Business handler
                                          |
                                          v
                                   Bounded work queue
                                          |
                                          v
                                      Backend

               Outbound direction
Peer TCP  <----------------------------  Netty Channel
~~~

Nếu producer phía peer gửi nhanh hơn khả năng backend:

~~~text
Ingress rate = 12,000 messages/s
Service rate =  5,000 messages/s

Queue growth ≈ 7,000 messages/s

Một phút:
  ~420,000 messages tồn đọng

Nếu mỗi message giữ 2 KiB:
  ~820 MiB payload đang chờ
  (chưa tính object, queue, TLS, allocator và bản sao)
~~~

**Ví dụ chỉ để hiểu nguyên lý:** kích thước message thực tế, concurrency, server workload và độ trễ khác nhau. Không có đủ bộ nhớ nào cứu được một hàng đợi **tăng vô hạn** nếu tốc độ đầu vào liên tục cao hơn năng lực xử lý.

Một quy trình backpressure thực tế phải làm được ba việc:

1. **Admission:** chỉ nhận thêm việc khi đủ ngân sách.
2. **Pause:** ngừng chủ động nhận thêm từ Channel khi tiến gần ngưỡng nguy hiểm.
3. **Resume:** sau khi việc tồn đọng giảm, kích hoạt lại đọc mà không quên tín hiệu hoặc làm Channel treo vĩnh viễn.

Chỉ gọi `setAutoRead(false)` mà không có điều kiện resume sẽ biến backpressure thành **deadlock vận hành**. Chỉ bật lại ngay khi giảm một byte có thể tạo **flapping**, tức lặp bật/tắt quá thường xuyên.

## 2. Ba tầng cần phân biệt: mạng, Netty và ứng dụng

~~~text
Remote sender
     |
     | TCP congestion/flow control
     v
NIC / kernel receive buffer
     |
     | OS notifies socket readable
     v
Netty EventLoop + Channel.read demand
     |
     | fireChannelRead(msg), channelReadComplete()
     v
Pipeline decoders, handler
     |
     | application admission
     v
Worker queue / business storage
~~~

Khi `autoRead=false`:

- Netty có thể **ngừng tự yêu cầu những lượt đọc tiếp theo** từ Channel.
- Bytes đang nằm trong kernel socket receive buffer **không tự biến mất**.
- Dữ liệu đã được đọc vào `ByteBuf`, nằm trong decoder cumulation hoặc đang trong pipeline **vẫn tồn tại**.
- Một read loop đang diễn ra có thể tiếp tục phát một số messages trước khi pause có hiệu lực.
- Với TCP, nếu ứng dụng không tiêu thụ nữa, receive buffers và TCP receive-window/transport behavior có thể làm peer chậm lại theo thời gian.
- Với UDP, peer **không** có TCP-style end-to-end flow control; kernel có thể drop datagram.
- Một downstream executor queue do ứng dụng tạo **không tự dừng** chỉ vì Netty chưa đọc thêm socket.

**Dừng đọc khác với hủy request.** Nếu request đã được accept và có task xử lý, app vẫn cần hoàn thành, timeout hoặc cancel task đó; inbound read pause chỉ giới hạn việc mới được lấy từ socket.

## 3. autoRead là gì trong Netty?

`ChannelConfig` expose hai API thường dùng:

~~~java
boolean enabled = channel.config().isAutoRead();

channel.config().setAutoRead(false); // Ngừng automatic reads mới.
channel.config().setAutoRead(true);  // Khôi phục automatic reads.
~~~

Đối với nhiều transport Netty 4.x, `AUTO_READ` mặc định là **true**. Khi bật, Netty chủ động duy trì việc đọc inbound theo readiness và quy tắc của transport. Khi tắt, ứng dụng có thể phát demand thủ công bằng `Channel.read()`/`ctx.read()`.

Bật lại `autoRead=true` thường kích hoạt/đăng ký lại hoạt động đọc tự động theo implementation của Channel; **không bắt buộc gọi một read thủ công nữa** như một phần của mô hình auto-read. Một số behavior chi tiết phụ thuộc transport và phiên bản Netty, nên kiểm thử ở đúng runtime.

### Cấu hình ngay từ Bootstrap

Với server TCP, cấu hình cho **accepted child Channels**:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
        .group(bossGroup, workerGroup)
        .channel(NioServerSocketChannel.class)
        .childOption(ChannelOption.AUTO_READ, false);
~~~

`childOption(...)` áp dụng cho child `SocketChannel`. `option(ChannelOption.AUTO_READ, ...)` đặt trên parent listening Channel và **không thay thế** childOption. Nếu tắt đọc ở listening Channel một cách không chủ đích, bạn có thể ảnh hưởng việc accept connections chứ không phải chỉ pause request bytes.

Với TCP client:

~~~java
Bootstrap clientBootstrap = new Bootstrap()
        .group(group)
        .channel(NioSocketChannel.class)
        .option(ChannelOption.AUTO_READ, false);
~~~

Cần nhớ `AUTO_READ=false` ngay từ bootstrap có nghĩa **handler phải chủ động gọi read** sau khi Channel active. Không có demand ban đầu, Channel có thể kết nối thành công nhưng không nhận dữ liệu ứng dụng nào.

### Tắt autoRead tại runtime

~~~java
if (tooMuchOutstandingWork) {
    ctx.channel().config().setAutoRead(false);
}

if (workloadIsHealthy) {
    ctx.channel().config().setAutoRead(true);
}
~~~

Đây là ý tưởng chứ chưa phải admission controller đầy đủ: cần high/low thresholds, một owner quyết định pause/resume, tài nguyên in-flight được đếm chính xác và dọn trạng thái khi Channel đóng.

## 4. read theo yêu cầu: channel.read() và ctx.read()

Khi tự điều phối inbound, ta dùng:

~~~java
channel.read(); // Bắt đầu outbound read event từ ChannelPipeline tail.

ctx.read();     // Bắt đầu outbound read event từ vị trí ctx,
                // đi về phía outbound handlers trước ctx.
~~~

Dù tên `read()` nghe giống phương thức đọc bytes kiểu blocking, trong Netty nó là **một yêu cầu bất đồng bộ** thúc đẩy Channel thực hiện hoạt động đọc khi thích hợp. Nó **không** trả về `ByteBuf` trực tiếp và không đồng nghĩa gọi `InputStream.read()`.

Các bytes/messages đến pipeline qua callback `channelRead(...)`, tiếp theo có thể có `channelReadComplete()` ở cuối read cycle.

~~~text
Application requests read()
       |
       v
Outbound read event through pipeline
       |
       v
Transport schedules/executes read
       |
       v
channelRead(msg #1)
channelRead(msg #2)
...
channelReadComplete()
       |
       v
Handler decides whether to request another read()
~~~

### Một read() không đồng nghĩa một message

Đây là hiểu lầm phổ biến nhất.

- Một lần socket read có thể nhận **nhiều TCP bytes**.
- Một batch đọc có thể kích hoạt nhiều `channelRead(...)` callbacks.
- Một `ByteToMessageDecoder` có thể xuất nhiều frame từ cùng dữ liệu cumulation.
- Một application frame có thể cần nhiều socket reads mới được decode hoàn chỉnh.
- Tùy `RecvByteBufAllocator`/read loop, số callback có thể thay đổi.
- `read()` có thể chờ readiness; không bảo đảm callback tới ngay lập tức.

Vì thế code “mỗi `read()` chỉ cho phép một request” **không phải sự bảo đảm của Netty**. Nếu business chỉ cho phép một request in-flight, phải có admission/queue guard độc lập; không được xây security policy dựa trên một-read-một-message.

### Khác nhau giữa Channel.read và ctx.read

Netty `read` là **outbound operation**. Nó đi **ngược** pipeline (từ tail về head) để gặp các `ChannelOutboundHandler` có thể intercept `read(ctx)`.

~~~text
Pipeline:
head -> SSL -> outboundReadObserver -> business -> tail

channel.read()
  tail -> business -> outboundReadObserver -> SSL -> head

businessCtx.read()
  business ctx -> outboundReadObserver -> SSL -> head
~~~

Nếu ứng dụng có các outbound handlers nằm **sau** context hiện tại mà cần nhìn thấy read event, `ctx.read()` có thể **bỏ qua** chúng. `channel.read()` khởi phát từ tail. Cả hai cuối cùng yêu cầu Channel đọc nếu read event được propagate đúng.

Dùng `ctx.read()` trong handler khi đó là design contract của pipeline. Dùng `channel.read()` để yêu cầu đọc từ bên ngoài handler hoặc khi muốn đi toàn bộ outbound chain; vẫn phải xác định owner của read demand để không gọi trùng.

### ChannelOutboundHandler cũng có thể intercept read

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;

final class ReadDemandObserver extends ChannelOutboundHandlerAdapter {
    private long readRequests;

    @Override
    public void read(ChannelHandlerContext ctx) throws Exception {
        readRequests++;
        ctx.read(); // Forward, không nuốt read event.
    }

    long readRequests() {
        return readRequests;
    }
}
~~~

Đây là hook quan sát **read requests**, không phải số bytes nhận được. Đừng dùng số lượng `read` calls làm proxy chính xác cho throughput hoặc message count.

## 5. channelReadComplete có vai trò gì?

`channelReadComplete()` được phát khi một đợt đọc kết thúc trong Netty. Với manual-read, đây thường là điểm thuận tiện để quyết định yêu cầu lượt tiếp theo:

~~~java
@Override
public void channelReadComplete(
        ChannelHandlerContext ctx) throws Exception {

    ctx.fireChannelReadComplete();

    if (readyForMoreInput()) {
        ctx.read();
    }
}
~~~

**Không blindly gọi `ctx.read()` trong mọi handler**. Với `AUTO_READ=true`, việc đọc tự động đã được transport điều phối; việc chèn read thủ công có thể tạo những read requests không mong muốn hoặc che mất owner backpressure. Với `AUTO_READ=false`, gọi read trong `channelReadComplete` chỉ khi ngân sách còn và Channel thực sự muốn nhận tiếp.

### Cần xử lý một read còn chờ dữ liệu

Một lời gọi `ctx.read()` có thể đặt read demand trong lúc socket chưa có bytes. Tạo một cờ `readPending`/`readRequested` trong state machine tránh gửi nhiều demand trùng khi nhiều worker callback hoàn tất. Cờ này là **state của ứng dụng**, không được nhầm với các flag bên trong Netty Channel implementation.

### channelActive là lúc cấp initial demand

Manual-read handler thường khởi động bằng:

~~~java
@Override
public void channelActive(
        ChannelHandlerContext ctx) throws Exception {

    ctx.fireChannelActive();

    if (!ctx.channel().config().isAutoRead()) {
        ctx.read();
    }
}
~~~

Nếu `channelActive` được phát trước khi client gửi data, read có thể chờ đến khi socket ready; đó là hoạt động bình thường. Với TLS, phải thiết kế read gating không ngăn các handshake records cần thiết — xem mục TLS phía dưới.

## 6. Hai chiến lược: autoRead có ngưỡng và manual demand

| Tiêu chí | AUTO_READ bật/tắt thích ứng | Manual read theo nhu cầu |
|---|---|---|
| Trạng thái ban đầu | Thường `autoRead=true` | `autoRead=false` |
| Khi bình thường | Netty tự đọc tiếp | Handler gọi `read()` tại các điểm kiểm soát |
| Khi quá tải | `setAutoRead(false)` | Không phát read demand mới |
| Khi giảm tải | `setAutoRead(true)` | Phát một `read()` mới nếu cần |
| Thường dùng | Ingress/backpressure theo pending bytes | Pull-based processing hoặc pipeline cần kiểm soát chủ động |
| Rủi ro | Quên resume, flapping, nhiều owner ghi config | Quên initial read, mất wakeup, hiểu sai một-read-một-message |
| Kiểm thử | AutoRead state và thresholds | Số demand, chu kỳ readComplete, wakeup từ worker |
| Giới hạn chung | Cả hai đều không “đóng băng ngay” bytes đã ở decoder/transport |

Không trộn hai chiến lược vô tình. Một handler gọi `ctx.read()` liên tục trong khi handler khác đang cố pause bằng `autoRead=false` có thể khiến ứng dụng vẫn phát demand và “backpressure không có tác dụng”. Phải có một admission owner/coordination policy thống nhất.

## 7. Hysteresis: high watermark để pause, low watermark để resume

Ngưỡng bật/tắt nên **khác nhau**:

~~~text
Pending work bytes:

  0        LOW=32 KiB       HIGH=96 KiB       CAP=128 KiB
  |-------------|------------------|------------------|
         RUN              PAUSE               REJECT
             <----- RESUME khi <= LOW

autoRead=true:
   pending tăng đến HIGH -> setAutoRead(false)

autoRead=false:
   pending giảm đến LOW -> setAutoRead(true)

Nếu incoming vẫn vượt CAP dù autoRead đã tắt:
   reject/close theo chính sách, không enqueue vô hạn.
~~~

Dùng cùng một threshold để pause và resume dễ sinh flapping:

~~~text
pending=100 -> pause
pending=99  -> resume
pending=100 -> pause
...
~~~

Hysteresis tạo khoảng đệm cho phần việc đang chạy; hành vi ổn định hơn. Chọn thresholds dựa trên **số bytes và số tasks**, không chỉ số objects. Mười request 10 MiB tốn nhiều hơn 10 request 1 KiB.

### Hai nhóm watermark khác nhau

- **Inbound business watermark:** ngân sách công việc **ứng dụng đã chấp nhận nhưng chưa hoàn tất**, do application quản lý.
- **Outbound WriteBufferWaterMark:** Netty `Channel.isWritable()` phản ánh pending outbound bytes ở Channel theo cơ chế watermarks.

Chúng **không cùng một bộ đếm**. Để giải quyết inbound overload, phải đo inbound pending work. Dùng riêng outbound watermark để dừng inbound chỉ hợp lý nếu workload có quan hệ request→response hoặc relay và chính sách kết nối thật sự cần như vậy.

### Cap cứng bảo vệ tail của read loop

Ngay cả khi application gọi `setAutoRead(false)` tại HIGH, một read cycle hiện tại có thể tiếp tục đưa thêm frame/messages đã decode. Vì thế phải có **hard cap** hoặc chiến lược overload:

- Kiểm tra trước khi copy/retain message.
- Khi vượt cap, trả lỗi theo protocol nếu còn an toàn và hợp lệ.
- Hoặc đóng Channel/stream và release buffers.
- Không sử dụng unbounded executor queue.
- Không tạo task mới rồi hy vọng pause sẽ “thu hồi” tasks cũ.

High watermark là tín hiệu sớm, **hard cap là invariant** mà code phải giữ.

## 8. Ví dụ thực tế: AdaptiveAutoReadHandler

Ta tạo một handler Java 17/Netty 4.x nhận các frame đã qua `LengthFieldBasedFrameDecoder`. Handler:

- Bắt đầu với `autoRead=true`.
- Copy tối đa một frame vào `byte[]` rồi giao cho executor dùng chung.
- Đếm bytes và số tasks đang chờ.
- Pause automatic reads khi pending >= HIGH hoặc tasks >= max.
- Resume khi pending <= LOW và tasks giảm đủ.
- Nếu vượt CAP hoặc executor từ chối, không enqueue tiếp và đóng connection theo policy demo.
- Mọi thay đổi Channel state/budget xảy ra trên **Channel EventLoop**.
- `SimpleChannelInboundHandler<ByteBuf>` auto-release inbound frame sau callback.

### 8.1. Handler Java

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class AdaptiveAutoReadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor businessExecutor;
    private final long lowWaterBytes;
    private final long highWaterBytes;
    private final long hardCapBytes;
    private final int maxInFlight;

    // Handler riêng per Channel, không @Sharable.
    // Chỉ thay đổi các field này trên Channel EventLoop.
    private long pendingBytes;
    private int inFlight;
    private boolean pausedByThisHandler;

    public AdaptiveAutoReadHandler(
            Executor businessExecutor,
            long lowWaterBytes,
            long highWaterBytes,
            long hardCapBytes,
            int maxInFlight) {

        if (businessExecutor == null
                || lowWaterBytes < 0
                || highWaterBytes <= lowWaterBytes
                || hardCapBytes < highWaterBytes
                || maxInFlight <= 0) {
            throw new IllegalArgumentException("invalid limits");
        }

        this.businessExecutor = businessExecutor;
        this.lowWaterBytes = lowWaterBytes;
        this.highWaterBytes = highWaterBytes;
        this.hardCapBytes = hardCapBytes;
        this.maxInFlight = maxInFlight;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {

        int size = frame.readableBytes();

        if (size > hardCapBytes - pendingBytes
                || inFlight >= maxInFlight) {
            // Read loop có thể đã phát thêm frame sau pause.
            // Không copy/retain dữ liệu vượt hard cap.
            ctx.close();
            return;
        }

        // Copy dữ liệu trong callback, vì inbound sẽ auto-release.
        byte[] data = new byte[size];
        frame.getBytes(frame.readerIndex(), data);

        pendingBytes += size;
        inFlight++;

        if (!pausedByThisHandler &&
                (pendingBytes >= highWaterBytes
                        || inFlight >= maxInFlight)) {
            pausedByThisHandler = true;
            ctx.channel().config().setAutoRead(false);
        }

        try {
            businessExecutor.execute(() -> {
                try {
                    process(data); // Bounded/non-EventLoop work.
                } finally {
                    // Không mutate fields/channel state ở worker thread.
                    ctx.executor().execute(() ->
                            onTaskFinished(ctx, size));
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Worker không nhận task; rollback admission.
            pendingBytes -= size;
            inFlight--;
            // Demo fail closed: không cố recover ở cùng Channel.
            ctx.close();
        }
    }

    private void onTaskFinished(
            ChannelHandlerContext ctx, int size) {

        pendingBytes -= size;
        inFlight--;

        if (pausedByThisHandler
                && ctx.channel().isActive()
                && pendingBytes <= lowWaterBytes
                && inFlight < maxInFlight) {

            pausedByThisHandler = false;
            ctx.channel().config().setAutoRead(true);
        }
    }

    private static void process(byte[] payload) {
        // Thực thi business logic ở worker.
        // Production: bounded DB/file/CPU, timeout/cancel policy.
        // Không gọi ctx.write(...) từ thread này nếu chưa
        // xác định đúng ordering và ownership.
        int observed = payload.length;
        if (observed < 0) {
            throw new AssertionError("unreachable");
        }
    }

    long pendingBytesForTest() { return pendingBytes; }
    int inFlightForTest() { return inFlight; }
}
~~~

### Phân tích invariants

1. **Ngưỡng hard cap kiểm tra trước cấp phát** `byte[]`, tránh tạo thêm payload khi vượt quota.
2. `frame.getBytes(frame.readerIndex(), data)` copy đúng số byte đọc được, không giả định `readerIndex=0`.
3. Không giữ `ByteBuf` sau callback; `SimpleChannelInboundHandler` tự release.
4. Pause xảy ra **sau khi đã nhận** frame khiến pending đạt HIGH; frame đó vẫn phải xử lý và tính vào ngân sách.
5. Worker dùng một bản `byte[]` riêng, không truy cập Channel state.
6. Completion được chuyển về `ctx.executor()` để thay đổi counters và `autoRead` trên EventLoop.
7. Resume khi pending <= LOW và số tasks còn dưới max, tạo hysteresis.
8. Queue của executor **phải bounded** ở bootstrap. Handler không thể tự bảo đảm tổng workload của tất cả Channels nếu executor không có giới hạn.
9. Trong ví dụ, khi hard cap/executor reject thì đóng Channel để fail closed. Production có thể gửi protocol error/429/503 phù hợp, nhưng phải giải quyết framing và pending request lifecycle.
10. `pausedByThisHandler` bảo đảm chính handler nhận diện thao tác pause của mình. Nếu một handler khác cũng điều khiển `AUTO_READ`, cần coordinator chung; xem phần nhiều nguyên nhân pause.
11. Callback `onTaskFinished` có thể chạy sau khi Channel đã inactive; vẫn cập nhật counters nhưng không re-enable trên Channel đã đóng.
12. Trong quá trình EventLoop shutdown, schedule callback có thể bị từ chối; application cần policy dọn task, connection lease và metrics riêng. Do demo copy payload sang `byte[]`, worker không giữ reference-counted ByteBuf nào cần release trong nhánh đó.

**Lưu ý về exception:** `process(...)` trong bản demo không ném exception. Nếu nghiệp vụ ném lỗi, `finally` vẫn gửi completion, nhưng worker executor có thể log lỗi. Production cần bắt lỗi, quyết định response/close, tránh exception không được quan sát và tránh leak task lease.

### Tại sao không dùng synchronized cho pendingBytes?

Các field được đọc/cập nhật **chỉ ở EventLoop**: `channelRead0` và `onTaskFinished` sau khi được dispatch về `ctx.executor()`. Không đọc trực tiếp field đó từ thread quản trị hoặc worker. Nếu muốn metrics ngoài EventLoop, publish snapshot bằng atomic/metrics aggregator; không tùy tiện thêm một lock ở đường hot path rồi chặn EventLoop.

### Tại sao không gọi setAutoRead(true) từ worker?

Một worker hoàn tất ở thread khác có thể làm nhiều Channel được cấu hình đọc cùng lúc và tạo race với handler state. Scheduling về EventLoop là cách đồng nhất state; các callbacks vẫn nên chạy nhanh, không block. Không gọi `ctx.read()` cùng lúc trong handler này vì strategy đang là **adaptive autoRead**.

## 9. Bootstrap dùng AutoRead có hysteresis

Đoạn server sau dùng TCP với **4-byte length prefix**. `LengthFieldBasedFrameDecoder` giải mã frame trước khi đưa payload vào `AdaptiveAutoReadHandler`, nên không có giả định rằng mỗi lần TCP read là một request.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class AdaptiveAutoReadServer {

    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor business = new ThreadPoolExecutor(
                4, 4,
                0, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(128),
                new ThreadPoolExecutor.AbortPolicy());

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel listener = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.AUTO_READ, true)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline().addLast(
                                    "frameDecoder",
                                    new LengthFieldBasedFrameDecoder(
                                            4096, 0, 4, 0, 4));

                            ch.pipeline().addLast(
                                    "adaptiveRead",
                                    new AdaptiveAutoReadHandler(
                                            business,
                                            32 * 1024,  // low bytes
                                            96 * 1024,  // high bytes
                                            128 * 1024, // hard cap bytes
                                            16));       // max in-flight
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Chỉ chờ ở main thread.
                    .channel();

            System.out.println("TCP demo on 127.0.0.1:9000");
            listener.closeFuture().sync();
        } finally {
            // Production: dừng accept, drain tasks và đóng
            // child channels có deadline trước khi giải phóng.
            business.shutdown();
            business.awaitTermination(30, TimeUnit.SECONDS);
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Không dùng `CallerRunsPolicy`** cho worker thực hiện I/O blocking: khi hàng đợi đầy, tác vụ có thể chạy ngay trong `channelRead0` trên EventLoop. `AbortPolicy` từ chối nhanh để handler có cơ hội đóng kết nối hoặc trả lỗi thích hợp.

`LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4)` yêu cầu client gửi chiều dài message bằng 4 byte theo format mong đợi, rồi trả payload bỏ phần length prefix. Giới hạn 4096 áp dụng cho frame theo decoder contract, không phải tổng in-flight bytes.

### Hai lớp ngân sách

~~~text
                    Shared bounded executor
                     4 running + 128 queued
                              |
           +------------------+--------------------+
           |                  |                    |
        Channel A          Channel B            Channel C
        max 16 tasks        max 16 tasks        max 16 tasks
        hard cap 128 KiB    hard cap 128 KiB    hard cap 128 KiB
~~~

Per-Channel cap bảo vệ một connection; global bounded queue bảo vệ tổng workloads. Nếu server cho hàng triệu Channel cùng pause với state và buffer riêng, bộ nhớ vẫn có thể hết. Cần global connection admission, frame-size limit, total in-flight budget, timeout và load shedding.

### Decoder cumulation vẫn dùng bộ nhớ khi pause

`ByteToMessageDecoder` có thể đã giữ một phần message trong cumulation. Dữ liệu bị giữ đó **không thuộc pendingBytes** của ví dụ, vì handler chỉ đếm những frame đã hoàn chỉnh và được chấp nhận. Trong production có thể cần hạn mức cho raw TCP/TLS buffers, decoded frame maximum, thời gian upload dở dang và số Channel đang có partial frames.

Khi đóng Channel, worker tasks đã được nhận có thể vẫn chạy. Những tasks này không được bật AutoRead lại trên Channel inactive; ứng dụng phải có chính sách cancel/drain, trả resource leases và ngắt subscriptions.

## 10. Manual mode: AUTO_READ=false và đọc theo yêu cầu

Có hệ thống muốn chủ động chỉ đọc sau khi worker đã có đủ năng lực nhận việc. Khi đó:

~~~java
.childOption(ChannelOption.AUTO_READ, false)
~~~

và handler gọi `ctx.read()` khi Channel active, khi `channelReadComplete()` kết thúc và khi worker trả ngân sách.

**Không gọi `setAutoRead(true)` trong mô hình này.** Việc bật AutoRead sẽ chuyển sang chế độ tự động và không còn demand control như mong muốn.

### 10.1. Java ManualDemandHandler

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class ManualDemandHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor businessExecutor;
    private final int maxInFlight;
    private final long maxPendingBytes;

    // State per Channel. Chỉ mutate trên EventLoop.
    private int inFlight;
    private long pendingBytes;
    private boolean readRequested;

    public ManualDemandHandler(
            Executor businessExecutor,
            int maxInFlight,
            long maxPendingBytes) {

        if (businessExecutor == null || maxInFlight <= 0
                || maxPendingBytes <= 0) {
            throw new IllegalArgumentException("invalid limits");
        }

        this.businessExecutor = businessExecutor;
        this.maxInFlight = maxInFlight;
        this.maxPendingBytes = maxPendingBytes;
    }

    @Override
    public void channelActive(
            ChannelHandlerContext ctx) throws Exception {

        ctx.fireChannelActive();
        maybeRequestRead(ctx); // Initial read demand.
    }

    private void maybeRequestRead(ChannelHandlerContext ctx) {
        if (!ctx.channel().isActive()
                || ctx.channel().config().isAutoRead()
                || readRequested
                || inFlight >= maxInFlight
                || pendingBytes >= maxPendingBytes) {
            return;
        }

        readRequested = true;
        ctx.read();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {

        int size = frame.readableBytes();

        if (inFlight >= maxInFlight
                || size > maxPendingBytes - pendingBytes) {
            // Một read cycle có thể phát nhiều frame.
            // Không chấp nhận thêm vượt hard cap.
            ctx.close();
            return;
        }

        byte[] bytes = new byte[size];
        frame.getBytes(frame.readerIndex(), bytes);

        inFlight++;
        pendingBytes += size;

        try {
            businessExecutor.execute(() -> {
                try {
                    performWork(bytes);
                } finally {
                    ctx.executor().execute(
                            () -> onWorkFinished(ctx, size));
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight--;
            pendingBytes -= size;
            ctx.close();
        }
    }

    private void onWorkFinished(
            ChannelHandlerContext ctx, int size) {

        inFlight--;
        pendingBytes -= size;

        // Nếu không có pending read và có budget,
        // worker completion sẽ đánh thức Channel.
        maybeRequestRead(ctx);
    }

    @Override
    public void channelReadComplete(
            ChannelHandlerContext ctx) throws Exception {

        readRequested = false;
        ctx.fireChannelReadComplete();

        // Đã kết thúc một đợt đọc; có thể chủ động đọc tiếp.
        maybeRequestRead(ctx);
    }

    @Override
    public void channelInactive(
            ChannelHandlerContext ctx) throws Exception {

        readRequested = false;
        ctx.fireChannelInactive();
    }

    private static void performWork(byte[] data) {
        // Business execution ở bounded worker executor.
        // Thực tế cần timeout/cancel và error reporting.
        int observed = data.length;
        if (observed < 0) {
            throw new AssertionError("unreachable");
        }
    }

    int inFlightForTest() { return inFlight; }
    boolean readRequestedForTest() { return readRequested; }
}
~~~

### 10.2. State machine và điều kiện đánh thức

~~~text
Channel active, AUTO_READ=false
      |
      v
maybeRequestRead()
      |
      +-- no capacity / already requested -> do nothing
      |
      v
readRequested = true
ctx.read()
      |
      v
channelRead(frame #1, frame #2, ...)
      |
      v
channelReadComplete()
readRequested = false
      |
      +-- enough capacity -> ctx.read()
      |
      +-- no capacity -> wait for worker
                               |
                               v
                         onWorkFinished()
                               |
                               v
                         maybeRequestRead()
~~~

Một **read request có thể nhận 0, 1 hoặc nhiều decoded frames** tùy lúc socket readable, lượng dữ liệu đang có và decoder. Không thiết kế business quota với giả định số callback bằng số lời gọi `read()`.

### 10.3. Tránh lost wakeup

Nếu chỉ gọi read tiếp trong `channelReadComplete`, có trường hợp lúc callback đó chạy queue đang đầy nên không đọc nữa; sau này worker xử lý xong mà không gọi read, Channel **đứng vĩnh viễn**.

Ngược lại, nếu worker hoàn tất trước `channelReadComplete`, state `readRequested=true` ngăn gửi demand mới trùng. Khi readComplete chạy, cờ được xóa và kiểm tra capacity một lần nữa.

Cần cả hai đường:

- `channelReadComplete()` sau một read cycle.
- `onWorkFinished()` sau khi business capacity trở lại.

Và cờ `readRequested` bảo đảm không phát nhiều manual read events cùng lúc theo state của handler. Cờ này không phải internal readPending flag của Netty transport.

### 10.4. Cấu hình ServerBootstrap

~~~java
new ServerBootstrap()
        .group(bossGroup, workerGroup)
        .channel(NioServerSocketChannel.class)
        .childOption(ChannelOption.AUTO_READ, false)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast(
                        new LengthFieldBasedFrameDecoder(
                                4096, 0, 4, 0, 4));
                ch.pipeline().addLast(
                        new ManualDemandHandler(
                                sharedBoundedExecutor, 2, 64 * 1024));
            }
        });
~~~

Các biến `bossGroup`, `workerGroup` và `sharedBoundedExecutor` cần được khởi tạo và shutdown theo lifecycle; đây là trích đoạn wiring sử dụng các class đã trình bày, không phải một main class độc lập.

### 10.5. Không nhầm pending worker và pending read

`readRequested` đang chờ một read cycle; `inFlight` đếm business tasks đã nhận. Chúng có thể đồng thời dương. Nếu Channel có đủ budget nhưng chưa đọc được bytes, không nhất thiết phải gọi `read()` lặp liên tục vì một read đã pending. Nếu worker xử lý xong và chưa có demand pending, cần phát một read mới.

Với high PPS production, việc theo dõi pending frames và latency của workers sẽ giúp điều chỉnh maxInFlight; manual read không phải phương pháp để xử lý hàng triệu frames mà không cần thêm queue quota.

## 11. Nhiều lý do pause: cần một owner điều phối

Một Channel có thể bị yêu cầu pause vì nhiều lý do cùng lúc:

- Business executor đã đầy.
- Outbound backpressure từ peer hoặc server relay.
- Tenant/application quota đang cạn.
- Hệ thống đang draining/shutdown.
- Application authentication chưa được xác minh.

Nếu mỗi handler độc lập viết `setAutoRead(false/true)`, việc một handler resume có thể **gỡ pause của handler khác**.

~~~text
T0: business overloaded -> AUTO_READ=false
T1: outbound congested  -> AUTO_READ=false
T2: business recovered  -> AUTO_READ=true   (SAI)
T3: outbound vẫn congested, dữ liệu tiếp tục đổ vào
~~~

Dùng một read-gate coordinator tổng hợp các pause reasons:

~~~java
import io.netty.channel.ChannelHandlerContext;
import java.util.EnumSet;

enum PauseReason {
    BUSINESS_OVERLOADED,
    OUTBOUND_BACKLOG,
    SERVICE_DRAINING,
    AUTH_PENDING
}

final class AutoReadCoordinator {
    private final ChannelHandlerContext ctx;
    private final EnumSet<PauseReason> reasons =
            EnumSet.noneOf(PauseReason.class);

    AutoReadCoordinator(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    // Chỉ gọi ở Channel EventLoop.
    void pause(PauseReason reason) {
        reasons.add(reason);
        apply();
    }

    // Chỉ gọi ở Channel EventLoop.
    void resume(PauseReason reason) {
        reasons.remove(reason);
        apply();
    }

    private void apply() {
        if (ctx.channel().isActive()) {
            ctx.channel().config().setAutoRead(reasons.isEmpty());
        }
    }

    boolean isPaused() {
        return !reasons.isEmpty();
    }
}
~~~

Code minh họa giả định **AutoReadCoordinator là owner duy nhất của AUTO_READ** và trạng thái khi không có pause reason là true. Không lắp coordinator vào Channel mà vẫn để các thành phần khác trực tiếp gọi `setAutoRead(true)`. Nếu dùng manual demand, gate owner phải điều phối `read()` thay vì bật AUTO_READ.

Mọi cập nhật coordinator phải xảy ra trên EventLoop của Channel. Từ worker:

~~~java
ctx.executor().execute(() -> {
    gate.resume(PauseReason.BUSINESS_OVERLOADED);
});
~~~

Nếu Channel đã inactive và EventLoop shutdown, worker completion không nên bật đọc lại; vẫn phải cleanup application-owned tasks hoặc buffer references.

## 12. Outbound writability khác inbound read demand

`WriteBufferWaterMark` và `Channel.isWritable()` phục vụ **outbound**:

~~~java
channel.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

Nếu pending outbound bytes vượt high watermark, Channel có thể trở thành non-writable; khi giảm xuống dưới low watermark, writable trở lại. Đây **không phải** cùng bộ đếm với inbound `pendingBytes` của business queue.

| Cơ chế | Chiều/tầng | Điều tiết gì? |
|---|---|---|
| `AUTO_READ=false` | Inbound, Channel | Đọc thêm từ socket |
| `ctx.read()` | Outbound read event | Cấp demand để transport đọc |
| `WriteBufferWaterMark` | Outbound, Channel | Pending outbound buffer threshold |
| `Channel.isWritable()` | Outbound, Channel | Tín hiệu producer nên tạm dừng |
| `ChannelFuture` | Outbound write | Hoàn tất thao tác Netty, không phải ACK app |
| TCP receive window | TCP transport | Peer được phép gửi vào receiver buffer |
| HTTP/2 WINDOW_UPDATE | HTTP/2 DATA | Credit per-stream/connection |
| App queue quota | Application | Bytes/tasks chưa xử lý xong |

### Relay: khi destination non-writable, dừng đọc source

Trong TCP proxy, inbound của Channel A được chuyển sang outbound của Channel B:

~~~text
Peer client       Channel A                 Channel B        Peer server
    |                  |                          |                |
    |---- inbound ---->|---- forward ByteBuf ---->|---- outbound -->|
    |                  |                          |                |
    |          A.autoRead=false <---- B non-writable             |
~~~

**Cần tác động vào Channel nguồn A**, không phải tắt đọc B chỉ vì B đang non-writable ở chiều ghi. Khi B trở lại writable, gỡ pause reason của A.

Một fragment pseudo-code minh họa, không phải relay đầy đủ:

~~~java
// Trong callback ở EventLoop của destination B:
sourceChannel.eventLoop().execute(
    () -> sourceReadGate.pause(PauseReason.OUTBOUND_BACKLOG));

// Khi B trở lại writable:
sourceChannel.eventLoop().execute(
    () -> sourceReadGate.resume(PauseReason.OUTBOUND_BACKLOG));
~~~

`sourceReadGate` là coordinator của A, được tạo theo lifecycle của Channel A. A và B có thể thuộc hai EventLoops khác nhau, nên phải schedule đúng owner. Cần xử lý write failures, half-close, timeout, cancellation, outbound ByteBuf ownership và trường hợp A/B đã đóng trước callback.

### channelWritabilityChanged

~~~java
@Override
public void channelWritabilityChanged(
        ChannelHandlerContext ctx) throws Exception {

    if (ctx.channel().isWritable()) {
        // Gợi ý cho producer tạo tiếp một batch nhỏ.
        // Với TCP relay, resume read gate phía source.
    } else {
        // Tạm dừng producer hoặc pause phía source.
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

`isWritable()==true` không có nghĩa peer đã xử lý xong dữ liệu. Tương tự `ChannelFuture` write success không phải ACK nghiệp vụ. Một relay hai chiều phải điều phối cả hai hướng, tránh vòng chờ giữa hai Channel và không block EventLoop.

## 13. TLS, HTTP/1.1, HTTP/2, WebSocket và UDP

### TLS handshake có thể cần đọc trước business

`SslHandler` đứng trước codec ứng dụng. Nếu tắt AUTO_READ ngay lúc TCP connection active mà không phát manual demand, server có thể **không nhận TLS ClientHello** và handshake bị kẹt. Nên:

- Cho handshake một ngân sách/timeout riêng.
- Không dùng business queue overload để chặn handshake/control path không có cơ chế thay thế.
- Chỉ áp business read gate sau TLS ready hoặc có manual read state machine hỗ trợ đúng handshake.
- Nhớ rằng TLS có thể đã đọc/giải mã một phần records trước khi ứng dụng tắt AUTO_READ.

### HTTP/1.1 keep-alive và body chưa hoàn tất

Một Channel có thể có request body dài, chunked encoding hoặc HTTP pipelining. Nếu pause giữa body và business handler đang chờ body hoàn chỉnh để giải phóng tài nguyên, có thể tạo vòng chờ. Khi reject giữa body nhưng muốn giữ keep-alive, server phải drain/discard đúng phần còn lại hoặc đóng; không để decoder nhầm bytes body thành request mới.

### HTTP/2 nhiều stream chung parent TCP Channel

~~~text
HTTP/2 parent Channel
  |
  +-- stream 1: upload lớn, backend chậm
  +-- stream 3: API nhỏ, cần response nhanh
  +-- stream 5: heartbeat/control
~~~

Tắt parent `AUTO_READ` ảnh hưởng **tất cả** HTTP/2 streams và frames, kể cả `WINDOW_UPDATE`, `PING` và `HEADERS`. Nếu chỉ một stream chậm, ưu tiên **HTTP/2 per-stream flow control** và application quota. Tắt AutoRead của parent Channel là biện pháp thô và có thể khiến các stream khác bị starvation.

### WebSocket control frames và liveness

WebSocket là connection full-duplex lâu dài. Khi pause inbound, Ping/Pong/Close frames cũng không thể được đọc như thường lệ, ảnh hưởng heartbeat và close handshake. Phải có timeout/chính sách slow connection, giới hạn inbound message rate và outbound queue; không giữ một WebSocket Channel paused vô thời hạn mà không quan sát.

### UDP không có TCP-style backpressure

`DatagramChannel` có thể ngừng application reads khi AUTO_READ=false, nhưng sender vẫn tiếp tục gửi UDP datagrams. Khi receive buffer đầy, kernel có thể drop. Vì vậy cần PPS/byte limits, bounded state, drop policy và upstream protection; không dựa vào AUTO_READ để làm remote UDP client tự giảm tốc.

## 14. ByteBuf ownership và EventLoop safety

Với `SimpleChannelInboundHandler<ByteBuf>`, inbound frame mặc định auto-release sau callback:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {

    byte[] copy = new byte[frame.readableBytes()];
    frame.getBytes(frame.readerIndex(), copy);

    // Bản copy thuộc worker; inbound ByteBuf vẫn auto-release.
    submitBoundedWork(copy);
}
~~~

Nếu muốn giữ `ByteBuf` đến worker, phải `retain()`/`retainedSlice()` và release ở cả success, exception, timeout, queue rejection hoặc cancellation. Không copy unbounded messages sang `byte[]`. Nếu forward `ByteBuf` qua `ctx.fireChannelRead(msg)`, ownership đã chuyển downstream và handler không được release thêm nếu chưa retain.

**Đọc chậm không chữa được ByteBuf leak.** Ngay cả khi mỗi phút chỉ nhận một frame, một retained buffer không được release vẫn là leak. Sử dụng tests và `ResourceLeakDetector` phù hợp để kiểm tra.

### Không dùng Thread.sleep/queue.put trên EventLoop

Sai:

~~~java
// Sai trong channelRead: chặn cả EventLoop.
Thread.sleep(100);
blockingQueue.put(work);
databaseFuture.get();
completableFuture.join();
~~~

EventLoop có thể phục vụ nhiều Channel. Blocking làm chậm read readiness, write completion, scheduled timers, TLS/HTTP2 control frames và task callbacks dùng để resume. Nên dùng bounded non-blocking submission và overload response.

### Inbound budget khác outbound/decoder/TLS budgets

Per-Channel pending bytes trong ví dụ chỉ đo **business payload đã admit**. Nó không đo `ByteToMessageDecoder` cumulation, TLS record buffers, kernel receive queue, pending outbound writes hoặc state của backend. Một service production cần ngân sách **per-channel + global** và metrics của các lớp tương ứng.

## 15. EmbeddedChannel: kiểm thử AutoRead pause/resume

`EmbeddedChannel` có thể gọi `writeInbound(...)` để đưa thẳng objects vào pipeline. Điều này **bỏ qua kernel socket read scheduling**. Vì vậy một unit test có thể tiếp tục gọi `writeInbound` dù `AUTO_READ=false`; mục đích là kiểm thử gate không vượt quota khi có inbound đã decoded, không phải chứng minh TCP peer đã chậm lại.

### 15.1. Fake executor để kiểm soát worker completion

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.Executor;

final class TestQueueingExecutor implements Executor {
    private final Deque<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.addLast(command);
    }

    int pendingTasks() { return tasks.size(); }

    void runOne() {
        tasks.removeFirst().run();
    }
}
~~~

Executor này chỉ dành cho test, không giới hạn queue và không chạy thread riêng; production phải dùng bounded executor thật.

### 15.2. HIGH pause, LOW resume

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AdaptiveAutoReadHandlerTest {

    @Test
    void pauseOHighVaResumeOLow() {
        TestQueueingExecutor work = new TestQueueingExecutor();

        AdaptiveAutoReadHandler gate =
                new AdaptiveAutoReadHandler(work, 4, 8, 32, 4);

        EmbeddedChannel ch = new EmbeddedChannel(gate);

        ByteBuf first = Unpooled.wrappedBuffer(
                new byte[] {1, 2, 3, 4, 5, 6});
        ByteBuf second = Unpooled.wrappedBuffer(
                new byte[] {7, 8, 9, 10, 11});

        try {
            assertTrue(ch.config().isAutoRead());

            ch.writeInbound(first);
            assertTrue(ch.config().isAutoRead());
            assertEquals(6L, gate.pendingBytesForTest());

            ch.writeInbound(second);
            assertEquals(11L, gate.pendingBytesForTest());
            assertFalse(ch.config().isAutoRead());
            assertEquals(2, gate.inFlightForTest());

            work.runOne();
            ch.runPendingTasks();

            // Sau task đầu: pending=5 vẫn > low=4.
            assertEquals(5L, gate.pendingBytesForTest());
            assertFalse(ch.config().isAutoRead());

            work.runOne();
            ch.runPendingTasks();

            assertEquals(0L, gate.pendingBytesForTest());
            assertEquals(0, gate.inFlightForTest());
            assertTrue(ch.config().isAutoRead());

            assertEquals(0, first.refCnt());
            assertEquals(0, second.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test chủ đích **không** khẳng định AutoRead sẽ chặn `EmbeddedChannel.writeInbound`. Trong production, AUTO_READ ảnh hưởng transport read scheduling, không phải cổng bơm test message.

### 15.3. Hard cap vẫn bảo vệ khi frame vượt ngân sách

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AutoReadHardCapTest {

    @Test
    void frameVuotBudgetBiDongChannel() {
        TestQueueingExecutor work = new TestQueueingExecutor();

        AdaptiveAutoReadHandler gate =
                new AdaptiveAutoReadHandler(work, 2, 4, 8, 10);
        EmbeddedChannel ch = new EmbeddedChannel(gate);

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {1, 2, 3, 4, 5, 6}));

            assertFalse(ch.config().isAutoRead());

            // Synthetic inbound bất kể AUTO_READ=false:
            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {7, 8, 9}));

            assertFalse(ch.isActive());
            // Chỉ task đầu đã được admit.
            assertEquals(1, work.pendingTasks());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Cần test thêm khi executor từ chối, callbacks hoàn thành sau close và handler không resume Channel inactive. `TestQueueingExecutor` giữ `byte[]` tới khi task chạy hoặc bị bỏ cùng executor object; production cần cancel/drain policy rõ.

## 16. Kiểm thử manual read event

Do `read()` là outbound pipeline event, có thể thêm observer:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;

final class ReadCounter extends ChannelOutboundHandlerAdapter {
    private int requests;

    @Override
    public void read(ChannelHandlerContext ctx) throws Exception {
        requests++;
        ctx.read();
    }

    int requests() { return requests; }
}
~~~

Đặt `ReadCounter` **trước** `ManualDemandHandler` trong pipeline để `ctx.read()` của business handler đi qua observer. Dùng `EmbeddedChannel` kiểm tra state machine, nhưng lưu ý EmbeddedChannel thường đã active khi được tạo, nên test kích hoạt `channelActive` giả lập sau khi đặt AUTO_READ=false để cô lập logic:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ManualDemandHandlerTest {

    @Test
    void workerCompletionCoTheDanhThucReadMoi() {
        TestQueueingExecutor work = new TestQueueingExecutor();
        ReadCounter counter = new ReadCounter();
        ManualDemandHandler gate =
                new ManualDemandHandler(work, 1, 64);

        EmbeddedChannel ch = new EmbeddedChannel(counter, gate);

        try {
            ch.config().setAutoRead(false);
            ch.pipeline().fireChannelActive(); // Synthetic test event.

            assertTrue(counter.requests() >= 1);

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {1, 2, 3}));

            assertEquals(1, gate.inFlightForTest());

            int beforeCompletion = counter.requests();
            work.runOne();
            ch.runPendingTasks();

            assertEquals(0, gate.inFlightForTest());
            assertTrue(counter.requests() >= beforeCompletion);
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test trên **không** kiểm chứng OS socket scheduling; nó chứng minh logic `read` có thể đi qua outbound observer và task completion tạo thêm demand. Kiểm tra không lost wakeup và không duplicate demand đầy đủ cần test các thứ tự sự kiện khác nhau trên Netty version thực.

## 17. Integration test bằng socket TCP thật

Một test loopback sử dụng `NioSocketChannel`/`NioServerSocketChannel`, hoặc transport epoll/kqueue trong môi trường đích, nên bao gồm:

1. `AUTO_READ=false`, Channel active nhưng chưa có initial read: không xử lý business bytes.
2. Gọi `read()` đầu tiên: frame đến handler khi socket có dữ liệu.
3. Một TCP write mang nhiều length-prefixed messages: có thể phát nhiều decoded frames trong một read cycle.
4. Worker bị giữ chậm: read demand dừng khi budget đầy.
5. Worker giải phóng slot: manual read tiếp tục mà không cần packet mới đánh thức một state khác.
6. Adaptive mode: HIGH dẫn đến `AUTO_READ=false`, LOW dẫn đến `AUTO_READ=true`.
7. Gửi burst dài hơn hard cap: không enqueue/copy quá giới hạn.
8. Executor bị reject, Channel bị đóng: không leak retained buffers hoặc stuck callbacks.
9. Peer disconnect giữa lúc server paused.
10. TLS handshake với read gate: không deadlock TLS records.
11. HTTP/2 nhiều streams: parent Channel pause có ảnh hưởng cả control frames không?
12. TCP kernel receive buffer, peer send throughput và write queue được đo cùng app metrics.

Không thử flood trên mạng công cộng hoặc endpoint không được phép. Sử dụng môi trường test có giới hạn, đo p95/p99 latency, RSS/heap/direct, EventLoop lag, queue depths và error rate.

### Tại sao không thể chỉ nhìn app inbound counter?

Nếu `AUTO_READ=false`, `channelRead` callbacks giảm. Nhưng peer có thể đang gửi và bytes vẫn nằm ở kernel receive buffer hoặc TCP send queue của peer. Để xác định nguyên nhân, phải ghép metrics application và TCP/socket/host, không suy từ một counter ở handler rằng network đã dừng hoàn toàn.

## 18. Quan sát backpressure

| Metric gợi ý | Loại | Ý nghĩa |
|---|---|---|
| `netty_active_channels` | Gauge | Số Channel đang hoạt động |
| `netty_auto_read_paused_channels` | Gauge | Số Channel bị pause |
| `netty_read_pause_total{reason}` | Counter | Pause theo lý do hữu hạn |
| `netty_read_resume_total{reason}` | Counter | Resume theo lý do |
| `netty_read_pause_duration_seconds` | Histogram | Thời gian Channel không đọc |
| `netty_read_requests_total` | Counter | Số manual read demands |
| `netty_inbound_payload_bytes_total` | Counter | Bytes được decode ở app |
| `netty_channel_inflight_tasks` | Gauge | Tasks đang xử lý |
| `netty_channel_pending_bytes` | Gauge | Payload bytes đã nhận chưa xử lý |
| `netty_global_pending_bytes` | Gauge | Tổng pending cả process |
| `netty_worker_queue_depth` | Gauge | Backlog worker |
| `netty_worker_rejected_total` | Counter | Executor rejects |
| `netty_channel_overload_close_total` | Counter | Đóng Channel khi cap đầy |
| `netty_outbound_pending_bytes` | Gauge | Backlog ghi outbound |
| `netty_eventloop_lag_seconds` | Histogram | EventLoop chậm |
| `netty_direct_memory_used_bytes` | Gauge | Direct memory liên quan buffers |

Không đưa Channel ID, raw IP, request ID vào metric label unbounded. Dùng labels hữu hạn như listener, transport, pause reason; debug một Channel cụ thể bằng log/tracing sampled và có quyền truy cập phù hợp.

### Nhận diện lỗi

| Hiện tượng | Kiểm tra |
|---|---|
| Channel bị pause mãi | Worker completion, low watermark và resume callback |
| `read()` gọi liên tục nhưng không có data | Socket chưa ready, read event bị intercept/nuốt, peer không gửi |
| PendingBytes liên tục tăng | Admission/copy quota sai, worker chậm hoặc thiếu completion |
| AutoRead bật/tắt nhanh | High/low quá sát nhau; cần hysteresis |
| Full read cycle vẫn đưa thêm frames sau pause | Decoder cumulation, hard cap, read-loop behavior |
| EventLoop lag khi queue đầy | `CallerRunsPolicy`, `BlockingQueue.put`, blocking I/O |
| Outbound non-writable nhưng vẫn nhận vô hạn | Chưa nối outbound state với inbound gate |
| HTTP/2 mọi stream đứng | Parent AUTO_READ pause hoặc connection flow window |
| UDP datagrams bị mất | Kernel drops/UDP receive buffer, không có TCP backpressure |
| RSS tăng dù đã pause | Buffers/worker queues/TLS/native contexts hoặc ByteBuf leak |

Mỗi lần pause cần có nguyên nhân, timestamp và một đường resume/cancel; mỗi accepted task cần hoàn thành hoặc hủy và trả budget **đúng một lần**.

## 19. Tình huống thực tế: TCP gateway đứng im sau khi chống quá tải

Một gateway Netty nhận sensor frames, xử lý rồi ghi DB. Ban đầu executor dùng queue không giới hạn và heap tăng mạnh khi DB chậm. Sau đó đội vận hành gọi `setAutoRead(false)` khi queue vượt 1.000 items, nhưng sau một sự cố DB một số Channel không tiếp tục nhận dữ liệu dù DB đã hồi phục.

Phân tích:

1. Pause thực hiện nhưng **worker completion không có resume path**.
2. Đọc TCP hiện tại vẫn phát thêm frames sau pause.
3. Có handler khác tiếp tục `ctx.read()`, khiến chính sách pause thiếu nhất quán.
4. Executor dùng `CallerRunsPolicy` nên khi đầy, JDBC chạy trên EventLoop.
5. Global queue và per-channel state không được phân biệt; một client làm ảnh hưởng nhiều client.
6. Không có metric paused duration và không có test lost wakeup.

Cách cải tiến:

- Đặt HIGH, LOW và hard cap bằng **bytes + tasks**.
- Admission trước khi copy/retain payload.
- Sử dụng bounded executor với reject policy rõ.
- Worker completion trả budget trên Channel EventLoop.
- Với adaptive mode, resume khi pending <= LOW.
- Với manual mode, yêu cầu read mới khi có slot và chưa có demand pending.
- Một read gate owner tổng hợp các pause reasons.
- Có timeout/cancellation và resource cleanup cho Channel inactive.
- Đo per-Channel lẫn global pending, EventLoop lag và worker rejects.
- Test bằng EmbeddedChannel cho logic và socket integration cho OS behavior.

**Bài học:** “dừng đọc” mới là một nửa backpressure. Nửa còn lại là **đánh thức đúng lúc**, đồng thời giữ invariant tài nguyên ngay cả khi read cycle đang kết thúc.

## 20. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ gọi `setAutoRead(false)` | Channel đứng mãi | Completion path để resume |
| High và Low bằng nhau | Flapping | Hysteresis đủ biên độ |
| Cho rằng một `read()` trả một message | Over-admit frames | Hard cap và admission per frame |
| Tin pause thu hồi kernel/decoder buffers | Memory accounting sai | Theo dõi in-flight và cumulation |
| Đặt AUTO_READ trên parent listening Channel | Ảnh hưởng accept | `childOption(AUTO_READ)` |
| Manual mode quên initial read | Không có inbound progress | `channelActive -> ctx.read` |
| Chỉ gọi manual read ở readComplete | Mất wakeup khi worker hoàn tất muộn | Completion cũng phải maybeRead |
| Worker tùy tiện gọi setAutoRead(true) | Race, gỡ pause reason của người khác | Dispatch về EventLoop/coordinator |
| Nhiều handler cùng sở hữu AUTO_READ | Inconsistent state | Một gate owner |
| Nuốt outbound `read(ctx)` | Transport không được yêu cầu đọc | Forward `ctx.read()` |
| Dùng `CallerRunsPolicy` cho JDBC/file | Chặn EventLoop | Bounded executor + AbortPolicy |
| Dùng `BlockingQueue.put` trên EventLoop | Tắc toàn loop | Nonblocking admission |
| Chỉ dùng per-Channel task cap | Global JVM vẫn quá tải | Global queue/connection budgets |
| Dùng outbound isWritable làm quota inbound | Nhầm hướng tín hiệu | Đếm business pending riêng |
| Dừng parent HTTP/2 vì một stream | Starvation/control stalls | HTTP/2 stream flow control |
| Dừng UDP và nghĩ peer đã chậm lại | Kernel drop packets | PPS/byte rate limit |
| Async giữ ByteBuf sau auto-release | Use-after-release | Copy/retain + release |
| Chỉ chạy EmbeddedChannel tests | Chưa test TCP readiness | Integration test |
| Không release budgets khi cancel | Leak logic và Channel stuck | Completion/cancellation ownership |

## 21. Checklist phát hành

- Đã xác định nguồn overload: inbound frames, business worker, outbound hay transport?
- Đã chọn adaptive AUTO_READ hoặc manual demand nhất quán?
- Với TCP server, đã dùng đúng `childOption` cho accepted Channels?
- Manual mode có initial `read()` ở `channelActive`?
- Có biết một `read()` có thể tạo nhiều frames?
- Manual mode có xử lý `channelReadComplete` và worker completion để không lost wakeup?
- Có cờ `readRequested` tránh duplicate demands?
- Adaptive mode có HIGH/LOW hysteresis và hard cap?
- Quota có tính cả pending bytes và in-flight task count?
- Executor có giới hạn và từ chối nhanh thay vì block EventLoop?
- Có admission trước khi copy/retain ByteBuf?
- Completion/cancellation trả budget đúng một lần?
- Có dispatch thay đổi Channel state về EventLoop?
- Có coordinator khi nhiều nguyên nhân pause?
- Có xử lý Channel inactive, timeout và shutdown?
- Có phân biệt outbound watermark với inbound AutoRead?
- Có xem xét TCP relay pause phía source theo destination writability?
- TLS handshake vẫn có đủ read demand?
- HTTP/2 sử dụng stream flow-control thay vì pause parent tùy tiện?
- WebSocket heartbeat/close không bị kẹt vô hạn?
- UDP đã có drop/rate limiting riêng?
- Metrics có paused count/duration, pending bytes, rejects, EventLoop lag?
- Đã test EmbeddedChannel state và TCP real socket behavior?
- Có test nhiều messages trong một read cycle, executor reject, disconnect?
- Có tổng memory/connection budget và overload policy rõ?

### Câu hỏi tự kiểm tra

1. **AUTO_READ=true làm gì?** Netty tự điều phối các lượt đọc inbound mới.
2. **AUTO_READ=false có xóa kernel receive buffer?** Không.
3. **`ctx.read()` có trả `ByteBuf` trực tiếp?** Không, nó phát outbound read event bất đồng bộ.
4. **`channel.read()` và `ctx.read()` khác điểm gì?** Điểm bắt đầu trong outbound pipeline.
5. **Một read() có đúng một message?** Không.
6. **`channelReadComplete` giúp gì?** Cho biết một read cycle kết thúc, thích hợp xem xét demand tiếp.
7. **Manual mode cần initial read khi nào?** Khi Channel active và đủ budget.
8. **Vì sao cần wakeup từ worker completion?** Tránh stuck sau readComplete lúc queue đầy.
9. **Hysteresis giải quyết gì?** Giảm bật/tắt liên tục.
10. **Vì sao hard cap vẫn cần sau pause?** Read loop/decoder có thể còn delivered frames.
11. **WriteBufferWaterMark quản lý inbound?** Không, outbound pending/writability.
12. **isWritable()==true có chứng minh business queue còn chỗ?** Không.
13. **Tại sao cần global quota cùng per-Channel quota?** Nhiều Channel có thể cộng lại làm JVM quá tải.
14. **CallerRunsPolicy có thể nguy hiểm thế nào?** Chạy blocking worker trên EventLoop khi queue đầy.
15. **SimpleChannelInboundHandler<ByteBuf> mặc định auto-release không?** Có.
16. **Có nên bật lại AutoRead trực tiếp từ worker?** Không; dispatch về Channel EventLoop.
17. **Tắt đọc lúc TLS handshake có thể gây kẹt?** Có.
18. **Parent HTTP/2 AUTO_READ=false có chỉ tác động một stream?** Không.
19. **UDP sender có tự dừng khi server AUTO_READ=false?** Không.
20. **Read demand đi chiều nào trong pipeline?** Outbound, từ vị trí gọi về head.
21. **Một outbound handler nuốt read event gây gì?** Không có demand đến transport.
22. **Write future success có phải ACK từ peer?** Không.
23. **EmbeddedChannel.writeInbound tuân theo AUTO_READ=false của socket?** Không; nó bơm trực tiếp object vào pipeline.
24. **Một Channel đã inactive có nên được resume?** Không.
25. **Có thể thay backpressure bằng Thread.sleep?** Không, nó chặn EventLoop.
26. **Business request đã được accept có bị hủy khi pause không?** Không; cần completion/cancellation riêng.
27. **Đâu là khác biệt chính adaptive vs manual?** Adaptive bật/tắt tự động; manual chủ động cấp read demand.
28. **Mục tiêu của pause reasons là gì?** Tránh một thành phần gỡ pause do thành phần khác yêu cầu.
29. **Có thể chỉ theo dõi Java heap để biết backlog đầy đủ?** Không, còn direct/native/kernel/decoder state.
30. **Một giải pháp backpressure hoàn chỉnh cần gì?** Bounded budgets, pause, wakeup/resume, overload handling và đo lường.

**Ghi nhớ:** `AUTO_READ=false` dừng việc Netty tự cấp lượt đọc mới; `ctx.read()` hoặc `channel.read()` chủ động cấp **read demand**, không bảo đảm đúng một message. Để hệ thống ổn định, cần high/low hysteresis, hard cap, bounded executor, một owner điều phối read state, callback completion trả budget và ByteBuf ownership chính xác. Adaptive mode resume bằng `setAutoRead(true)` khi pending giảm; manual mode resume bằng `read()` ở `channelReadComplete` hoặc worker completion. Cả hai phải phối hợp với TCP/TLS/HTTP/2/WebSocket/UDP semantics, EventLoop non-blocking và integration tests với socket thật.


