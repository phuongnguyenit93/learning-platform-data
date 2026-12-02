# Thêm heartbeat, reconnect và xử lý yêu cầu đang chờ

Trong một ứng dụng Netty, việc gọi `connect()` thành công chỉ xác nhận rằng kết nối TCP đã được thiết lập tại một thời điểm. Sau đó, mạng có thể mất gói, thiết bị chuyển mạng, máy chủ khởi động lại hoặc một kết nối TCP rơi vào trạng thái nửa mở (half-open). Ở phía ứng dụng, những tình huống này thường biểu hiện thành request không có response, ghi dữ liệu thất bại hoặc kết nối vẫn có vẻ tồn tại dù đầu bên kia đã không còn xử lý được.

Bài học này xây dựng ba phần phối hợp với nhau:

- **Heartbeat** trao đổi Ping/Pong ở tầng ứng dụng để xác nhận peer còn phản hồi.
- **Reconnect** khôi phục kết nối theo lịch có backoff và jitter, tránh tạo một đợt kết nối dồn dập khi máy chủ gặp sự cố.
- **Pending requests** lưu lời hứa kết quả theo request ID, đặt timeout và kết thúc đúng cách khi nhận response, ghi thất bại hoặc mất kết nối.

Các ví dụ dùng Netty 4.x và Java. `Ping`, `Pong`, `RequestFrame`, `ResponseFrame`, `MessageDecoder` và `MessageEncoder` là các kiểu thông điệp cùng codec của giao thức ứng dụng; phần đóng khung và mã hóa payload cần được triển khai phù hợp với giao thức thực tế.

## 1. Xác định trạng thái cần quản lý

TCP cung cấp một luồng byte tin cậy trong phạm vi kết nối, nhưng không tự xác nhận rằng tiến trình ở đầu bên kia vẫn đang xử lý nghiệp vụ. Một số trường hợp cần phân biệt:

| Tình huống | Dấu hiệu có thể quan sát | Cách xử lý |
|---|---|---|
| Peer vẫn hoạt động nhưng ít gửi dữ liệu | Không có inbound message trong một khoảng thời gian | Gửi Ping và chờ Pong |
| Đường mạng bị đứt hoặc peer dừng đột ngột | Không có Pong, reader idle hoặc write thất bại | Đóng channel và bắt đầu reconnect |
| Máy chủ đang khởi động lại | Kết nối bị đóng hoặc connect thất bại | Retry có backoff và jitter |
| Request đã gửi nhưng response bị mất | Future của request chưa hoàn tất | Timeout và hoàn tất future bằng lỗi |
| Response đến sau timeout | Request ID không còn trong pending map | Bỏ qua hoặc ghi log response quá hạn |
| Client mất kết nối khi còn request đang chờ | Nhiều future chưa hoàn tất | Kết thúc tất cả pending request của channel cũ |

Một client có thể mô hình hóa vòng đời kết nối bằng các trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: start / retry
    CONNECTING --> CONNECTED: TCP connect thành công
    CONNECTING --> DISCONNECTED: connect thất bại
    CONNECTED --> DISCONNECTED: channelInactive / heartbeat timeout
    CONNECTED --> STOPPED: stop
    DISCONNECTED --> STOPPED: stop
    STOPPED --> [*]
~~~

Các chuyển trạng thái cần được bảo vệ để nhiều sự kiện đồng thời không khởi tạo nhiều kết nối. Trong Netty, callback của một channel thường chạy trên EventLoop của channel đó. Có thể tận dụng đặc tính này cho trạng thái riêng của channel; những trạng thái được chia sẻ giữa nhiều EventLoop cần dùng cơ chế đồng bộ như `AtomicBoolean`, `AtomicInteger` hoặc `volatile`.

## 2. Thiết kế heartbeat ở tầng ứng dụng

### TCP keepalive và application heartbeat

`ChannelOption.SO_KEEPALIVE` bật TCP keepalive của hệ điều hành. Cơ chế này hữu ích để phát hiện một số kết nối chết, nhưng chu kỳ và cách phát hiện phụ thuộc cấu hình hệ điều hành. Nó thường không phù hợp để làm tín hiệu liveness nhanh cho nghiệp vụ.

