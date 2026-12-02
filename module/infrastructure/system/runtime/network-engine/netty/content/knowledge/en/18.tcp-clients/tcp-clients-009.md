# Tái sử dụng kết nối và thiết kế connection pool

## 1. Vấn đề: tại sao TCP client không nên mở socket cho mọi request?

Hãy hình dung một Java service gọi một TCP backend 2.000 lần mỗi giây. Nếu mỗi request đều làm theo chu trình `connect → gửi → nhận → close`, service phải thường xuyên tạo socket, xử lý TCP handshake, chọn ephemeral port, cấp phát `Channel`/`ChannelPipeline` và giải phóng nhiều tài nguyên.

Với TLS, mỗi kết nối mới còn có thể cần TLS handshake và xác minh peer. Ngay cả khi dùng TLS session resumption, mở lại kết nối vẫn có chi phí và không đồng nghĩa với việc giữ nguyên một TCP connection.

**Connection reuse** có nghĩa là một TCP connection còn sống được dùng cho nhiều lần trao đổi message theo đúng contract của application protocol. **Connection pool** là cơ chế quản lý một tập kết nối, phân phối chúng cho caller và đặt giới hạn tài nguyên, thường qua ba thao tác `acquire → use → release`.

Bài học **“Tái sử dụng kết nối và thiết kế connection pool”** thuộc chương **TCP client** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Mục tiêu của module `RUNTIME_NETWORK_ENGINE_NETTY` là xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, handler pipeline, codec, TCP/UDP, `ByteBuf`/reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop.

Sau khi học, bạn cần có khả năng:

- Phân biệt một Channel TCP persistent với một pool gồm nhiều Channels.
- Phân biệt `Channel` đang active, Channel thực sự usable và connection **đang rảnh**.
- Thiết kế giới hạn `maxConnections`, `maxPendingAcquires`, timeout và hàng đợi công việc.
- Hiểu pool lease chỉ an toàn khi giao thức biết **khi nào exchange hoàn tất**.
- Sử dụng `Bootstrap`, `FixedChannelPool`, `ChannelPoolHandler`, `Future` và listener mà không blocking EventLoop.
- Xử lý stale connection, TLS/auth state, backpressure, retry và shutdown.
- Kiểm thử state isolation bằng `EmbeddedChannel`, kiểm tra pool bằng loopback integration test.

## 2. Một TCP connection không đồng nghĩa một request

### 2.1. TCP là byte stream, không có message boundary

Một `NioSocketChannel` là một kết nối TCP. Nó có thể mang nhiều request/response, nhưng TCP không chỉ ra request nào kết thúc, response nào thuộc request nào hoặc bao giờ có thể tái sử dụng connection.

Ví dụ protocol đơn giản:

```text
Client                                  Server
   |--- TCP connect ---------------------->|
   |<-- TCP established -------------------|
   |--- frame REQUEST#1 ------------------>|
   |<-- frame RESPONSE#1 ------------------|
   |--- frame REQUEST#2 ------------------>|
   |<-- frame RESPONSE#2 ------------------|
   |--- frame REQUEST#3 ------------------>|
   |<-- frame RESPONSE#3 ------------------|
   |--- TCP close ------------------------>|
```

Cả ba giao dịch đi trên **một** Channel. Điều đó chỉ đúng khi protocol và server hỗ trợ nhiều giao dịch liên tiếp trên cùng connection.

Muốn tái sử dụng đúng, hai phía phải thống nhất:

- Framing: length-field, fixed length hoặc delimiter.
- Response completion: một response hoàn chỉnh có nghĩa là kết thúc một request hay còn phần tiếp?
- In-flight concurrency: có cho phép nhiều request chưa nhận response đồng thời?
- Correlation: có request ID để ghép response về caller không?
- Error/close semantics: sau timeout, parse error, authentication failure có còn tái sử dụng được connection không?
- Session semantics: connection có gắn state theo user, tenant, transaction hoặc authentication không?

### 2.2. Channel active không đồng nghĩa reusable

Một Channel có thể `isActive()==true` nhưng chưa sẵn sàng phục vụ exchange mới:

| Trạng thái | `isActive()` có thể là true? | Có thể cấp cho request mới? |
| --- | --- | --- |
| TCP connected, chưa TLS handshake xong | Có | Chưa, nếu ứng dụng yêu cầu TLS. |
| TLS ready, đang làm authentication | Có | Chưa, nếu protocol yêu cầu auth trước business. |
| Đang chờ response của request trước | Có | Chỉ khi protocol hỗ trợ multiplex/concurrent in-flight. |
| Đang giữ transaction/session độc quyền | Có | Không, cho caller khác. |
| Outbound buffer non-writable | Có | Nên giảm/tạm dừng producer, không mặc nhiên usable. |
| Một response đã decode xong, không còn in-flight | Có | Có thể, nếu state đủ sạch. |
| Đã vào draining trước shutdown | Có | Không cấp lease mới. |

`Channel.isWritable()` là tín hiệu outbound backpressure, không phải bằng chứng application exchange đã hoàn tất. `Channel.isActive()` cũng không thay thế health-check ở cấp protocol.

### 2.3. Reuse khác reconnect

- **Reuse:** dùng lại cùng socket/Channel còn usable, không thực hiện TCP handshake mới.
- **Reconnect:** tạo socket/Channel mới sau khi socket cũ chết hoặc bị loại khỏi pool.
- **Retry:** gửi lại một operation; có thể chạy trên connection khác và có rủi ro thực thi trùng.
- **Pool warm-up:** tạo kết nối sẵn trước khi caller yêu cầu; cần giới hạn và điều kiện sẵn sàng.

Reconnect không làm sống lại một Channel đã close; thường phải tạo Channel mới với pipeline mới. Retry không tự an toàn nếu request không idempotent.

## 3. Hai mô hình reuse: tuần tự và multiplex

### 3.1. Single-flight / exclusive lease

Một connection chỉ có **một request in-flight** tại một thời điểm:

```mermaid
sequenceDiagram
    participant A as Caller A
    participant P as ConnectionPool
    participant C as TCP Channel X
    participant S as Server
    A->>P: acquire()
    P-->>A: lease Channel X
    A->>C: REQUEST A
    C->>S: frame A
    S-->>C: frame RESPONSE A
    C-->>A: decoded response
    A->>P: release(Channel X)
    Note over P,C: Chỉ cấp lại khi exchange thực sự kết thúc
```

Đây là mô hình dễ lý giải: pool không cấp cùng Channel cho hai callers đồng thời. Phù hợp với protocol không có request ID, không có out-of-order response hoặc yêu cầu state tuần tự.

**Điểm quan trọng:** `ChannelFuture` từ `writeAndFlush` hoàn tất chỉ cho biết write được Netty/transport xử lý thành công theo contract của nó; **không chứng minh server đã nhận, xử lý hoặc trả response**. Nếu protocol yêu cầu request–response, **không release lease ngay sau write future success**. Hãy release sau khi response hoàn chỉnh hoặc kết thúc exchange theo protocol.

### 3.2. Multiplexing / nhiều request đồng thời

Một Channel mang nhiều in-flight requests. Message thường có request ID hoặc stream ID:

```text
REQUEST id=100  ───────────────>
REQUEST id=101  ───────────────>
               <─────────────── RESPONSE id=101
               <─────────────── RESPONSE id=100
```