Application heartbeat dùng thông điệp của giao thức, ví dụ:

- Client gửi `Ping(sequence)`.
- Server nhận Ping và trả `Pong(sequence)`.
- Client chỉ xem Pong có cùng sequence là phản hồi cho Ping đang chờ.
- Nếu quá thời hạn mà chưa nhận được Pong tương ứng, client đóng channel. `channelInactive` sẽ kích hoạt luồng reconnect.

Sequence giúp phân biệt Pong hiện tại với Pong cũ đến muộn. Nếu giao thức đã có message ID hoặc correlation ID, có thể tái sử dụng định dạng đó.

Heartbeat phải được mã hóa và giải mã như các message khác. Hai bên cần thống nhất loại message, cách biểu diễn sequence, giới hạn kích thước frame và cách xử lý message không hợp lệ. Không nên dùng một chuỗi ký tự tùy ý nếu giao thức đang dùng frame nhị phân có type rõ ràng.

### Cấu hình pipeline với IdleStateHandler

`IdleStateHandler` phát ra `IdleStateEvent` khi channel không có hoạt động đọc hoặc ghi trong khoảng thời gian đã cấu hình. Ví dụ dưới đây gửi Ping khi không ghi dữ liệu trong 15 giây và đóng channel nếu không nhận dữ liệu trong 45 giây:

~~~java
ChannelPipeline pipeline = channel.pipeline();
pipeline.addLast("idle", new IdleStateHandler(
        45,  // reader idle: không nhận dữ liệu trong 45 giây
        15,  // writer idle: không ghi dữ liệu trong 15 giây
        0,   // không dùng all-idle
        TimeUnit.SECONDS
));
pipeline.addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(1_048_576, 0, 4, 0, 4));
pipeline.addLast("messageDecoder", new MessageDecoder());
pipeline.addLast("messageEncoder", new MessageEncoder());
pipeline.addLast("heartbeat", new HeartbeatHandler(10));
pipeline.addLast("responses", new ResponseHandler(pendingRequests));
~~~

Thứ tự pipeline có ý nghĩa ở cả hai chiều. Inbound event đi từ đầu pipeline đến cuối pipeline: idle handler, decoder, heartbeat handler rồi response handler. Outbound write đi ngược chiều; khi `HeartbeatHandler` gọi `ctx.writeAndFlush(...)`, Netty tìm encoder ở phía trước handler đó.

Các con số 15, 45 và 10 giây chỉ là giá trị minh họa. Hãy chọn chúng dựa trên độ trễ mạng, tần suất message bình thường, thời gian xử lý tối đa và yêu cầu phát hiện sự cố. Reader idle chỉ phù hợp nếu giao thức đảm bảo peer sẽ gửi một message nào đó trong khoảng thời gian này, chẳng hạn Pong. Nếu server có thể im lặng hợp lệ lâu hơn, hãy dựa vào deadline của Pong thay vì đóng kết nối chỉ vì reader idle.

### HeartbeatHandler

Handler dưới đây chỉ cho phép một Ping chưa được xác nhận tại một thời điểm. Nó phản hồi Ping do peer gửi, nhận Pong đúng sequence, và đóng channel nếu Pong không đến đúng hạn.

~~~java
public final class HeartbeatHandler extends ChannelDuplexHandler {
    private final long pongTimeoutSeconds;

    // Handler này được tạo riêng cho mỗi channel; các field được truy cập
    // trên EventLoop của channel.
    private long nextSequence;
    private long outstandingSequence = -1L;
    private ScheduledFuture<?> pongTimeout;

    public HeartbeatHandler(long pongTimeoutSeconds) {
        if (pongTimeoutSeconds <= 0) {
            throw new IllegalArgumentException("pongTimeoutSeconds must be positive");
        }
        this.pongTimeoutSeconds = pongTimeoutSeconds;
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt instanceof IdleStateEvent) {
            IdleState state = ((IdleStateEvent) evt).state();

            if (state == IdleState.WRITER_IDLE) {
                sendPing(ctx);
                return;
            }

            if (state == IdleState.READER_IDLE) {
                ctx.close();
                return;
            }
        }

        ctx.fireUserEventTriggered(evt);
    }

    private void sendPing(ChannelHandlerContext ctx) {
        // Ping trước đó chưa được xác nhận. Deadline của nó sẽ đóng channel.
        if (outstandingSequence != -1L) {
            return;
        }

        final long sequence = ++nextSequence;
        outstandingSequence = sequence;

        ctx.writeAndFlush(new Ping(sequence)).addListener(future -> {
            if (!future.isSuccess()) {
                ctx.close();
            }
        });

        pongTimeout = ctx.executor().schedule(() -> {
            if (outstandingSequence == sequence) {
                ctx.close();
            }
        }, pongTimeoutSeconds, TimeUnit.SECONDS);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        if (msg instanceof Ping) {
            Ping ping = (Ping) msg;
            ctx.writeAndFlush(new Pong(ping.sequence()));
            return;
        }

        if (msg instanceof Pong) {
            Pong pong = (Pong) msg;
            if (pong.sequence() == outstandingSequence) {
                outstandingSequence = -1L;
                cancelPongTimeout();
            }
            // Pong cũ hoặc không khớp không được chuyển thành response nghiệp vụ.
            return;
        }

        ctx.fireChannelRead(msg);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cancelPongTimeout();
        outstandingSequence = -1L;
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        cancelPongTimeout();
        super.handlerRemoved(ctx);
    }

    private void cancelPongTimeout() {
        if (pongTimeout != null) {
            pongTimeout.cancel(false);
            pongTimeout = null;
        }
    }
}
~~~

`ctx.executor().schedule(...)` lên lịch trên EventLoop, do đó callback timeout và các callback inbound của handler được tuần tự hóa trên cùng EventLoop. Không cần tạo một thread riêng cho mỗi heartbeat. Khi channel đóng hoặc handler bị gỡ, timeout phải được hủy để tránh giữ tham chiếu không cần thiết.

Trong ví dụ, Ping/Pong là object thông điệp không giữ `ByteBuf`. Nếu giao thức của bạn dùng `ByteBuf` hoặc message có reference counting, hãy bảo đảm quyền sở hữu và gọi `release()` đúng lúc. Có thể dùng `SimpleChannelInboundHandler` cho handler tiêu thụ message để Netty tự giải phóng message được nhận theo hợp đồng của lớp đó.

## 3. Tự động kết nối lại có kiểm soát

### Vì sao cần backoff và jitter

Nếu hàng nghìn client cùng mất kết nối và tất cả retry sau đúng một giây, máy chủ vừa khởi động lại có thể nhận một đợt kết nối lớn cùng lúc. Đây là hiện tượng retry storm.

Exponential backoff tăng thời gian chờ sau mỗi lần thất bại, ví dụ 1, 2, 4, 8 giây, rồi giới hạn ở 30 giây. Jitter thêm độ ngẫu nhiên để các client không retry đồng bộ.

| Lần thử | Backoff cơ sở | Ví dụ khoảng chờ có jitter |
|---:|---:|---:|
| 1 | 1 giây | 0,5–1 giây |
| 2 | 2 giây | 1–2 giây |
| 3 | 4 giây | 2–4 giây |
| 4 | 8 giây | 4–8 giây |
| Các lần sau | Tối đa 30 giây | 15–30 giây |

Khi kết nối ổn định đủ lâu, reset bộ đếm retry. Không reset ngay khi TCP connect thành công vì kết nối có thể liên tục mở rồi đóng trong vài mili giây.

### ReconnectController

Một controller có thể dùng chung giữa các channel nếu được đánh dấu `@ChannelHandler.Sharable` và mọi trạng thái dùng chung đều thread-safe. Ví dụ sau tạo `Bootstrap` một lần, tạo lại pipeline cho mỗi channel và dùng chính controller để nhận `channelActive`/`channelInactive`.