Ở đây hai response có thể đến đảo thứ tự nếu protocol cho phép. Client giữ `pendingById` để ghép mỗi response với promise tương ứng. Khi hỗ trợ multiplexing, **mô hình owner của Channel khác với exclusive connection pool**:

- Một Channel có thể đồng thời phục vụ nhiều callers.
- Có giới hạn `maxInFlightPerChannel` và tổng in-flight toàn client.
- Mỗi response cần correlation ID/stream ID.
- Timeout/cancel phải loại đúng request, không release sai Channel.
- Framing, flow control, server push và unsolicited messages cần policy riêng.

Không áp dụng máy móc exclusive `FixedChannelPool` để suy ra multiplexing. Ví dụ HTTP/2 có stream multiplexing trong protocol; pool thiết kế theo số connections và streams khác mô hình một request/connection của HTTP/1.1 không pipelining.

### 3.3. Pipelining không đồng nghĩa multiplexing

Một protocol có thể cho gửi request A, B liên tiếp trước khi nhận response, nhưng bắt buộc trả response theo đúng thứ tự. Đó là pipelining có ràng buộc thứ tự, không phải multiplexing out-of-order. Nếu request B nhanh nhưng response A chậm, B có thể gặp **head-of-line blocking** tại tầng application.

Khi chọn mô hình, dựa vào protocol spec và server behavior, không dựa vào việc Netty có thể gọi `writeAndFlush` nhiều lần.

## 4. Pool hoạt động như một bộ quản lý lease

### 4.1. Một vòng đời cơ bản

```mermaid
flowchart TD
    A["Caller xin connection"] --> B{"Có idle Channel healthy?"}
    B -->|Có| C["Acquire lease"]
    B -->|Không| D{"Connections dưới max?"}
    D -->|Có| E["Connect + TLS/auth readiness"]
    E -->|Thành công| C
    E -->|Thất bại| F["Fail request / retry có policy"]
    D -->|Không| G{"Pending acquires còn quota?"}
    G -->|Có| H["Queue acquire có timeout"]
    H --> B
    G -->|Không| I["Reject overload sớm"]
    C --> J["Gửi request, chờ exchange hoàn tất"]
    J --> K{"Channel còn usable?"}
    K -->|Có| L["Release vào idle pool"]
    K -->|Không| M["Close và loại Channel"]
    L --> B
```

Sơ đồ này là logic tổng quát. Một implementation thực có thể chọn strategy khác về số connections, thứ tự waiter và health checking. Không nên có một vòng polling bận khi không có connection: dùng `Future` và callbacks.

### 4.2. Phân biệt acquire, release và close

| Thao tác | Ý nghĩa | Lỗi phổ biến |
| --- | --- | --- |
| `acquire()` | Xin quyền dùng Channel từ pool. | Xin vô hạn, không có acquire timeout. |
| `release(ch)` | Trả quyền sử dụng sau khi exchange sạch. | Release ngay sau write, response sau đó bị giao nhầm caller. |
| `ch.close()` | Đóng socket/Channel. | Nhầm close với release về pool. |
| `pool.close()` | Ngừng dùng pool, dọn connections theo API. | Đóng khi còn in-flight mà không có drain policy. |
| Reconnect | Tạo Channel mới thay Channel chết. | Cố tái dùng Channel đã close. |

Caller không được tự chọn một Channel bất kỳ từ pool và dùng mà không acquire. Channel đã release không còn thuộc ownership của caller cũ; mọi async callback muộn cần bảo vệ khỏi viết vào lease đã cấp cho người khác.

### 4.3. Tài nguyên mà pool cần quản lý

Mỗi TCP Channel có thể sử dụng:

- Socket/file descriptor và kernel buffers.
- Heap/native buffers, `ByteBuf` allocator state.
- `ChannelPipeline` với decoder cumulation.
- TLS handshake/session state và crypto buffers.
- Timers, idle handlers, application session.
- Pending writes/responses và request deadlines.
- Connection-specific metrics và references từ listener.

Vì thế `maxConnections` là giới hạn tài nguyên thực, không chỉ là tối ưu throughput. `maxPendingAcquires` cũng quan trọng vì mỗi waiter có thể giữ request payload, callback và object promise.

## 5. Single persistent Channel: bước đơn giản trước khi thêm pool

### 5.1. Client Bootstrap tạo một Channel

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;

import java.net.InetSocketAddress;

public final class PersistentTcpClient {
    private final EventLoopGroup group = new NioEventLoopGroup(1);