~~~java
@ChannelHandler.Sharable
public final class ReconnectController extends ChannelInboundHandlerAdapter {
    private static final long INITIAL_DELAY_MS = 1_000L;
    private static final long MAX_DELAY_MS = 30_000L;
    private static final long STABLE_PERIOD_SECONDS = 30L;

    private final EventLoopGroup group;
    private final String host;
    private final int port;
    private final Bootstrap bootstrap;

    private final AtomicBoolean running = new AtomicBoolean();
    private final AtomicBoolean connecting = new AtomicBoolean();
    private final AtomicBoolean retryScheduled = new AtomicBoolean();
    private final AtomicInteger attempts = new AtomicInteger();

    private volatile Channel channel;
    private volatile ScheduledFuture<?> retryTask;

    public ReconnectController(
            EventLoopGroup group,
            String host,
            int port,
            PendingRequests pendingRequests) {
        this.group = group;
        this.host = host;
        this.port = port;

        this.bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .option(ChannelOption.WRITE_BUFFER_WATER_MARK,
                        new WriteBufferWaterMark(32 * 1024, 128 * 1024))
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline pipeline = ch.pipeline();
                        pipeline.addLast("reconnect", ReconnectController.this);
                        pipeline.addLast("idle", new IdleStateHandler(
                                45, 15, 0, TimeUnit.SECONDS));
                        pipeline.addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                        1_048_576, 0, 4, 0, 4));
                        pipeline.addLast("messageDecoder", new MessageDecoder());
                        pipeline.addLast("messageEncoder", new MessageEncoder());
                        pipeline.addLast("heartbeat", new HeartbeatHandler(10));
                        pipeline.addLast("responses",
                                new ResponseHandler(pendingRequests));
                    }
                });
    }

    public void start() {
        if (running.compareAndSet(false, true)) {
            connect();
        }
    }

    private void connect() {
        Channel current = channel;
        if (!running.get()
                || (current != null && current.isActive())
                || !connecting.compareAndSet(false, true)) {
            return;
        }

        bootstrap.connect(host, port).addListener((ChannelFutureListener) future -> {
            connecting.set(false);

            if (!running.get()) {
                if (future.isSuccess()) {
                    future.channel().close();
                }
                return;
            }

            if (!future.isSuccess()) {
                scheduleReconnect();
            }
            // Khi thành công, channelActive() sẽ cập nhật channel hiện tại.
        });
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        Channel connected = ctx.channel();
        channel = connected;

        connected.eventLoop().schedule(() -> {
            if (connected.isActive()) {
                attempts.set(0);
            }
        }, STABLE_PERIOD_SECONDS, TimeUnit.SECONDS);

        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        if (channel == ctx.channel()) {
            channel = null;
        }

        ctx.fireChannelInactive();
        scheduleReconnect();
    }

    private void scheduleReconnect() {
        Channel current = channel;
        if (!running.get()
                || (current != null && current.isActive())
                || !retryScheduled.compareAndSet(false, true)) {
            return;
        }

        int exponent = Math.min(attempts.getAndIncrement(), 10);
        long baseDelay = Math.min(
                MAX_DELAY_MS, INITIAL_DELAY_MS * (1L << exponent));
        long delay = ThreadLocalRandom.current().nextLong(
                Math.max(1L, baseDelay / 2L), baseDelay + 1L);

        retryTask = group.next().schedule(() -> {
            retryScheduled.set(false);
            connect();
        }, delay, TimeUnit.MILLISECONDS);
    }

    public void stop() {
        running.set(false);

        ScheduledFuture<?> scheduled = retryTask;
        if (scheduled != null) {
            scheduled.cancel(false);
        }
        retryScheduled.set(false);

        Channel current = channel;
        if (current != null) {
            current.close();
        }
        // Chủ sở hữu EventLoopGroup sẽ gọi shutdownGracefully() khi ứng dụng dừng.
    }
}
~~~

Controller cần được tạo một lần cho một client logic. Vì controller được thêm vào pipeline của nhiều channel nên `@ChannelHandler.Sharable` là bắt buộc; các field dùng chung đã được bảo vệ bằng atomic hoặc `volatile`. Những handler như `HeartbeatHandler` và `ResponseHandler` được tạo mới cho từng channel vì chúng giữ trạng thái riêng của kết nối.

Các điểm cần chú ý:

- `connecting` ngăn nhiều lệnh connect chạy đồng thời.
- `retryScheduled` bảo đảm chỉ có một lần retry được lên lịch.
- `channelInactive` là điểm nhận biết channel hiện tại đã đóng, kể cả khi đóng do heartbeat timeout.
- Khi `stop()` đặt `running=false`, các callback đến muộn không được tạo kết nối mới.
- `EventLoopGroup` thường có vòng đời cấp ứng dụng. Chỉ gọi `shutdownGracefully()` tại nơi thực sự sở hữu group, sau khi client và các channel đã dừng.

Nếu sử dụng TLS, hãy thêm `SslHandler` vào pipeline trước decoder/encoder của giao thức ứng dụng. Chỉ đánh dấu kết nối sẵn sàng gửi request sau khi TLS handshake thành công; TCP connect thành công chưa có nghĩa là phiên TLS đã sẵn sàng.

## 4. Quản lý request đang chờ bằng request ID

### Tương quan request và response

Khi nhiều request được gửi đồng thời trên cùng một channel, không thể dựa vào thứ tự hoàn tất để ghép response. Mỗi request cần có một ID duy nhất và response phải trả lại ID đó.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Client as Netty client
    participant Server as Netty server
    App->>Client: request(id=42)
    Client->>Client: pending[42] = Promise
    Client->>Server: RequestFrame(42)
    Server-->>Client: ResponseFrame(42)
    Client->>Client: remove pending[42]
    Client-->>App: complete Promise
~~~

Pending map có thể là `ConcurrentHashMap<Long, Pending>`. Mỗi entry giữ `CompletableFuture` và timeout task. Entry phải được xóa trong mọi đường kết thúc: response đến, timeout, write thất bại hoặc channel đóng.

### PendingRequests có giới hạn

Ví dụ sau giới hạn số request đồng thời bằng `Semaphore`. Khi channel không active, không writable hoặc đã đủ pending request, lời gọi bị từ chối ngay để áp dụng backpressure ở tầng ứng dụng.

~~~java
public final class PendingRequests {
    private final ConcurrentMap<Long, Pending> pending =
            new ConcurrentHashMap<>();
    private final AtomicLong nextId = new AtomicLong();
    private final Semaphore capacity;

    public PendingRequests(int maxPending) {
        if (maxPending <= 0) {
            throw new IllegalArgumentException("maxPending must be positive");
        }
        this.capacity = new Semaphore(maxPending);
    }

    public CompletableFuture<ResponseFrame> send(
            Channel channel,
            byte[] payload,
            Duration timeout) {
        if (timeout.isZero() || timeout.isNegative()) {
            return failedFuture(new IllegalArgumentException(
                    "timeout must be positive"));
        }
        if (channel == null || !channel.isActive()) {
            return failedFuture(new ClosedChannelException());
        }
        if (!channel.isWritable()) {
            return failedFuture(new RejectedExecutionException(
                    "Channel đang vượt ngưỡng write buffer"));
        }
        if (!capacity.tryAcquire()) {
            return failedFuture(new RejectedExecutionException(
                    "Đã đạt giới hạn pending request"));
        }

        long requestId = nextId.incrementAndGet();
        Pending entry = new Pending();
        pending.put(requestId, entry);

        byte[] body = Arrays.copyOf(payload, payload.length);
        try {
            channel.eventLoop().execute(() -> {
                // EventLoop tuần tự hóa việc đặt deadline và ghi request.
                // Nếu channel đã đóng hoặc entry đã bị failAll() loại bỏ,
                // không gửi request từ một thao tác đã hết hiệu lực.
                if (pending.get(requestId) != entry) {
                    return;
                }
                if (!channel.isActive()) {
                    fail(requestId, entry, new ClosedChannelException());
                    return;
                }
                if (!channel.isWritable()) {
                    fail(requestId, entry, new RejectedExecutionException(
                            "Channel không còn writable"));
                    return;
                }

                entry.timeoutTask = channel.eventLoop().schedule(
                        () -> fail(requestId, entry,
                                new TimeoutException(
                                        "Request timed out: " + requestId)),
                        timeout.toNanos(),
                        TimeUnit.NANOSECONDS);

                channel.writeAndFlush(new RequestFrame(requestId, body))
                        .addListener((ChannelFutureListener) future -> {
                            if (!future.isSuccess()) {
                                fail(requestId, entry, future.cause());
                            }
                        });
            });
        } catch (RejectedExecutionException error) {
            fail(requestId, entry, error);
        }

        return entry.promise;
    }