    public ChannelFuture connect(String host, int port) {
        Bootstrap bootstrap = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.TCP_NODELAY, true)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    // Framing + message decoder + encoder + client handler.
                    ch.pipeline().addLast(new ClientProtocolHandler());
                }
            });

        return bootstrap.connect(new InetSocketAddress(host, port));
    }

    public void close() {
        group.shutdownGracefully();
    }
}
```

`ClientProtocolHandler` là handler ứng dụng do bạn tự viết. Ví dụ nêu rõ cơ chế connect bất đồng bộ và tái sử dụng Channel; trong hệ thống thực, hãy thêm framing/TLS/heartbeat và xử lý close/reconnect.

`connect()` trả `ChannelFuture` ngay. Sử dụng listener:

```java
ChannelFuture connecting = client.connect("127.0.0.1", 9000);
connecting.addListener((ChannelFuture f) -> {
    if (!f.isSuccess()) {
        onConnectFailed(f.cause());
        return;
    }

    Channel channel = f.channel();
    // Giữ Channel trong owner có lifecycle rõ ràng.
    // Chỉ gửi business request sau TLS/auth readiness nếu có.
});
```

`onConnectFailed` là hàm xử lý lỗi của ứng dụng. Không gọi `sync()`, `await()` hay `Future.get()` bên trong EventLoop để chờ kết nối.

### 5.2. Khi một connection duy nhất là đủ

Một Channel long-lived có thể là lựa chọn hợp lý nếu:

- Chỉ có một luồng giao dịch tuần tự.
- Throughput thấp và backend giữ kết nối ổn định.
- Protocol/session yêu cầu một connection chuyên dụng.
- Ứng dụng có một writer điều phối và một decoder với request correlation rõ.

Nhưng một Channel đơn lẻ có thể trở thành bottleneck khi có nhiều request in-flight bị serialize, client/peer đọc chậm, connection bị head-of-line blocking hoặc một lỗi socket làm gián đoạn mọi request.

**Pool không phải nâng cấp bắt buộc.** Trước khi tạo pool, đo độ trễ request, thời gian handshake, saturation và throughput của một Channel.

## 6. Các tham số quyết định cấu hình pool

| Tham số | Mục đích | Hậu quả khi cấu hình sai |
| --- | --- | --- |
| `maxConnections` | Giới hạn số Channel đồng thời mở tới một origin/pool key. | Quá ít: chờ lease; quá nhiều: FD, TLS, memory, backend load. |
| `minIdle`/warm connections | Giữ một số connection sẵn sàng nếu implementation hỗ trợ. | Quá lớn gây idle resource footprint; quá nhỏ tăng cold latency. |
| `maxPendingAcquires` | Giới hạn số caller đợi connection. | Unbounded queue gây memory exhaustion. |
| `acquireTimeout` | Giới hạn thời gian xếp hàng xin lease. | Thiếu timeout gây latency không giới hạn. |
| `connectTimeout` | Giới hạn TCP connect. | Không đồng nghĩa TLS/auth/request timeout. |
| `handshakeTimeout` | Giới hạn TLS handshake. | Handshake treo giữ connection slot. |
| `requestDeadline` | Thời gian từ đầu request đến kết quả cuối. | Phải bao phủ queue, connect, handshake, write, response. |
| `maxIdleTime` | Thời gian idle tối đa trước eviction nếu tự cài. | Idle socket stale có thể được cấp lại. |
| `maxConnectionLifetime` | Tuổi thọ tối đa nếu policy yêu cầu. | Cần drain, không đóng giữa exchange. |
| Health check | Xác minh Channel usable khi acquire/release. | `isActive()` không phát hiện mọi half-open TCP socket. |
| `maxInFlightPerChannel` | Số request đồng thời trên Channel nếu protocol multiplex. | Không giới hạn làm backlog/direct memory tăng. |

Không phải mọi tham số trên là constructor option của `FixedChannelPool`. Một số cần thêm logic trong client manager: idle eviction, TLS readiness, max lifetime, request deadline và multiplex scheduler.

### 6.1. Pool key không được dùng chung tùy tiện

Một pool thường được gắn với **đúng endpoint và context kết nối**:

- Host/IP, port, transport/proxy route.
- TLS server name (SNI), expected hostname, ALPN và trust/auth policy.
- Client certificate/identity, tenant hoặc authorization scope nếu connection có state đó.
- Protocol version/codec profile và compression setting.
- Các connection-scoped credentials/session nếu protocol yêu cầu.

Không dùng chung Channel đã xác thực dưới identity của tenant A cho tenant B chỉ vì cả hai cùng host:port. Nếu transport protocol không gắn identity vào connection, vẫn phải chứng minh mọi request có isolation phù hợp trước khi reuse xuyên tenant.

### 6.2. Một pool cho một origin hay một pool toàn hệ thống?

Pool riêng theo origin dễ đặt connection cap và tránh một backend chậm chiếm toàn tài nguyên. Tuy nhiên nếu số origin/tenant rất lớn, một pool cho mỗi key cũng có thể gây **pool explosion**: hàng nghìn pools × vài idle connections = rất nhiều sockets/FD/threads/timers.

Cần quản lý vòng đời pool theo key: bounded cache, idle eviction, close pool không còn dùng và tổng quota toàn process.

## 7. Netty FixedChannelPool và ChannelPoolHandler

### 7.1. Các API cơ bản

Netty 4.1.x cung cấp các abstraction tiêu biểu:

- `SimpleChannelPool`: quản lý tái sử dụng Channels, không phải API đảm bảo hard cap kết nối cố định.
- `FixedChannelPool`: mở rộng `SimpleChannelPool` với giới hạn connections và quản lý pending acquires.
- `ChannelPoolHandler`: callback khi Channel được tạo, acquire, release.
- `Future<Channel>` từ `acquire()`; `Future<Void>` từ `release(channel)`.
- `ChannelHealthChecker` để đánh giá sức khỏe Channel theo policy.

Pool **không tự viết decoder, không ghép request ID, không bảo đảm retry idempotent**. Đây là cơ chế cung cấp/reclaim connection, không phải RPC client hoàn chỉnh.

### 7.2. Khởi tạo pool tối giản

Ví dụ protocol minh họa: mỗi request là `[4-byte unsigned length][payload]` và mỗi response cũng vậy, big-endian; payload response tối đa 64 KiB. Backend trả **đúng một response trên mỗi request**, không có server push hoặc pipelining. Một Channel chỉ mang **một request in-flight** khi đang leased.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.channel.pool.ChannelPoolHandler;
import io.netty.channel.pool.ChannelHealthChecker;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.net.InetSocketAddress;

final class PooledClientFactory {
    static final int MAX_PAYLOAD = 64 * 1024;

    static FixedChannelPool create(
            EventLoopGroup group, String host, int port) {
        Bootstrap bootstrap = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .remoteAddress(new InetSocketAddress(host, port))
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
            .option(ChannelOption.TCP_NODELAY, true);

        ChannelPoolHandler initializer = new ChannelPoolHandler() {
            @Override
            public void channelCreated(Channel ch) {
                ch.pipeline().addLast("frameDecoder",
                    new LengthFieldBasedFrameDecoder(
                        MAX_PAYLOAD + 4, 0, 4, 0, 4));
                ch.pipeline().addLast("lengthPrepender",
                    new LengthFieldPrepender(4));
                ch.pipeline().addLast("singleFlight",
                    new SingleFlightHandler());
            }

            @Override
            public void channelAcquired(Channel ch) {
                // Ghi metrics/gắn lease metadata nếu cần.
            }

            @Override
            public void channelReleased(Channel ch) {
                // Ghi metrics; không tự release ByteBuf thuộc request.
            }
        };

        return new FixedChannelPool(
            bootstrap, initializer,
            ChannelHealthChecker.ACTIVE,
            FixedChannelPool.AcquireTimeoutAction.FAIL,
            500L, // Chờ acquire tối đa 500 ms.
            8,    // Tối đa 8 connections.
            64    // Tối đa 64 pending acquires.
        );
    }
}
```

`SingleFlightHandler` là handler per-Channel sẽ được định nghĩa ở mục tiếp. Trong ví dụ này:

- Frame decoder strip 4 byte length, nên handler nhận payload response thuần.
- `MAX_PAYLOAD + 4` là giới hạn cả header + payload đối với decoder.
- Outbound `LengthFieldPrepender` chạy từ `SingleFlightHandler` về HEAD khi handler viết `ByteBuf`.
- `channelCreated` tạo handler mới khi pool tạo một Channel mới.
- Các số 8, 64 và 500 ms lần lượt là max connections, max pending acquires và acquire timeout minh họa; điều chỉnh bằng tải, SLA và giới hạn backend.
- Mỗi Channel có pipeline/decoder state riêng; không chia sẻ `SingleFlightHandler` giữa Channels.

`FixedChannelPool(bootstrap, handler, maxConnections)` là overload đơn giản dùng các default policy của Netty. Ví dụ trên dùng overload có explicit health checker, hành vi `AcquireTimeoutAction.FAIL`, timeout và giới hạn pending acquires (API thường có trong Netty 4.1.x; xác minh version thực tế). Health-check `ACTIVE` chỉ kiểm tra trạng thái Channel, không chứng minh TLS/auth readiness hoặc không còn response cũ. Production còn cần global request quotas ngoài pool.

### 7.3. Connection pool không phải một Map chứa Channel

Một `Map<Host, Channel>` không thể thay thế pool an toàn nếu có concurrent callers: phải quản lý Channel busy/idle, waiter, health, lifecycle, timeout, failure, cleanup và ownership. Pool là một **state machine** cho lease, không chỉ là collection.

## 8. Ví dụ: request–response một lượt trên một leased Channel

Trong ví dụ này, backend nhận `[4-byte length][payload]` và gửi **đúng một** response frame cho mỗi request. Pool chỉ cho một caller sở hữu một Channel trong mỗi lease. Protocol không có server push hay multiplexing.

### 8.1. Handler giữ một pending response cho mỗi Channel

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Promise;
import java.nio.channels.ClosedChannelException;