    public void complete(ResponseFrame response) {
        Pending entry = pending.remove(response.requestId());
        if (entry == null) {
            // Response có thể đến sau timeout hoặc sau khi channel đã đóng.
            return;
        }

        entry.cancelTimeout();
        capacity.release();
        entry.promise.complete(response);
    }

    public void failAll(Throwable cause) {
        pending.forEach((requestId, entry) -> fail(requestId, entry, cause));
    }

    private void fail(long requestId, Pending entry, Throwable cause) {
        // Chỉ thread thắng thao tác remove mới được release capacity và complete.
        if (pending.remove(requestId, entry)) {
            entry.cancelTimeout();
            capacity.release();
            entry.promise.completeExceptionally(cause);
        }
    }

    private static <T> CompletableFuture<T> failedFuture(Throwable cause) {
        CompletableFuture<T> future = new CompletableFuture<>();
        future.completeExceptionally(cause);
        return future;
    }

    private static final class Pending {
        private final CompletableFuture<ResponseFrame> promise =
                new CompletableFuture<>();
        private volatile ScheduledFuture<?> timeoutTask;

        private void cancelTimeout() {
            ScheduledFuture<?> task = timeoutTask;
            if (task != null) {
                task.cancel(false);
            }
        }
    }
}
~~~

`ResponseHandler` chuyển response đã giải mã cho pending map và kết thúc các request còn lại khi channel đóng:

~~~java
public final class ResponseHandler
        extends SimpleChannelInboundHandler<ResponseFrame> {
    private final PendingRequests pendingRequests;

    public ResponseHandler(PendingRequests pendingRequests) {
        this.pendingRequests = pendingRequests;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ResponseFrame response) {
        pendingRequests.complete(response);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        pendingRequests.failAll(new ClosedChannelException());
        ctx.fireChannelInactive();
    }
}
~~~

`SimpleChannelInboundHandler<ResponseFrame>` chỉ tiêu thụ response đúng kiểu; các inbound message khác được chuyển tiếp theo cơ chế của Netty. Nếu `ResponseFrame` chứa dữ liệu reference-counted, handler này cũng giúp giải phóng message sau khi `channelRead0` kết thúc. Hãy xác định rõ ownership nếu response được chuyển cho code khác giữ lại lâu hơn callback.

Một số nguyên tắc quan trọng:

1. Đăng ký pending entry trước khi gửi request để response đến nhanh vẫn tìm thấy entry.
2. Mọi đường kết thúc phải xóa entry và hủy timeout. `remove(key, value)` bảo đảm chỉ một đường đua thắng và chỉ giải phóng semaphore một lần.
3. Khi channel đóng, fail toàn bộ request gắn với channel đó. Không để future treo vô hạn.
4. Response không còn request ID tương ứng là response quá hạn, trùng lặp hoặc không hợp lệ; ghi log/metric phù hợp rồi bỏ qua.
5. Giới hạn số pending request và kích thước payload. Một semaphore chỉ giới hạn số lượng; nếu payload có kích thước rất khác nhau, cần thêm giới hạn tổng byte.

## 5. Kết hợp reconnect với pending request

Khi channel cũ đóng, controller sẽ lên lịch kết nối mới. `ResponseHandler.channelInactive()` đồng thời kết thúc các request đang chờ trên channel cũ bằng `ClosedChannelException`. Khi kết nối mới hoạt động, ứng dụng có thể gửi request mới qua channel mới.

Không nên tự động gửi lại mọi request chưa nhận response. Nếu client đã gửi request đến server, server có thể đã thực hiện nghiệp vụ nhưng response bị mất trên đường về. Gửi lại một thao tác tạo đơn hàng hoặc trừ tiền có thể thực hiện nghiệp vụ hai lần.

Có ba chính sách thường gặp:

| Chính sách | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Fail fast | Đóng channel thì hoàn tất request bằng lỗi; caller quyết định thử lại | Mặc định an toàn, nghiệp vụ tự quyết định |
| Retry request idempotent | Gửi lại request có idempotency key ổn định; server lưu kết quả theo key | Server hỗ trợ deduplication |
| Queue có giới hạn | Giữ request mới trong hàng đợi bounded khi mất kết nối; gửi khi channel sẵn sàng | Có thể chấp nhận chờ và có deadline rõ ràng |

Nếu cần retry qua reconnect, hãy dùng idempotency key ở cấp nghiệp vụ và yêu cầu server lưu dấu đã xử lý trong một khoảng thời gian đủ dài. Request ID chỉ dùng để ghép response trong một luồng giao tiếp; nó không tự tạo ra bảo đảm exactly-once.

Với queue, cần giới hạn cả số phần tử, tổng dung lượng byte và thời gian sống của request. Khi client dừng, queue đầy hoặc deadline hết hạn, phải hoàn tất future tương ứng bằng lỗi và giải phóng payload. Không đưa request vào một queue vô hạn để che giấu tình trạng server chậm.

## 6. Backpressure và giới hạn tài nguyên

Heartbeat và reconnect giữ kết nối sống, nhưng không ngăn client gửi nhiều dữ liệu hơn khả năng xử lý của peer. Cần phối hợp backpressure ở cả tầng Netty và tầng ứng dụng.

- Cấu hình `WriteBufferWaterMark(low, high)` để xác định ngưỡng buffer ghi. Khi lượng dữ liệu outbound vượt high watermark, `channel.isWritable()` chuyển thành `false`; khi giảm xuống dưới low watermark, channel có thể writable trở lại.
- Khi channel không writable, tạm dừng producer hoặc từ chối request mới theo chính sách đã định. Nếu xếp hàng, dùng queue có giới hạn.
- Giới hạn số pending request bằng semaphore hoặc bộ đếm nguyên tử; giới hạn thêm kích thước frame và payload.
- Theo dõi `channelWritabilityChanged` để tiếp tục drain queue khi channel writable trở lại.
- Không block EventLoop bằng `Future.get()`, `CompletableFuture.join()`, I/O đồng bộ, `Thread.sleep()` hoặc xử lý CPU nặng. Chuyển công việc blocking sang executor chuyên dụng và quay lại EventLoop khi cần ghi response.