public final class SingleFlightHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private ChannelHandlerContext context;
    private Promise<byte[]> pending;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        context = ctx;
    }

    // Gọi trên EventLoop của Channel đã acquire.
    public void send(byte[] request, Promise<byte[]> response) {
        if (!context.executor().inEventLoop()) {
            throw new IllegalStateException("Wrong EventLoop");
        }
        if (pending != null) {
            response.tryFailure(new IllegalStateException(
                "Another request is in flight"));
            return;
        }
        if (!context.channel().isActive()) {
            response.tryFailure(new ClosedChannelException());
            return;
        }

        pending = response;
        ByteBuf outbound = Unpooled.wrappedBuffer(request.clone());
        context.writeAndFlush(outbound).addListener(
            (ChannelFutureListener) written -> {
                if (!written.isSuccess() && pending == response) {
                    abort(written.cause());
                }
            });
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {
        Promise<byte[]> result = pending;
        if (result == null) {
            ctx.close(); // Protocol ví dụ cấm unsolicited response.
            return;
        }
        byte[] payload = new byte[frame.readableBytes()];
        frame.getBytes(frame.readerIndex(), payload);
        pending = null;
        result.trySuccess(payload);
        // SimpleChannelInboundHandler auto-release frame.
    }

    public void abort(Throwable cause) {
        Promise<byte[]> result = pending;
        pending = null;
        // Đóng xong rồi mới fail promise để listener release
        // không cấp lại một socket vẫn còn active.
        context.close().addListener((ChannelFutureListener) closed -> {
            if (result != null) {
                result.tryFailure(cause);
            }
        });
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        Promise<byte[]> result = pending;
        pending = null;
        if (result != null) {
            result.tryFailure(new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        abort(cause);
    }
}
```

Các đặc tính cần hiểu:

- `pending` là field **riêng mỗi Channel**, nên handler không được `@Sharable`.
- `send()`, response callback và timeout/abort đều chạy trên EventLoop của Channel.
- Request `byte[]` được clone trước khi write; response được copy trước khi input `ByteBuf` auto-release.
- `writeAndFlush` chuyển ownership outbound `ByteBuf` cho pipeline. Không tự release buffer đó ngay sau write.
- Write failure, timeout, unsolicited response và closed Channel đều cần một failure policy.
- Khi `abort` đóng connection, request còn in-flight không được chuyển sang caller khác.

### 8.2. Client wrapper acquire → send → response → release

```java
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import java.nio.channels.ClosedChannelException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PooledRequestClient implements AutoCloseable {
    private final EventLoopGroup group = new NioEventLoopGroup();
    private final FixedChannelPool pool;

    public PooledRequestClient(String host, int port) {
        pool = PooledClientFactory.create(group, host, port);
    }

    public Future<byte[]> request(byte[] requestBytes) {
        Promise<byte[]> caller = group.next().newPromise();
        if (requestBytes == null
                || requestBytes.length > PooledClientFactory.MAX_PAYLOAD) {
            caller.tryFailure(new IllegalArgumentException("Invalid request"));
            return caller;
        }

        byte[] snapshot = requestBytes.clone();
        pool.acquire().addListener(acquired -> {
            if (!acquired.isSuccess()) {
                caller.tryFailure(acquired.cause());
                return;
            }

            Channel ch = (Channel) acquired.getNow();
            try {
                ch.eventLoop().execute(
                    () -> startOnChannel(ch, snapshot, caller));
            } catch (RejectedExecutionException stopping) {
                ch.close();
                pool.release(ch);
                caller.tryFailure(stopping);
            }
        });
        return caller;
    }

    private void startOnChannel(
            Channel ch, byte[] request, Promise<byte[]> caller) {
        SingleFlightHandler handler =
            ch.pipeline().get(SingleFlightHandler.class);

        if (!ch.isActive() || handler == null) {
            ch.close();
            pool.release(ch).addListener(ignored ->
                caller.tryFailure(new ClosedChannelException()));
            return;
        }

        Promise<byte[]> response = ch.eventLoop().newPromise();
        io.netty.util.concurrent.ScheduledFuture<?> timeout =
            ch.eventLoop().schedule(
                () -> handler.abort(new TimeoutException(
                    "Response deadline exceeded")),
                3, TimeUnit.SECONDS);

        // Promise chỉ xong khi response frame đến hoặc thất bại.
        response.addListener(done -> {
            timeout.cancel(false);
            if (!done.isSuccess()) {
                ch.close();
            }

            pool.release(ch).addListener(released -> {
                if (!done.isSuccess()) {
                    caller.tryFailure(done.cause());
                } else if (!released.isSuccess()) {
                    caller.tryFailure(released.cause());
                } else {
                    caller.trySuccess((byte[]) done.getNow());
                }
            });
        });

        handler.send(request, response);
    }

    @Override
    public void close() {
        // Trước khi close cần ngừng nhận request mới và drain/abort
        // các request in-flight theo chính sách shutdown.
        pool.close();
        group.shutdownGracefully();
    }
}
```

Đường xử lý là `acquire → send → response → release` và hoàn toàn bất đồng bộ. `response` chỉ thành công khi decoder đã nhận **trọn response frame**, không phải khi TCP write hoàn thành.

**Giới hạn của ví dụ:** timeout 3 giây chỉ bắt đầu sau acquire; chưa bao gồm queue/connect/TLS/auth, cancel propagation, graceful shutdown race, server push, request ID hay retry. Trong sản phẩm thực, áp dụng absolute deadline từ khi caller bắt đầu, chặn request mới sau close, thêm quota chờ và xử lý mọi branch khi EventLoop/pool đang shutdown. Với Channel đã close do lỗi, vẫn release lease cho pool xử lý loại bỏ theo API; không có nghĩa Channel đó sẽ được tái sử dụng.

### 8.3. Sai lầm: release ngay sau write future success

**Sai đối với request–response không multiplex:**

```java
Channel ch = acquiredChannel;
ch.writeAndFlush(requestBuffer).addListener(written -> {
    pool.release(ch); // Sai: chưa chắc đã có full response.
});
```

Nếu pool cấp lại Channel cho caller B trước khi response A tới, handler không có request ID có thể gửi response A sang B. Đây là **lỗi tính đúng đắn**, không chỉ lỗi hiệu năng.

**Đúng:** ownership của lease kết thúc sau khi nhận response đầy đủ hoặc operation thất bại kèm state connection được xử lý an toàn (đóng nếu mơ hồ).

### 8.4. Hành vi nếu handler receive response trễ

Trong single-flight, timeout sau khi request gửi đi khiến trạng thái Channel không chắc chắn. Không được release Channel đang chờ response muộn cho request kế tiếp. Đóng Channel, fail promise và tạo Channel mới ở acquire sau là cách đơn giản hơn việc cố resynchronize một giao thức không có request ID.

Nếu protocol có response chunks hoặc streaming response, phải đặt `isExchangeComplete` theo end marker/frame count của protocol; nhận một chunk đầu tiên không đủ điều kiện release.

## 9. Timeout, cancellation, stale connections và retry

### 9.1. Deadline tổng thể thay vì timeout rời rạc

```mermaid
flowchart LR
    A["Caller starts"] --> B["Pending acquire"]
    B --> C["Connect / TLS / auth"]
    C --> D["Send request"]
    D --> E["Await full response"]
    E --> F["Release lease"]
    B -. "Acquire timeout" .-> X["Fail"]
    C -. "Connect/handshake timeout" .-> X
    E -. "Response timeout" .-> X
```

Một deadline tổng phải tính toàn bộ thời gian:

\[
T_{\text{total}} = T_{\text{queue}} + T_{\text{connect}} +
T_{\text{TLS/auth}} + T_{\text{response}} + T_{\text{overhead}}
\]

Với connection reuse đã ready, một operation có thể không mất thêm thời gian connect/TLS. Tuy nhiên, nếu SLA chỉ 2 giây, không được chờ acquire 2 giây rồi chờ response thêm 2 giây. Mỗi stage nên dùng **remaining deadline**, không bắt đầu ngân sách mới vô hạn.

### 9.2. Cancellation trước acquire

Nếu caller cancel khi `pool.acquire()` chưa thành công:

1. Đánh dấu operation đã hủy theo contract caller.
2. Nếu có hỗ trợ hủy pending acquire, dùng đúng API và hiểu race semantics.
3. Nếu callback acquire vẫn thành công sau khi caller cancel, **không gửi request** và release Channel ngay.
4. Loại references/queued payload sau khi hoàn tất, ghi metrics cho acquire canceled.

Không giả định `Future.cancel()` tự rollback TCP connect/write hoặc tự giải quyết mọi race với pool. Wrapper trong mục 8 chưa triển khai đầy đủ cancellation này; đó là hạng mục bắt buộc nếu caller được phép hủy.

### 9.3. Cancellation sau khi request đã gửi

Nếu một request đã gửi nhưng chưa nhận response, một protocol single-flight không có cancel command/request ID không biết response cũ có đến trễ không. **Đóng Channel** thường an toàn hơn release vào pool.

Với multiplexing có request/stream ID, có thể gửi cancel frame hoặc đánh dấu request bị hủy và bỏ qua response muộn, nhưng protocol phải xác định correlation, thứ tự response, cleanup và deadline. Các canceled IDs không được tích lũy vô hạn.

### 9.4. Retry không bảo đảm không có side effect

Một lỗi `Connection reset`, `writeAndFlush` failure hoặc client response timeout có thể xảy ra **sau khi server đã nhận và thực thi request**. Không thể suy ra operation chưa commit chỉ vì client không nhận response.

| Operation | Retry tự động? | Điều kiện |
| --- | --- | --- |
| Read-only idempotent | Có thể | Deadline/retry budget còn. |
| Update theo expected version | Có thể | Có conditional update tránh thay đổi trùng. |
| Tạo order/payment | Không mặc định | Idempotency key, server dedup/result lookup. |
| Streaming/transaction nhiều bước | Cần state machine riêng | Phân biệt commit/rollback/unknown outcome. |
| Authentication failure | Không retry vô hạn | Kiểm tra policy/credential. |

Dùng exponential backoff với jitter, giới hạn retry count và total timeout. Nếu mọi caller đồng loạt reconnect/retry sau outage, pool có thể biến thành nguồn **retry storm**.

### 9.5. Half-open TCP và stale Channel

`Channel.isActive()==true` không chứng minh peer còn alive. Khi mạng đứt một phía, OS có thể chưa phát hiện cho tới lần I/O sau. Heartbeat, idle timeout và health-check giúp giảm khả năng dùng stale connection nhưng không loại trừ hết race.

`SO_KEEPALIVE` hoạt động ở TCP layer; timeout mặc định OS có thể dài hơn application SLA. Application heartbeat cần timeout, rate limit, không chạy blocking và không làm nhiễu giao thức (đặc biệt với single-flight không có control channel riêng).

## 10. TLS, authentication và pool isolation

### 10.1. SslContext dùng chung, SslHandler riêng cho mỗi Channel

Trong Netty, `SslContext` có thể được chia sẻ theo contract của nó, nhưng một `SslHandler` phải thuộc **một Channel**:

```java
p.addFirst("tls", sslContext.newHandler(
    ch.alloc(), expectedHost, expectedPort));
```

Với client TLS, cấu hình SNI, trust policy và hostname verification phù hợp với JDK/provider; chỉ tạo `SslHandler` không tự chứng minh certificate/hostname đã được kiểm tra đúng. Cần đợi `handshakeFuture()` hoàn tất thành công và application authentication ready trước khi gửi business request, nếu protocol yêu cầu.

`FixedChannelPool` quản lý kết nối, không tự giải quyết toàn bộ TLS/auth readiness. Một số application có thể cài pending readiness promise riêng và chỉ cho request bắt đầu khi nó thành công.

### 10.2. Không trộn session của các tenant

Nếu protocol có lệnh LOGIN trên TCP socket, server có thể giữ session identity cho **toàn connection**. Đưa Channel của tenant A cho B có thể làm request B chạy với quyền A. Đây là lỗi bảo mật, dù TCP connection vẫn khỏe.

Các hướng đúng:

- Pool key chứa tenant/credential scope nếu authentication là connection-scoped.
- Dùng connection chuyên dụng per identity.
- Dùng per-request authentication nếu giao thức hỗ trợ và được chứng minh không giữ state chéo.
- Nếu reuse cross-identity được phép, reset session bằng **protocol-level operation** và chờ ACK trước release.

Xóa Java attribute trên Channel không tự xóa state LOGIN đã lưu phía server. Một Channel chỉ reusable nếu security context và protocol state đều đúng.

### 10.3. Endpoint/route và DNS changes

Một TCP Channel đã connected tới host/port/route cụ thể. Đổi `Bootstrap.remoteAddress` không chuyển Channel đang mở sang backend khác. Pool key nên phản ánh endpoint, proxy route, TLS server identity, ALPN, client certificate, codec/protocol version và những connection-scoped credentials.

Nếu DNS thay IP, connection cũ có thể tiếp tục tồn tại tới backend cũ. Cần policy draining, connection maximum lifetime hoặc rotation theo discovery event. Không đóng connection giữa exchange.

### 10.4. Pool explosion khi số origin lớn

Một pool cho từng tenant/host là dễ cô lập, nhưng hàng nghìn pools với vài idle connections mỗi pool có thể vượt file descriptor/native memory. Dùng bounded pool cache, idle eviction, max total connections, per-origin quotas và lifecycle cleanup. `maxConnections` theo mỗi pool không tự khống chế tổng của 1.000 pools.

## 11. Kích thước pool và throughput

### 11.1. Little's Law làm ước lượng ban đầu

Với single-flight và tải tương đối ổn định:

\[
L \approx \lambda W
\]

- `L`: số operations đang giữ lease trung bình.
- `λ`: request completions/s.
- `W`: thời gian trung bình mỗi operation chiếm Channel (s).

Ví dụ giả định: 400 requests/s, mỗi request giữ lease 40 ms:

\[
400 \times 0.040 = 16\ \text{leased Channels trung bình}
\]

Điều đó **không** chứng minh `maxConnections=16` đủ cho burst, variance, p99 hay backend throttling. Cần đo số Channel busy, acquire wait, p95/p99 và rejection rate trong workload thật.

### 11.2. Tính toán minh họa

| Workload giả định | Throughput | Lease duration | Busy Channels trung bình |
| --- | ---: | ---: | ---: |
| Nhẹ | 100 req/s | 20 ms | 2 |
| Trung bình | 400 req/s | 40 ms | 16 |
| Downstream chậm | 400 req/s | 250 ms | 100 |
| Đỉnh tải | 1.200 req/s | 80 ms | 96 |

Ở dòng downstream chậm, nếu pool chỉ có 16 connections, queue acquire sẽ lớn lên hoặc requests bị reject, thay vì đạt 400 req/s như kỳ vọng. Không tăng pool size mù quáng để che downstream bottleneck.

### 11.3. Memory budget và connection cap

Mỗi Channel có thể tiêu tốn:

- Socket/file descriptor và kernel buffers.
- Handler, decoder cumulation và outbound pending buffers.
- TLS native/direct memory và handshake objects.
- Timers, session state, request references và caches.

Pool `maxConnections` là một resource cap thực nhưng **không phải giới hạn memory tổng thể**. Cần theo dõi heap, direct allocator, RSS/cgroup, file descriptors, active/idle Channels, pending waiters và in-flight payloads.

### 11.4. Exclusive lease khác multiplex cap

Với single-flight: request concurrency xấp xỉ số Channels đang leased. Với multiplexing: một Channel có thể mang nhiều requests, nên cần thêm `maxInFlightPerChannel` và `maxGlobalInFlight`. Không coi pool size là request rate limit hoặc hard memory cap.

### 11.5. Fairness theo tenant và backend

Một caller có lưu lượng rất cao có thể chiếm hết pending slots. Có thể áp dụng quota theo tenant, priority queues hoặc riêng pools cho classes khác SLA. Tuy nhiên priority có thể gây starvation; cần chính sách fairness và deadline. Theo dõi saturations theo backend, pool key và tenant thay vì chỉ nhìn tổng hệ thống.

## 12. Backpressure ở nhiều tầng

### 12.1. Pool pending queue và outbound queue không giống nhau

```mermaid
flowchart LR
    A["Operations"] --> B["Admission control"]
    B --> C["Pending acquire"]
    C --> D["Leased Channels"]
    D --> E["App in-flight"]
    E --> F["Netty outbound buffer"]
    F --> G["TCP peer"]
    B -. "Reject overload" .-> X["Fast failure"]
    C -. "Timeout" .-> Y["Fail waiting caller"]
    F -. "Non-writable" .-> Z["Pause producer"]
```

Pool không ngăn caller tạo vô hạn request objects **trước** acquire. Ngoài giới hạn pending của pool cần quota ở tầng application; mỗi waiter có thể giữ `byte[]`, callback và user metadata.

### 12.2. WriteBufferWaterMark

Nếu peer đọc chậm, `channel.isWritable()` có thể chuyển false khi pending outbound bytes vượt watermarks. Nhưng writable **không có nghĩa** connection đã trả lời request trước; non-writable cũng không trực tiếp nói pool hết idle Channel.

Phải giảm tốc producer qua `channelWritabilityChanged()` và `isWritable()`, dùng bounded queue, per-channel bytes budget. Watermark là tín hiệu chứ không chặn tất cả writes.

### 12.3. Không chặn EventLoop để acquire

**Sai:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    Channel leased = pool.acquire().syncUninterruptibly().getNow();
    // Blocking EventLoop, làm cả các Channel khác bị chậm.
}
```

**Đúng:** gọi `pool.acquire().addListener(...)` và xử lý phần còn lại bất đồng bộ. Không dùng `Thread.sleep()`, busy-wait hoặc `Future.get()` trong handler chờ connection được trả về.

### 12.4. ByteBuf ownership qua async boundaries

Nếu caller lấy request từ `SimpleChannelInboundHandler<ByteBuf>` rồi chuyển sang pool, input có thể được auto-release ngay sau callback. Phải copy hoặc retain trước khi callback kết thúc.

```java
byte[] snapshot = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), snapshot);

pooledClient.request(snapshot).addListener(result -> {
    // snapshot độc lập với ByteBuf inbound.
});
```

Nếu retain ByteBuf để tránh copy, mọi đường timeout, canceled acquire, write failure, close và shutdown phải có release cân bằng. Khi nhiều operations đang chờ acquire, các retained buffers này có thể chiếm trực tiếp nhiều direct memory.

## 13. Health check, idle eviction và connection lifecycle

### 13.1. Health checker không phải lệnh PING không giới hạn

Một `ChannelHealthChecker` có thể đánh giá Channel dựa trên `isActive()` hoặc logic application. Nếu health-check gửi PING cần phối hợp với single-flight handler, timeout và pending requests; không vừa chạy PING vừa giao Channel cho caller khác trên protocol không multiplex.

Health check khi acquire/release giúp tránh tái sử dụng Channel đã biết hỏng; nhưng có race giữa lúc check pass và request thật. Luôn xử lý read/write failure và response timeout.

### 13.2. Idle timeout và max lifetime

- `maxIdleTime`: đóng connections đã idle quá lâu nếu implementation/policy hỗ trợ.
- `maxLifetime`: luân phiên connections sau một độ tuổi hoặc thay đổi DNS/cert.
- `minIdle`: giữ connections warm nếu cần, nhưng tốn file descriptors và TLS state.
- `server idle close`: server có thể đóng khi client chưa biết; client phải detect/reconnect.

Đừng đóng Channel đang leased giữa transaction chỉ vì đạt max lifetime. Đánh dấu draining; đợi release hoặc deadline rồi close.

### 13.3. Trạng thái pool cần được đo

Một state machine thực tế có thể gồm:

```text
CREATING → CONNECTING → TLS_READY → IDLE → LEASED
                           ↑          ↓        |
                           |          └────────┘
                           |              release
                           |
                          (new connection)
Any state → CLOSING → CLOSED
```

Cần phân biệt idle và leased; không cấp connection ở CLOSING. Một `Channel` không còn active phải đóng/loại, thay bằng Channel khác khi có quota và demand.

### 13.4. Graceful shutdown

Trình tự thường dùng:

1. Đặt client manager vào `DRAINING`, từ chối operations mới.
2. Hủy/hoàn tất pending acquires theo deadline.
3. Chờ in-flight responses trong bounded grace period.
4. Sau deadline, fail operations còn lại và đóng Channels để tránh response lạc.
5. `pool.close()`, cleanup timers/metrics and listeners.
6. `EventLoopGroup.shutdownGracefully()` sau khi I/O callbacks không còn cần chạy.
7. Quan sát futures và giải phóng application executors.

Không gọi blocking wait trên EventLoop. Một method `close()` chỉ gọi `pool.close()` và `group.shutdownGracefully()` là **tối giản**, không thay thế protocol drain.

## 14. Observability: đo pool và từng operation

### 14.1. Các số liệu nền tảng

| Metric | Ý nghĩa | Khi nào đáng lo? |
| --- | --- | --- |
| Active/open connections | Số TCP Channels đang mở. | Tiệm cận FD/backend cap trong thời gian dài. |
| Leased/busy connections | Số Channel đang được caller sở hữu. | Gần `maxConnections`, queue tăng. |
| Idle/available connections | Channels được pool giữ để reuse. | Cao kéo dài, tài nguyên idle lãng phí. |
| Pending acquires | Callers đang đợi lease. | Tăng liên tục, có nguy cơ queue overload. |
| Acquire wait p50/p95/p99 | Thời gian chờ nhận Channel. | Cao hơn latency budget. |
| New connect/s và connect failures | Tốc độ tạo Channel/khả năng kết nối. | Reconnect storm, DNS/TLS/backend sự cố. |
| TLS handshake p99/failures | Chi phí và lỗi tạo secure connection. | Pool churn, cert/hostname issues. |
| Request latency và timeout | SLA end-to-end sau arrival. | Backend slow, pool saturation. |
| Response protocol errors | Wrong frame/correlation/unsolicited response. | Release quá sớm hoặc protocol mismatch. |
| Channel close reason | Idle, remote close, reset, timeout, draining. | Bất thường theo host/version. |
| Pending outbound bytes / writable | Backpressure theo Channel. | Slow readers/large payload. |
| Direct/heap/RSS/FD counts | Tài nguyên process. | Hết memory hoặc file descriptors. |

`FixedChannelPool` không cung cấp sẵn mọi metric trong bảng theo đúng tên trên. Client manager có thể đo acquisition duration, leased count và pending operations của chính ứng dụng, đồng thời dùng metrics/handlers phù hợp phiên bản. Tránh double-count giữa số Channel leased, request in-flight và pending acquire.

### 14.2. Context và request correlation

Một operation nên có:

- Logical request ID/trace ID.
- Pool key/origin và connection ID (không log secrets).
- Thời gian bắt đầu, acquire wait, connect/TLS nếu tạo mới, response time.
- Attempt/retry number, timeout stage và kết quả.
- Error classification: DNS, connect, TLS, acquire saturation, protocol, remote close, application.

Nếu protocol không có request ID, trace ở client vẫn có thể giúp observability, nhưng **không tạo ra khả năng correlation responses ngoài thứ tự** trên wire. Đây là lý do không được sử dụng trace ID trong log thay cho message ID của protocol.

### 14.3. Dấu hiệu tái sử dụng hiệu quả

Khi workload có request đều đặn và pool hoạt động đúng, thường thấy ít kết nối mới hơn số request, acquire latency thấp, idle/busy ổn định và không có nhiều connect/TLS handshakes liên tiếp.

Ngược lại, active connections tăng giảm liên tục dưới tải ổn định có thể do server idle timeout, health-check quá gắt, authentication error, incorrect release, connection maximum lifetime quá ngắn hoặc backend/OS đang đóng sockets. Tìm nguyên nhân trước khi tăng max pool.

## 15. Kiểm thử với EmbeddedChannel và loopback integration

### 15.1. Những gì EmbeddedChannel kiểm chứng được

`EmbeddedChannel` thích hợp để kiểm tra:

- `SingleFlightHandler` chỉ chấp nhận một request in-flight trên mỗi Channel.
- Length-field decoder ghép fragmented responses.
- Header/payload outbound được encode theo đúng thứ tự.
- Handler copy inbound payload và auto-release `ByteBuf`.
- Đóng Channel khiến pending response thất bại.
- State/promise của hai Channels không bị trộn.

**EmbeddedChannel không tự kiểm thử actual pool acquisition** vì `FixedChannelPool` tạo và quản lý real socket Channels. Pool acquire/release, TCP connect, TLS handshake, server close và maxConnections/pending quotas cần loopback/integration tests.

### 15.2. JUnit 5: một request, một response trên EmbeddedChannel

Ví dụ sau giả sử `SingleFlightHandler` ở mục 8 và protocol 4-byte length-prefix. Các import và class có thể đặt trong test riêng:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.Promise;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SingleFlightEmbeddedTest {
    private static EmbeddedChannel newClientChannel() {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new SingleFlightHandler()
        );
    }

    private static void releaseOutbound(EmbeddedChannel ch) {
        Object msg;
        while ((msg = ch.readOutbound()) != null) {
            ReferenceCountUtil.release(msg);
        }
    }

    @Test
    void waitsForFullResponseBeforeCompleting() {
        EmbeddedChannel ch = newClientChannel();
        try {
            SingleFlightHandler handler =
                ch.pipeline().get(SingleFlightHandler.class);
            Promise<byte[]> result = ch.eventLoop().newPromise();

            handler.send(new byte[] {1, 2, 3}, result);
            assertFalse(result.isDone());

            // LengthFieldPrepender phát header/payload outbound.
            ByteBuf lengthPrefix = ch.readOutbound();
            ByteBuf requestPayload = ch.readOutbound();
            try {
                assertNotNull(lengthPrefix);
                assertNotNull(requestPayload);
                assertEquals(3, lengthPrefix.readInt());
                assertEquals(3, requestPayload.readableBytes());
                assertEquals(1, requestPayload.readUnsignedByte());
            } finally {
                if (lengthPrefix != null) lengthPrefix.release();
                if (requestPayload != null) requestPayload.release();
            }

            // Nhận mới 4-byte header và 1 byte payload.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0, 0, 2, 7}));
            assertFalse(result.isDone());

            // Byte payload cuối làm response hoàn chỉnh.
            ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {8}));
            assertTrue(result.isSuccess());
            assertArrayEquals(new byte[] {7, 8}, result.getNow());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void refusesSecondInFlightRequestOnSameChannel() {
        EmbeddedChannel ch = newClientChannel();
        try {
            SingleFlightHandler handler =
                ch.pipeline().get(SingleFlightHandler.class);
            Promise<byte[]> first = ch.eventLoop().newPromise();
            Promise<byte[]> second = ch.eventLoop().newPromise();

            handler.send(new byte[] {1}, first);
            handler.send(new byte[] {2}, second);

            assertFalse(first.isDone());
            assertTrue(second.isDone());
            assertFalse(second.isSuccess());
            releaseOutbound(ch);

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0, 0, 1, 9}));
            assertArrayEquals(new byte[] {9}, first.getNow());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void closingChannelFailsItsPendingRequest() {
        EmbeddedChannel ch = newClientChannel();
        Promise<byte[]> result = ch.eventLoop().newPromise();
        try {
            ch.pipeline().get(SingleFlightHandler.class)
                .send(new byte[] {3}, result);
            releaseOutbound(ch);
            ch.close();

            assertTrue(result.isDone());
            assertFalse(result.isSuccess());
            assertFalse(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Lưu ý: `LengthFieldPrepender` có thể tạo các outbound `ByteBuf` riêng cho header và data; consumer test phải release tất cả objects đã lấy khỏi queue. Test không nên suy luận rằng `writeAndFlush` đã tới server hoặc đã có response.

### 15.3. Test state isolation giữa hai Channels

Tạo hai `EmbeddedChannel` bằng `newClientChannel()`, gửi một request khác nhau vào mỗi Channel, chỉ cấp response cho Channel A. Xác nhận Promise A success nhưng Promise B vẫn pending; sau đó close B và xác nhận Promise B failure. Hai Channels có hai instance `SingleFlightHandler` khác nhau và không được chia sẻ `pending`.

Có thể kiểm tra:

```java
EmbeddedChannel a = newClientChannel();
EmbeddedChannel b = newClientChannel();
try {
    assertNotSame(
        a.pipeline().get(SingleFlightHandler.class),
        b.pipeline().get(SingleFlightHandler.class));
} finally {
    a.finishAndReleaseAll();
    b.finishAndReleaseAll();
}
```

### 15.4. Integration tests cho FixedChannelPool

Trên loopback TCP server thử nghiệm, cần kiểm chứng ít nhất:

1. **Reuse:** gửi 100 operations tuần tự và xác minh socket accepts ít hơn 100 khi backend giữ kết nối.
2. **Max connections:** cấu hình `maxConnections=2`, chạy nhiều operations đồng thời, đo số sockets đang mở.
3. **Acquire timeout:** lease hết quota; operation tiếp theo fail đúng timeout.
4. **Pending quota:** gửi quá `maxPendingAcquires`; waiter vượt quota bị reject, không chiếm memory vô hạn.
5. **Delayed response:** xác minh Channel không được cấp lại trước khi nhận full response.
6. **Remote close:** server đóng socket ngay sau request; client fail và không trả Channel chết như idle reusable.
7. **Timeout after send:** backend gửi response muộn; client đóng Channel, không giao response cũ cho request mới.
8. **TLS:** nhiều Channels dùng cùng `SslContext` nhưng khác `SslHandler`/handshake state; kiểm tra cert, hostname, timeout.
9. **Saturation:** client giữ queue bounded khi backend xử lý chậm, đo heap/direct/RSS, p99, success/error.
10. **Drain:** khi client manager close, request mới bị reject, requests cũ hoàn tất hoặc thất bại trong deadline, không còn FD/timer leaked.

Nếu muốn kiểm chứng pool limit theo API cụ thể, dùng đúng constructor và health checker của version Netty đã pin. Đừng giả lập `FixedChannelPool` bằng `EmbeddedChannel` rồi xem đó là test socket pooling thực tế.

## 16. Các anti-pattern và cách chẩn đoán

| Anti-pattern / triệu chứng | Vì sao sai? | Hướng sửa |
| --- | --- | --- |
| Mỗi request gọi `Bootstrap.connect()` rồi close | Handshake/socket churn, TLS overhead. | Reuse Channel nếu protocol cho phép. |
| Tự dùng chung một global Channel cho mọi request | Responses/state có thể trộn. | Single-flight queue hoặc multiplex theo request ID. |
| Release Channel sau `writeAndFlush` | Response trước chưa xong. | Release sau full response/application completion. |
| Chia sẻ một `SingleFlightHandler` giữa Channels | Shared mutable `pending`, race/leak. | Handler per Channel; chỉ share stateless components. |
| Chờ `pool.acquire().sync()` trong EventLoop | Block I/O của nhiều Channels. | Future listeners. |
| Pending acquires không giới hạn | Heap/retained buffers tăng. | Bounded pending + admission control. |
| Tăng pool connections khi backend chậm | Quá tải backend và tăng FD/TLS. | Đo bottleneck, quotas, backpressure. |
| Xem `isActive()` là healthy/ready | Bỏ qua TLS/auth và half-open socket. | Readiness state + failure handling. |
| Reuse connection có tenant A cho B | Lộ session/privileges. | Pool key theo identity, reset có ACK. |
| Retry timeout bất kể loại request | Có thể thực thi side effects nhiều lần. | Idempotency key/retry budget. |
| Hết timeout chỉ release Channel | Response muộn làm sai request kế. | Close Channel nếu state mơ hồ. |
| Chỉ cấu hình connect timeout | Acquire queue/response có thể chờ vô hạn. | Overall deadline và stage limits. |
| Health-check PING trên Channel đang leased | Frame PING/response xen vào business. | Health check chỉ lúc idle hoặc multiplex rõ. |
| Dùng `isWritable()` để kết luận request đã xong | Chỉ phản ánh outbound buffer pressure. | Dựa vào protocol response completion. |
| Không close pools theo DNS/tenant key hết hạn | FD/socket/heap retention. | Pool registry có bounded lifecycle. |
| Pool close trước khi drain in-flight | Request bị fail/trộn lifecycle. | Shutdown orchestration và deadlines. |

## 17. Bài thực hành

### 17.1. Bài tập A — persistent connection

Dùng `Bootstrap` tạo một Channel tới echo server. Gửi 10 frames tuần tự trên cùng socket; đo số TCP accepts ở server. So sánh với việc tạo/đóng socket cho từng request, giữ cùng payload, TLS setting và offered load. Không suy luận kết quả performance nếu chưa đo p95/p99 và throughput thành công.

### 17.2. Bài tập B — exclusive FixedChannelPool

Dùng `FixedChannelPool` max 4 connections, một request in-flight mỗi Channel. Viết wrapper trả `Future<Response>`, có acquire timeout, overall deadline, max pending waiters. Bất kỳ branch nào sau acquire cũng phải có đúng một release hoặc close+release theo contract.

### 17.3. Bài tập C — timeout sau gửi

Server nhận request nhưng cố ý trả response muộn hơn request deadline. Chứng minh client fail request, đóng Channel không reusable và request tiếp theo không nhận response của request cũ. Đo số reconnect attempts có giới hạn.

### 17.4. Bài tập D — multiplex có request ID

Thiết kế header có request ID, pending map, per-Channel in-flight cap và timeout. Cho server trả response đảo thứ tự; xác minh promises được ghép đúng ID. Sau đó cân nhắc server push, canceled IDs, duplicate ID và unknown response ID. So sánh với exclusive lease của mục 8.

### 17.5. Bài tập E — overload và pool explosion

Mô phỏng 20 origins và hàng trăm tenants; mỗi origin có max 8 connections, mỗi tenant có burst. Thiết kế pool registry có bounded key count, per-tenant pending quota, global open sockets cap, idle eviction và fairness. Quan sát memory, file descriptor, acquire p99, rejected count và tỉ lệ requests thành công.

### 17.6. Bài tập F — TLS security isolation

Dựng hai test identities có authorization scope khác nhau. Chứng minh pool key không cho phép identity B mượn Channel đang LOGIN của identity A. Với TLS, kiểm tra từng Channel có handshake state riêng, failed verification không cho connection vào trạng thái reusable.

## 18. Câu hỏi tự kiểm tra

1. Connection reuse khác reconnect và retry ở điểm nào?
2. Vì sao TCP Channel có thể phục vụ nhiều request nhưng TCP không tự định ranh giới response?
3. `isActive()` có đủ để chứng minh một Channel reusable không?
4. Khi nào cần một request in-flight cho mỗi Channel?
5. Pipelining khác multiplexing như thế nào?
6. Vì sao release ngay sau `writeAndFlush` có thể gây response misrouting?
7. `FixedChannelPool` giải quyết phần nào và không tự giải quyết phần nào của RPC client?
8. `ChannelPoolHandler.channelCreated` nên tạo handler per Channel ra sao?
9. `maxPendingAcquires` bảo vệ tài nguyên gì?
10. Acquire timeout khác connect timeout và response timeout như thế nào?
11. Vì sao tổng deadline phải bao gồm thời gian queue và TLS handshake?
12. Khi caller cancel sau khi request đã gửi nhưng không có request ID, nên làm gì với Channel?
13. Vì sao write failure/timeout không chứng minh server chưa xử lý request?
14. Điều kiện nào làm retry an toàn với operation có side effects?
15. `SslContext` và `SslHandler` có cùng lifecycle không?
16. Vì sao session LOGIN theo connection nguy hiểm khi reuse across tenant?
17. Pool key nên bao gồm những thông tin nào ngoài host và port?
18. `isWritable()` và response completion trả lời hai câu hỏi khác nhau thế nào?
19. Vì sao `maxConnections` không phải memory cap hoặc requests-per-second cap?
20. Little's Law giúp ước lượng pool size thế nào và vì sao chưa đủ?
21. Half-open TCP được phát hiện bằng những cơ chế nào?
22. EmbeddedChannel kiểm thử được gì và không thể chứng minh điều gì của FixedChannelPool?
23. Những paths nào phải cleanup pending promise, buffer hoặc lease?
24. Khi shutdown client manager, trình tự drain pool và EventLoop là gì?

**Kết luận:** Connection pool trong Netty không chỉ là tập hợp sockets. Nó là cơ chế **quản lý ownership và giới hạn concurrency** của những `Channel` có lifecycle, TLS/session state, decoder, outbound buffers và requests riêng. Chỉ reuse Channel khi protocol và state cho phép; với single-flight, hãy `acquire → send → nhận đủ response → release`, không release sau write future. Giới hạn pending acquires, đặt overall deadline, xử lý stale/failed connections và idempotent retry, dùng future listeners thay vì chặn EventLoop, cách ly identities và kiểm chứng bằng cả `EmbeddedChannel` lẫn TCP integration tests.