Ví dụ handler quan sát thay đổi khả năng ghi:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    if (!ctx.channel().isWritable()) {
        // Tạm dừng producer hoặc ngừng drain hàng đợi.
    } else {
        // Có thể tiếp tục gửi các phần tử đang chờ trong bounded queue.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

Không nên dùng `isWritable()` như một khóa đồng bộ tuyệt đối. Trạng thái có thể thay đổi ngay sau khi kiểm tra. Write future vẫn phải được theo dõi để xử lý lỗi, và hàng đợi ứng dụng vẫn phải có giới hạn độc lập.

## 7. Kiểm thử các đường thành công và lỗi

`EmbeddedChannel` hữu ích để kiểm thử handler mà không cần mở socket thật. Có thể kiểm tra các hành vi sau:

| Thành phần | Kiểm thử | Kết quả mong đợi |
|---|---|---|
| Heartbeat | Gửi inbound `Ping(7)` | Outbound có `Pong(7)` |
| Heartbeat | Gửi `Pong` có sequence đang chờ | Deadline bị hủy, channel tiếp tục hoạt động |
| Heartbeat | Phát `WRITER_IDLE` | Handler gửi Ping |
| Heartbeat | Không có Pong đến hạn | Channel đóng |
| Pending requests | Gửi `ResponseFrame` đúng ID | Future tương ứng hoàn tất thành công |
| Pending requests | Timeout xảy ra trước response | Future hoàn tất bằng `TimeoutException`; entry bị xóa |
| Pending requests | Gửi response sau timeout | Không hoàn tất lại future, không giữ entry |
| Pending requests | Channel inactive | Tất cả future còn lại kết thúc bằng lỗi |
| Reconnect | Connect thất bại liên tiếp | Chỉ có một retry được lên lịch; delay tăng và bị giới hạn |
| Reconnect | Gọi `stop()` khi đang chờ retry | Retry bị hủy hoặc callback đến muộn không tạo kết nối |

Ví dụ kiểm tra Ping/Pong bằng `EmbeddedChannel`:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(new HeartbeatHandler(10));

channel.writeInbound(new Ping(7));

Pong pong = channel.readOutbound();
assertEquals(7L, pong.sequence());

channel.finishAndReleaseAll();
~~~

Đối với timeout và retry, nên tiêm một abstraction cho clock/scheduler hoặc dùng khả năng chạy scheduled task của `EmbeddedChannel` để kiểm thử thời gian có kiểm soát. Tránh viết test phụ thuộc vào `Thread.sleep()` dài vì dễ chậm và không ổn định trên CI.

Ngoài unit test, nên có integration test với một Netty server cục bộ để mô phỏng server đóng socket, không trả Pong, trả response trễ và khởi động lại sau một khoảng thời gian. Kiểm tra rằng client chỉ có một kết nối hoạt động, pending map trở về rỗng sau mỗi đường lỗi và reconnect không chạy sau khi client đã dừng.

## 8. Quan sát vận hành

Ghi log có cấu trúc và metric cho các sự kiện sau:

- Số lần connect thành công/thất bại, số lần reconnect và thời gian chờ retry.
- Thời điểm gửi Ping, nhận Pong, Pong timeout và độ trễ Ping/Pong.
- Số channel đang hoạt động, số channel đang reconnect và thời gian kết nối liên tục.
- Số pending request hiện tại, request timeout, write failure, response không khớp ID và request bị từ chối do đạt giới hạn.
- Trạng thái writable, số byte outbound nếu ứng dụng có theo dõi và số phần tử trong queue.

Không ghi payload nhạy cảm hoặc toàn bộ nội dung request chỉ để chẩn đoán kết nối. Dùng connection ID, request ID đã được kiểm soát, loại message và thời điểm để liên kết log giữa client và server.

## 9. Quy trình triển khai

1. Xác định format Ping/Pong và request ID trong protocol; bảo đảm decoder/encoder xử lý được các message này.
2. Thêm `IdleStateHandler` và `HeartbeatHandler`; kiểm thử Ping/Pong, reader idle và Pong timeout.
3. Thêm `ReconnectController` với một `Bootstrap`, một lần connect tại một thời điểm, backoff, jitter và cơ chế stop.
4. Thêm pending map, timeout cho từng request, giới hạn đồng thời và xử lý response theo request ID.
5. Khi channel inactive, fail pending request của channel cũ; chỉ retry nghiệp vụ khi có idempotency key và chính sách rõ ràng.
6. Thêm write buffer watermark, giới hạn payload/queue và metric để quan sát backpressure.
7. Kiểm thử cả trường hợp server đóng kết nối, mất Pong, response trễ, connect thất bại và client shutdown.

Một triển khai tốt phải bảo đảm mỗi request chỉ hoàn tất một lần, mỗi channel có tối đa một luồng reconnect đang hoạt động, mọi timeout đều được hủy khi không còn cần thiết và EventLoop luôn có thể tiếp tục xử lý I/O. Đây là những điều kiện giúp heartbeat, reconnect và pending request phối hợp ổn định trong một client Netty chạy lâu dài.
