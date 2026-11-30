# SimpleChannelPool, FixedChannelPool và quyền trả Channel về pool

> **Chương:** TCP client  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty; hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP. Nội dung thực hành liên quan quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một TCP client gọi đi nhiều lần tới cùng backend có thể mất chi phí mở kết nối mới liên tục: TCP handshake, TLS handshake, authentication/application handshake, cấp phát Channel và khởi tạo pipeline. **Channel pool** cho phép tái sử dụng những Channel đã kết nối thay vì mỗi request phải tạo một socket mới.

Nhưng tái sử dụng chỉ an toàn khi có một quy tắc ownership rõ ràng: **một lần `acquire()` thành công tạo một quyền mượn Channel; bên mượn phải trả đúng Channel về đúng pool bằng `release(channel)` đúng một lần sau khi giao dịch không còn dùng nó.** Điều này vẫn đúng **kể cả Channel đã bị đóng**. Nếu quên trả, `FixedChannelPool` có thể hết slot mặc dù socket đã chết; nếu trả quá sớm, phản hồi của request cũ có thể rơi vào request mới.

Bài học phân tích `SimpleChannelPool` và `FixedChannelPool` của Netty 4.1.x, so sánh giới hạn tài nguyên, vòng đời callback, ownership và các đường lỗi. Sau đó xây một client dùng pool và kiểm thử bằng transport nội bộ của Netty.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu lý do tái sử dụng TCP Channel và các giả định cần có về giao thức.
2. Phân biệt `SimpleChannelPool` không áp hạn mức concurrent Channel với `FixedChannelPool` có giới hạn số Channel được mượn đồng thời.
3. Hiểu `ChannelPool`, `ChannelPoolHandler` và `ChannelHealthChecker`.
4. Triển khai `acquire()`/`release()` bất đồng bộ bằng `FutureListener`.
5. Xác định ai sở hữu Channel ở trạng thái available, acquired, in-flight, unhealthy và closed.
6. Luôn trả một Channel đã acquire về đúng pool, ngay cả sau `channel.close()`.
7. Không gọi `release()` khi response chưa hoàn tất, state chưa sạch hoặc pipeline vẫn còn một request in-flight.
8. Xử lý acquire failure, timeout, caller cancellation, write failure, Channel inactive và shutdown.
9. Tùy chỉnh `FixedChannelPool` bằng `maxConnections`, `maxPendingAcquires` và `AcquireTimeoutAction.FAIL`.
10. Phân biệt pool backpressure với application in-flight/memory budget và `Channel.isWritable()`.
11. Thiết lập codec/pipeline trong `channelCreated` và dọn state trong `channelReleased`.
12. Kiểm thử hành vi pool bằng `LocalChannel`/`LocalServerChannel`; dùng `EmbeddedChannel` cho logic pipeline riêng.
13. Biết khi nào pool không phù hợp: protocol stateful, server push, multiplexing khác mức Channel hoặc TLS session không thể chia sẻ.
14. Thiết kế shutdown, quan sát metrics và tránh leak socket/ByteBuf.

## 2. Một Channel khác một request

`Channel` trong Netty là abstraction cho một kết nối hoặc transport endpoint. Với TCP client, một `NioSocketChannel` đại diện một kết nối TCP có:

- Địa chỉ local/remote;
- EventLoop gắn với Channel;
- Pipeline inbound/outbound;
- ByteBuf/codec buffers;
- State của các handlers;
- Outbound buffer và pending writes;
- TLS/session/authentication state nếu được cấu hình.

**Tái sử dụng Channel không đồng nghĩa tái sử dụng request.** Channel có thể sống qua nhiều lượt mượn, nhưng mỗi request cần dữ liệu/promise/timeout riêng.

```mermaid
sequenceDiagram
    participant A as Caller A
    participant P as Channel pool
    participant C as TCP Channel
    participant S as Server
    A->>P: acquire()
    P-->>A: Channel X
    A->>C: write request A
    C->>S: TCP bytes
    S-->>C: response A
    C-->>A: Response A hoàn chỉnh
    A->>P: release(Channel X)
    Note over P,C: Channel X còn mở, trở lại idle pool
    participant B as Caller B
    B->>P: acquire()
    P-->>B: Channel X được tái sử dụng
    B->>C: write request B
```

Lợi ích chỉ có khi backend hỗ trợ persistent connections. Nếu server luôn đóng sau mỗi response, pool vẫn có thể hoạt động nhưng sẽ thường loại Channel chết và tạo kết nối mới, ít tiết kiệm được chi phí.

## 3. Những API cốt lõi

```java
import io.netty.channel.pool.ChannelPool;
import io.netty.channel.pool.SimpleChannelPool;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.channel.pool.ChannelPoolHandler;
import io.netty.channel.pool.ChannelHealthChecker;
```

| API | Trách nhiệm |
| --- | --- |
| `ChannelPool.acquire()` | Trả `Future<Channel>`, báo thành công khi có Channel để mượn |
| `ChannelPool.release(channel)` | Trả `Future<Void>`, hoàn tất khi xử lý việc trả Channel |
| `ChannelPool.close()` | Đóng pool theo lifecycle ứng dụng |
| `SimpleChannelPool.closeAsync()` | Đóng pool bất đồng bộ, có future để theo dõi |
| `SimpleChannelPool` | Lấy Channel idle khỏe hoặc mở kết nối mới khi không còn Channel idle; không áp max concurrent Channel |
| `FixedChannelPool` | Kế thừa SimpleChannelPool, thêm hạn mức acquired connections và hàng chờ acquire |
| `ChannelPoolHandler` | Callback `channelCreated`, `channelAcquired`, `channelReleased` |
| `ChannelHealthChecker` | Kiểm tra Channel có dùng lại được hay không; có thể bất đồng bộ |
| `AbstractChannelPoolHandler` | Lớp tiện ích với acquired/released no-op, vẫn cần override created |

**Hai sự kiện quan trọng không được đánh đồng:** `ChannelFuture` của một write chỉ cho biết thao tác ghi trên transport theo hợp đồng Netty, còn `Future<Void>` của `pool.release(ch)` cho biết quyền mượn đã được bàn giao về pool. Hai future khác nhau.

## 4. SimpleChannelPool: đơn giản nhưng không tự giới hạn tải

Một `SimpleChannelPool` có thể tạo Channel mới nếu không lấy được Channel khỏe từ những Channel idle. Netty 4.1 mô tả rõ implementation này **không áp giới hạn số Channel đồng thời**. Theo mặc định, nó sử dụng thứ tự LIFO cho Channel idle (một số constructor cho phép FIFO).

```java
SimpleChannelPool pool =
    new SimpleChannelPool(bootstrap, poolHandler);
```

Giả sử có 100 request đồng thời, tất cả đều `acquire()` trước khi request nào release: SimpleChannelPool có thể mở nhiều Channel tới backend, thay vì buộc request sau chờ slot.

**Phù hợp khi** tải đã được điều tiết ở tầng cao hơn hoặc số connection đã được kiểm soát bởi một cơ chế khác.

**Không phù hợp khi** nhu cầu chính là bảo đảm tối đa N connections tới backend, vì API đơn giản không đưa ra hạn mức đó.

### LIFO không phải bảo đảm “luôn dùng Channel mới nhất”

Thứ tự idle pool chỉ là lựa chọn candidate. Channel còn bị kiểm tra health; nếu đã chết, pool có thể đóng và tìm/khởi tạo Channel khác. Không dựa vào LIFO/FIFO để bảo đảm chính sách fairness hoặc freshness ở mức ứng dụng.

## 5. FixedChannelPool: hạn mức và hàng chờ acquire

`FixedChannelPool` kế thừa `SimpleChannelPool`, điều tiết số Channel được mượn đồng thời (max connections) và số yêu cầu chờ khi pool đang đầy.

```java
FixedChannelPool pool = new FixedChannelPool(
    bootstrap,
    poolHandler,
    8,   // maxConnections
    64   // maxPendingAcquires
);
```

Khi đã có 8 Channel đang được mượn và chưa ai trả, lần `acquire()` tiếp theo có thể phải chờ. Nếu số pending acquire vượt 64, các lần acquire mới sẽ thất bại theo cơ chế của pool.

| Thuộc tính | SimpleChannelPool | FixedChannelPool |
| --- | --- | --- |
| Tái sử dụng idle Channel | Có | Có |
| Tạo connection mới nếu không có idle | Có | Có, khi chưa đạt hạn mức |
| Giới hạn concurrent acquired Channels | Không | Có |
| Pending acquire queue | Không phải cơ chế hạn mức chính | Có |
| Max pending acquires | Không có tùy chọn tương ứng | Có |
| Acquire timeout policy | Không có policy cố định tương ứng | Có constructor cấu hình |
| Hạn chế quá tải upstream | Cần cơ chế riêng | Hỗ trợ ở mức số lease; vẫn cần app backpressure |

### Hai constructor dễ gây nhầm

```java
new FixedChannelPool(bootstrap, handler, 8);
```

Constructor ba tham số đặt `maxConnections=8`, nhưng cấu hình pending acquire ở mức rất lớn theo implementation Netty 4.1 (không phải lựa chọn phù hợp nếu bạn cần queue chờ có hạn). Nếu muốn bounded pending requests, dùng constructor nhận `maxPendingAcquires` rõ ràng.

```java
new FixedChannelPool(bootstrap, handler, 8, 64);
```

Giới hạn 64 là **số yêu cầu acquire chờ**, không phải giới hạn số message ByteBuf đang nằm trong pipeline hoặc worker queue. Cần giới hạn ở các tầng đó riêng.

## 6. Acquire timeout: FAIL và NEW khác nhau thế nào?

`FixedChannelPool.AcquireTimeoutAction` gồm hai lựa chọn:

- `FAIL`: pending acquire chờ quá lâu sẽ hoàn tất thất bại với timeout.
- `NEW`: khi timeout, tạo một connection mới theo cơ chế của pool **ngay cả khi đã đạt giới hạn thường lệ**.

Đây là khác biệt ảnh hưởng trực tiếp đến capacity. Nếu yêu cầu “backend tối đa tám connection” là **hard limit**, `NEW` không phù hợp vì nó có thể vượt giới hạn trong tình huống thiếu slot.

Cấu hình để fail khi chờ quá thời gian:

```java
FixedChannelPool pool = new FixedChannelPool(
    bootstrap,
    handler,
    ChannelHealthChecker.ACTIVE,
    FixedChannelPool.AcquireTimeoutAction.FAIL,
    1_000L, // acquire timeout ms
    8,      // maxConnections
    64      // maxPendingAcquires
);
```

### Acquire timeout không phải connect timeout

| Deadline | Khi nào áp dụng |
| --- | --- |
| Acquire timeout | Thời gian nằm trong pending-acquire queue theo policy của pool |
| TCP connect timeout | Khi mở một socket TCP mới |
| TLS handshake timeout | Khi thiết lập kênh TLS |
| Request/response timeout | Khi đã gửi request và đang chờ reply |
| End-to-end deadline | Toàn bộ acquire + connect + TLS + request + response theo SLA |

Ngay cả khi đặt acquire timeout 1 giây, bạn vẫn cần các deadline khác. Không dùng một thiết lập của `FixedChannelPool` như giải pháp duy nhất cho mọi lần chờ.

## 7. Quyền sở hữu: acquire thành công tạo một lease

Ta gọi **lease** là quyền sử dụng độc quyền một Channel đang được mượn từ pool.

```mermaid
flowchart TD
    I["Idle Channel trong pool"] --> A["acquire() thành công"]
    A --> L["Caller đang sở hữu lease"]
    L --> D{"Giao dịch kết thúc?"}
    D -->|Chưa| L
    D -->|Có, Channel sạch| R["pool.release(channel)"]
    D -->|Có lỗi / timeout / Channel bẩn| C["Đóng Channel"]
    C --> R
    R --> H{"Health check / pool policy"}
    H -->|Khỏe| I
    H -->|Không khỏe| X["Discard/close Channel"]
```

**Quy tắc số một:** mỗi `acquire()` thành công phải tương ứng với **một** `release(channel)` vào **chính pool đã cấp Channel đó**, kể cả Channel bị đóng hoặc không còn usable.

Đây là hợp đồng công khai của `ChannelPool`. Với `FixedChannelPool`, thiếu release có thể khiến bộ đếm acquired không được giảm, các borrower khác chờ cho tới timeout dù socket trước đã chết.

### Quy tắc số hai: không trả hai lần

Nếu cùng một Channel được `release` hai lần, bạn đã vi phạm ownership. Lần thứ hai có thể fail vì Channel không còn thuộc lease hợp lệ; tệ hơn, logic ứng dụng có thể gây nhầm lifecycle nếu release sau khi lease mới đã được cấp.

Đặt một flag/token `returned`, bảo vệ bằng executor hoặc `AtomicBoolean` theo thiết kế, và chỉ một nhánh cuối được phép trả.

### Quy tắc số ba: không giữ Channel sau khi đã release

Sau `pool.release(channel)`, pool có thể cấp lại cùng Channel cho caller khác. Không tiếp tục:

- Ghi request mới bằng reference Channel đã trả;
- Đọc/thay handler state của lease cũ;
- Hủy timeout của lease mới;
- Đóng Channel vì một timeout cũ chưa được vô hiệu hóa.

Channel có thể vẫn active về mặt socket nhưng **không còn thuộc quyền sử dụng của caller cũ**.

## 8. Release Channel khác release ByteBuf

Cả hai API đều có từ “release”, nhưng ý nghĩa khác nhau:

| Lời gọi | Quản lý tài nguyên gì? | Tại sao dùng? |
| --- | --- | --- |
| `pool.release(channel)` | Lease/pool bookkeeping cho một Channel TCP | Trả kết nối về pool để tái sử dụng/discard |
| `channel.close()` | Socket/Channel transport | Đóng kết nối; **không tự trả lease** |
| `byteBuf.release()` | Reference count của một ByteBuf | Giải phóng quyền sở hữu bytes |
| `ReferenceCountUtil.release(msg)` | Message ReferenceCounted | Dọn input/output theo hợp đồng pipeline |

Không viết `channel.release()` như thể Channel là `ByteBuf`. Và đừng nghĩ gọi `pool.release(channel)` sẽ tự release mọi ByteBuf mà business worker đang giữ.

Một response ByteBuf được handler nhận phải tuân theo ownership của handler; một Channel được pool acquire phải tuân theo **lease ownership**. Hai vòng đời liên quan nhưng độc lập.

## 9. ChannelPoolHandler: created, acquired, released

`ChannelPoolHandler` có ba callback:

```java
public interface ChannelPoolHandler {
    void channelCreated(Channel ch) throws Exception;
    void channelAcquired(Channel ch) throws Exception;
    void channelReleased(Channel ch) throws Exception;
}
```

Netty gọi các callback này trên EventLoop của Channel.

| Callback | Khi nào? | Dùng để làm gì? |
| --- | --- | --- |
| `channelCreated` | Một Channel vật lý mới do pool tạo | Cài framing/codec, TLS, business handlers và state per-Channel |
| `channelAcquired` | Channel được cấp cho một borrower | Kiểm tra/reset lease state; metrics, timestamps |
| `channelReleased` | Pool xử lý việc trả Channel | Dọn state per-lease; metrics; không tự đóng group |

### Cài pipeline trong channelCreated

`SimpleChannelPool` sao chép Bootstrap và thay initializer bằng một initializer gọi `handler.channelCreated(ch)`. Vì vậy, khi dùng pool, **hãy thiết lập pipeline trong `channelCreated`** thay vì tưởng một `Bootstrap.handler(...)` trước đó luôn được pool giữ nguyên.

```java
ChannelPoolHandler handler = new AbstractChannelPoolHandler() {
    @Override
    public void channelCreated(Channel ch) {
        ch.pipeline()
          .addLast("frame", new LineBasedFrameDecoder(4096))
          .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
          .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
          .addLast("inbound", new ReplyHandler());
    }

    @Override
    public void channelAcquired(Channel ch) {
        // Per-lease hook. Không chạy công việc blocking tại đây.
    }

    @Override
    public void channelReleased(Channel ch) {
        // Dọn state per-lease, nếu đã đảm bảo không còn
        // request hay response đang dùng Channel.
    }
};
```

`AbstractChannelPoolHandler` đã cung cấp acquired/released no-op; bạn chỉ cần override những hook có ích.

### Đừng reuse một stateful decoder qua nhiều Channel

`ByteToMessageDecoder` giữ cumulation per-Channel. Mỗi Channel mới nên có instance decoder/handler stateful của riêng nó. Channel vật lý được pool tái sử dụng thì pipeline của **chính Channel đó** còn tồn tại; `channelCreated` không chạy lại ở mỗi lần acquire.

## 10. Health check: Channel active chưa đồng nghĩa ready

`ChannelHealthChecker.ACTIVE` chỉ kiểm tra `channel.isActive()`. Nó không biết:

- TLS handshake đã hoàn tất hay chưa;
- Authentication token/session còn hợp lệ không;
- Backend đã chuyển sang chế độ draining không;
- Trên socket còn response cũ chưa đọc hết không;
- Pipeline còn timer, request ID hoặc pending promise của borrower trước không;
- Connection đang bị application protocol đánh dấu không usable.

Vì vậy **active là điều kiện cần trong nhiều trường hợp, không phải điều kiện đủ để tái sử dụng an toàn**.

### Có thể viết custom health checker

```java
ChannelHealthChecker checker = channel -> {
    boolean active = channel.isActive();
    boolean ready = Boolean.TRUE.equals(
        channel.attr(READY_KEY).get());
    return channel.eventLoop().newSucceededFuture(active && ready);
};
```

`READY_KEY` là một `AttributeKey<Boolean>` ứng dụng tự định nghĩa. Đoạn này chỉ minh họa: flag ready phải được cập nhật đúng khi TLS/authentication thành công hoặc session lỗi. Nếu health probe cần network I/O, hãy trả một future bất đồng bộ và áp timeout, không block EventLoop.

### Kiểm tra khi release

Một số constructor của `SimpleChannelPool`/`FixedChannelPool` nhận `releaseHealthCheck` để quyết định có kiểm tra sức khỏe khi trả Channel hay chỉ khi lấy ra. Cần hiểu tradeoff giữa chi phí kiểm tra, latency và nguy cơ đưa connection lỗi vào idle pool. Với kênh có lỗi framing hoặc request timeout, **chủ động đóng Channel rồi vẫn release lease** là phương án rõ ràng.

## 11. Khi nào được trả một Channel?

Đừng trả Channel chỉ vì một lệnh `writeAndFlush` đã báo success nếu ứng dụng còn đang **chờ response** trên socket đó.

| Loại giao dịch | Mốc trả lease hợp lệ |
| --- | --- |
| One-way write không có response theo giao thức | Sau khi write kết thúc và state outbound an toàn |
| Request–response tuần tự | Sau khi đọc **toàn bộ** response và dọn pending state |
| Streaming response | Sau marker END/cancel hoàn tất, không còn chunk pending |
| Protocol có server push | Chỉ khi có multiplexing/routing rõ; không trả tùy tiện |
| TLS connection chưa handshake | Chưa được xem ready để cấp cho request thường |
| Có lỗi framing/timeout | Đóng/đánh dấu unusable rồi trả lease để pool loại |
| Caller cancel khi request đã gửi | Thường đóng trước khi release nếu không thể drain response cũ |

### Một tình huống nguy hiểm

```text
A acquire(Channel X)
A write(request A)        → write future success
A release(Channel X)      → QUÁ SỚM
B acquire(Channel X)
server response A         → B có thể nhận nhầm response A
server response B
```

**Write success không phải application response.** TCP write future không chứng minh server đã nhận/xử lý message hay gửi reply.

Với protocol cho phép nhiều request cùng trên một Channel, hãy dùng một correlation layer theo request ID và quản lý ownership ở mức multiplexed stream; không tự coi mỗi Channel lease là một HTTP/2 stream.

## 12. Mẫu acquire/release bất đồng bộ tối thiểu

Một đoạn minh họa khi service gửi **one-way message** (không cần reply):

```java
Future<Channel> acquired = pool.acquire();

acquired.addListener((FutureListener<Channel>) f -> {
    if (!f.isSuccess()) {
        notifyAcquireFailure(f.cause());
        return;
    }

    Channel ch = f.getNow();
    ChannelFuture write = ch.writeAndFlush(message);

    write.addListener((ChannelFutureListener) written -> {
        if (written.isSuccess()) {
            // Chỉ đúng nếu protocol không có response chờ đọc.
            pool.release(ch).addListener(released -> {
                if (!released.isSuccess()) {
                    recordReleaseFailure(released.cause());
                }
            });
        } else {
            // Không trả một connection lỗi như healthy.
            ch.close().addListener(closed ->
                pool.release(ch).addListener(released ->
                    recordWriteFailure(written.cause())));
        }
    });
});
```

`notifyAcquireFailure`/`recordReleaseFailure`/`recordWriteFailure` là callback ứng dụng cần định nghĩa, không phải API Netty. Không chặn EventLoop để “chờ release xong”; dùng future listener.

**Quan trọng:** Trong nhánh lỗi, dù đã gọi `ch.close()`, vẫn phải gọi `pool.release(ch)` đúng một lần. Nếu caller không được cấp Channel vì acquire failed thì **không có Channel nào để release**.

## 13. Ví dụ client Netty 4.x dùng FixedChannelPool

Ví dụ hoàn chỉnh dưới đây gửi các lệnh một chiều theo giao thức dòng: client gửi `EVENT:<text>\n` và server **không trả response ứng dụng**. Điều này giúp mốc trả lease rõ ràng: sau khi Netty hoàn tất thao tác ghi và không còn inbound response dự kiến.

Mục tiêu chính là **acquire → write → release** trong mọi nhánh mà một Channel đã được mượn. Với request–response, cần giữ lease tới khi nhận response; xem mục 15.

**File:** `PooledOneWayClient.java`; cần Java 8+ và Netty 4.1.x.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.pool.AbstractChannelPoolHandler;
import io.netty.channel.pool.ChannelHealthChecker;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.FutureListener;
import io.netty.util.concurrent.Promise;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PooledOneWayClient implements AutoCloseable {
    private final EventLoopGroup group = new NioEventLoopGroup(2);
    private final FixedChannelPool pool;
    private final AtomicBoolean stopping = new AtomicBoolean();

    public PooledOneWayClient(String host, int port) {
        Bootstrap bs = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .remoteAddress(InetSocketAddress.createUnresolved(host, port))
            .option(ChannelOption.TCP_NODELAY, true)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000);

        // Pool cài ChannelInitializer của riêng nó. Pipeline
        // được thiết lập trong callback channelCreated.
        AbstractChannelPoolHandler poolHandler =
            new AbstractChannelPoolHandler() {
                @Override
                public void channelCreated(Channel ch) {
                    ch.pipeline()
                      .addLast("encoder",
                          new StringEncoder(StandardCharsets.UTF_8))
                      .addLast("unexpectedInbound",
                          new ChannelInboundHandlerAdapter() {
                              @Override
                              public void channelRead(
                                  ChannelHandlerContext ctx, Object msg) {
                                  // Protocol ví dụ không mong đợi inbound.
                                  ReferenceCountUtil.release(msg);
                                  ctx.close();
                              }
                          });
                }
            };

        pool = new FixedChannelPool(
            bs, poolHandler,
            ChannelHealthChecker.ACTIVE,
            FixedChannelPool.AcquireTimeoutAction.FAIL,
            1000,  // tối đa 1 giây trong pending acquire queue
            4,     // 4 Channel được mượn đồng thời
            32     // 32 pending acquires tối đa
        );
    }

    // API trả Netty Future; caller không block I/O EventLoop.
    public Future<Void> send(String text) {
        Promise<Void> result = group.next().newPromise();

        if (text == null || text.indexOf('\n') >= 0
                         || text.indexOf('\r') >= 0) {
            result.tryFailure(new IllegalArgumentException(
                "Invalid one-line event"));
            return result;
        }
        if (stopping.get()) {
            result.tryFailure(new IllegalStateException("Client stopping"));
            return result;
        }

        pool.acquire().addListener((FutureListener<Channel>) acquired -> {
            if (!acquired.isSuccess()) {
                result.tryFailure(acquired.cause());
                return; // Acquire thất bại: không có lease để release.
            }

            Channel ch = acquired.getNow();

            // Caller đã cancel/stop trong lúc chờ acquire?
            // Không gửi thêm; vẫn trả Channel vừa mượn.
            if (result.isCancelled() || stopping.get()) {
                pool.release(ch).addListener((FutureListener<Void>) released -> {
                    if (!result.isDone()) {
                        result.tryFailure(new IllegalStateException(
                            "Client stopping"));
                    }
                });
                return;
            }

            final ChannelFuture written;
            try {
                written = ch.writeAndFlush("EVENT:" + text + "\n");
            } catch (RuntimeException unexpected) {
                // Cũng dọn lease nếu chính lời gọi write ném lỗi.
                ch.close().addListener((ChannelFutureListener) closed ->
                    finishLease(ch, unexpected, result));
                return;
            }

            written.addListener((ChannelFutureListener) write -> {
                if (write.isSuccess()) {
                    finishLease(ch, null, result);
                } else {
                    // Đóng hỏng trước khi trả về pool.
                    // channel.close() KHÔNG trả lease.
                    ch.close().addListener((ChannelFutureListener) closed ->
                        finishLease(ch, write.cause(), result));
                }
            });
        });

        return result;
    }

    private void finishLease(Channel ch,
                             Throwable writeFailure,
                             Promise<Void> result) {
        pool.release(ch).addListener((FutureListener<Void>) released -> {
            if (writeFailure != null) {
                result.tryFailure(writeFailure);
            } else if (!released.isSuccess()) {
                result.tryFailure(released.cause());
            } else {
                result.trySuccess(null);
            }
        });
    }

    // Chỉ gọi sau khi đã ngừng producer và drain/cancel các send
    // in-flight. Không gọi blocking close từ Netty EventLoop.
    @Override
    public void close() {
        stopping.set(true);
        pool.closeAsync().syncUninterruptibly();
        group.shutdownGracefully().syncUninterruptibly();
    }

    public static void main(String[] args) {
        try (PooledOneWayClient client =
                 new PooledOneWayClient("127.0.0.1", 9000)) {
            // Chỉ block main thread của demo, không block EventLoop.
            client.send("hello").syncUninterruptibly();
            client.send("world").syncUninterruptibly();
        }
    }
}
```

### Điều ví dụ đảm bảo

1. Pool được tạo một lần cùng EventLoopGroup; tất cả các send dùng chung.
2. `FixedChannelPool` giới hạn 4 leased connections và 32 pending acquires.
3. `channelCreated` chỉ chạy khi pool mở kết nối mới, không phải mỗi lần gửi message.
4. Sau acquire thành công, có đúng một nhánh `pool.release(ch)`.
5. Nếu acquire fail thì caller chỉ nhận failure, không release một Channel không có.
6. Khi caller cancel trước khi được cấp Channel, code không viết message nhưng vẫn release Channel vừa nhận.
7. Khi write fail, code đóng Channel rồi vẫn release lease.
8. `result` chỉ báo success sau khi release future thành công.
9. `close()` đóng pool trước EventLoopGroup theo lifecycle owner.

### Những giới hạn phải nêu rõ

- Đây là **one-way** protocol; nếu server gửi ACK/response, không được trả Channel ngay sau write.
- `syncUninterruptibly()` chỉ được gọi từ `main`/lifecycle thread, **không** từ EventLoop.
- `close()` giả định caller đã **ngừng producer và đợi các send đã cấp Channel kết thúc**. Trong production cần theo dõi active leases/in-flight futures và drain chúng theo deadline thay vì đóng pool tức thì khi còn borrower.
- `ChannelFuture` write success không khẳng định peer đã xử lý sự kiện. Muốn at-least-once delivery/ACK cần protocol riêng.
- Caller cancel sau khi write đã bắt đầu **không đảo ngược** bytes đã gửi; lease vẫn được trả khi write callback chạy.
- Khi inbound bất ngờ xuất hiện, handler release `msg`, đóng Channel. Nếu lease đang được mượn, callback cuối của send vẫn phải trả lease; closed Channel sẽ bị discard theo health policy.
- Để tránh resolve DNS blocking trong đường connect, cấu hình DNS resolver async riêng như `DnsAddressResolverGroup` ở client service khi dùng hostname; bài này tập trung vào pooling.

## 14. Vì sao không dùng try/finally đồng bộ cho async send?

Một đoạn code sai:

```java
Channel ch = pool.acquire().sync().getNow();

try {
    ch.writeAndFlush(request);
} finally {
    pool.release(ch); // Có thể trả quá sớm.
}
```

Có hai vấn đề:

1. `sync()` có thể block EventLoop nếu gọi từ handler.
2. `writeAndFlush` là bất đồng bộ; `finally` chạy trước khi write hoàn tất. Với request–response, nó càng chắc chắn trả quá sớm vì còn phải chờ business reply.

Với future-based code, `finally` của phương thức gọi không thay thế lifecycle callback. Thay vì coi lexical scope là thời gian lease tồn tại, hãy coi **completion của giao dịch** là mốc cleanup, với một đường release thống nhất.

### Khi nào try-with-resources phù hợp?

Có thể bọc Channel lease trong một lớp `AutoCloseable` riêng và chỉ `close()` lớp wrapper sau khi giao dịch đã hoàn tất, nhưng không dùng try-with-resources quanh một lệnh async chưa complete. `Channel` tự nó không phải “scope mượn pool” có thể trả bằng `close()`.

## 15. Request–response: chỉ release sau khi nhận response đầy đủ

Đối với TCP RPC đơn giản, một lease thường đại diện cho **một request–response đang in-flight**. Lập bảng trạng thái:

| State | Thao tác | Quyền release? |
| --- | --- | --- |
| ACQUIRING | Chờ `pool.acquire()` | Chưa có Channel |
| ACQUIRED | Cài request ID/promise/timer | Chưa |
| WRITING | Gửi request | Chưa |
| WAITING_RESPONSE | Đã write, chưa nhận đủ frame | **Không** |
| COMPLETED | Response đã decode và pending state sạch | Có |
| FAILED/TIMED_OUT | Không bảo đảm không còn reply cũ | Đóng/loại, **vẫn release lease** |
| RETURNING | Chờ `pool.release(ch)` | Không còn dùng Channel |
| RETURNED | Release future hoàn tất | Không được đụng vào Channel |

### Mẫu ownership bất đồng bộ

```java
pool.acquire().addListener((FutureListener<Channel>) acquired -> {
    if (!acquired.isSuccess()) {
        callerPromise.tryFailure(acquired.cause());
        return;
    }

    Channel ch = acquired.getNow();
    OneResponseHandler handler =
        ch.pipeline().get(OneResponseHandler.class);

    // Chỉ một request mỗi borrowed Channel trong mẫu này.
    // Handler trả Promise<Response> khi đã nhận đủ frame.
    Future<Response> reply = handler.sendAndAwait(ch, request);

    reply.addListener((FutureListener<Response>) completed -> {
        if (!completed.isSuccess()) {
            // Có thể còn reply cũ/partial frame trong TCP stream.
            ch.close().addListener(closed ->
                releaseAndComplete(pool, ch, completed, callerPromise));
        } else {
            // Handler phải đã clear per-request state và đảm bảo
            // protocol không có response unsolicited.
            releaseAndComplete(pool, ch, completed, callerPromise);
        }
    });
});
```

`OneResponseHandler.sendAndAwait` và `releaseAndComplete` là **pseudocode**: ứng dụng tự triển khai contract, timeout, cleanup và completion. Điểm quan trọng là **release nằm sau response future**, không nằm sau write future.

### Tại sao timeout nên đóng Channel?

Nếu request A timeout nhưng server sẽ trả response A trong 100 ms tiếp theo, việc trả Channel về pool cho request B có thể khiến B nhận response A. Với protocol tuần tự **không có correlation ID**, cách an toàn thường là đóng Channel lỗi/timeout rồi trả lease về pool để pool discard nó, tạo Channel mới cho request sau.

Nếu protocol có request IDs, response parser có thể phân biệt late reply, nhưng vẫn phải có state machine, timeout và chính sách loại bỏ replies trễ. Không dùng pool làm cơ chế tự động “rửa sạch” mọi frame đang nằm trong socket.

## 16. ChannelPoolHandler không xóa pending request thay business

`channelReleased` hữu ích để quan sát/reset lease state, nhưng **không nên coi đây là checkpoint cuối quyết định Channel có được đưa vào idle pool**. Trong implementation `SimpleChannelPool` của Netty 4.1, nhánh trả Channel khỏe có thể gọi `offerChannel(channel)` **trước** `handler.channelReleased(channel)`. Vì vậy, tính đúng về state phải được bảo đảm **trước khi gọi `pool.release(ch)`**; callback release là lớp quan sát/phòng vệ bổ sung.

Ví dụ tại nơi *borrower* kết thúc giao dịch:

```java
ReplyHandler h = ch.pipeline().get(ReplyHandler.class);
boolean clean = h != null && !h.hasInFlightRequest();

if (!clean) {
    // Không chứng minh được state clean: loại socket trước.
    ch.close().addListener(closed -> pool.release(ch));
} else {
    pool.release(ch); // Trong code thật, theo dõi release Future.
}
```

`ReplyHandler` là thành phần minh họa với `hasInFlightRequest()` do ứng dụng định nghĩa; code thật cần theo dõi release future và bảo đảm exactly-once return. Handler được tạo trong `channelCreated`. Nếu phát hiện state bẩn ngay trong `channelReleased`, có thể ghi metrics/đóng Channel như tuyến phòng vệ, nhưng không dựa vào exception từ hook để chắc chắn không borrower khác kịp thấy Channel đã được offer.

### Reset đúng thứ gì?

- Pending request promise/timeout đã xong: phải được xóa trước release.
- Context authentication gắn với **kết nối** có thể còn hợp lệ, không tự reset nếu backend sử dụng session.
- State gắn với **mỗi request** (request ID, response aggregator, tracing scope) phải được kết thúc.
- Read/write watermark hoặc `AUTO_READ` nếu ứng dụng thay đổi, phải trở về chính sách phù hợp.
- Cumulation decoder chưa xử lý hết frame có thể gây sai khi tái sử dụng; không tự `clear()` ByteBuf để “chữa” giao thức nếu bytes thuộc response chưa đầy đủ.

**Pooling đòi hỏi quy định state nào thuộc lifetime Channel, state nào thuộc một lease.** Nếu không thể reset an toàn, đóng Channel rồi release lease thay vì cố tái sử dụng.

## 17. Acquire failure, cancellation và double release

### Acquire thất bại

`pool.acquire()` trả `Future<Channel>` lỗi vì:

- Pool đã đóng hoặc đang shutdown;
- Không thể TCP connect;
- Health check fail;
- Hết `maxPendingAcquires`;
- Chờ acquire quá timeout.

Không có Channel được cấp thì **không release**. Từ failure cause, xác định nguyên nhân và trả lỗi có nghĩa cho caller; không retry vô hạn trên EventLoop.

### Caller cancel khi còn đang chờ acquire

Có thể xảy ra:

```text
t=0     Caller yêu cầu acquire
t=1     Caller cancel request
t=2     Acquire hoàn tất, trả Channel X
```

Nếu code bỏ qua future acquire vì user đã cancel, Channel X có thể bị mất lease. **Vẫn lắng nghe kết quả acquire** và nếu success sau cancellation, release ngay Channel đó mà không gửi request.

### Caller cancel sau khi request đã gửi

Không thể chắc chắn request chưa tới server. Với protocol request–response không có correlation, thường cần đóng Channel để không nhận nhầm response muộn, sau đó release lease. Đừng tự release ngay khi caller cancel nếu worker/handler còn đang đọc hoặc ghi response trên Channel.

### Double release

Hai callback timeout và response có thể gần nhau. Cần thiết kế mốc kết thúc exactly-once:

```java
final class LeaseGuard {
    private final AtomicBoolean returned = new AtomicBoolean();

    boolean claimReturn() {
        return returned.compareAndSet(false, true);
    }
}
```

`AtomicBoolean` chỉ ngăn gọi return path trùng lặp; nó không tự làm application protocol đúng. Nếu mọi callback đều được serial hóa trên một EventLoop, một boolean được quản lý trên chính executor đó cũng có thể đủ.

## 18. Channel unhealthy: đóng trước, rồi trả lease

Nếu Channel bị hỏng, `close()` không thay cho `pool.release(channel)`. Hợp đồng đúng:

```java
Channel ch = leasedChannel;

ch.close().addListener((ChannelFutureListener) closed -> {
    pool.release(ch).addListener(released -> {
        if (!released.isSuccess()) {
            recordReleaseFailure(released.cause());
        }
    });
});
```

Đợi close future hoàn tất trước khi release làm rõ rằng Channel không còn active khi pool quyết định có giữ lại hay không. Mặc định health checker `ACTIVE` sẽ không chọn Channel đã đóng làm Channel có thể tái sử dụng.

### Những nguyên nhân nên discard

- Framing decoder báo lỗi hoặc wire protocol sai;
- Application timeout khi không thể phân biệt late response;
- TLS session/certificate/authentication không còn tin cậy;
- Backend đóng socket;
- Partial write/protocol không xác định trạng thái;
- Channel chứa state của lease trước chưa dọn được.

Không dùng `pool.release(ch)` để “sửa” Channel đã bị hỏng. Pool có thể loại Channel không healthy, nhưng business vẫn phải bảo đảm cleanup promise/ByteBuf của request đó.

## 19. FixedChannelPool không tự giải quyết mọi backpressure

Giả sử `maxConnections=8` và `maxPendingAcquires=64`. Client có thể gặp:

- 8 request đang dùng Channel;
- 64 caller chờ acquire;
- Hàng nghìn task khác đang nằm ở producer queue;
- Nhiều pending ByteBuf ngoài pool;
- Outbound buffers đầy vì peer đọc chậm.

Pool giới hạn **acquired Channel** và một lớp queue chờ, không tự giới hạn toàn bộ memory hoặc số business requests trong hệ thống.

### Những hạn mức bổ sung

1. Giới hạn request in-flight tổng theo service.
2. Giới hạn số bytes/payload đang chờ.
3. Deadline chung cho acquire + connect + request + response.
4. Bounded upstream producer queue/rejection.
5. `Channel.isWritable()` và `WRITE_BUFFER_WATER_MARK` cho outbound flow.
6. Max frame length và giới hạn response size.
7. Bounded worker executor, tránh blocking EventLoop.
8. Metrics cho latency, acquire wait, pending queue, unhealthy Channels, connect failures và release errors.

### AcquireTimeoutAction.NEW nguy hiểm khi yêu cầu hard cap

`NEW` có thể mở connection vượt `maxConnections` khi chờ quá lâu. Nếu backend có giới hạn connection nghiêm ngặt, chọn `FAIL` và trả overload đúng cách, không sử dụng `NEW` để “giải tỏa” queue rồi vô tình tạo bão kết nối.

## 20. Kiểm thử pooling bằng LocalChannel / LocalServerChannel

`EmbeddedChannel` phù hợp unit test logic handler và codec, nhưng **không thể thay thế hoàn toàn pool integration test** cần connect/close/reuse Channel.

Netty có `LocalServerChannel` và `LocalChannel` để tạo kết nối transport nội bộ, không phải socket TCP thật. Nhờ đó có thể kiểm thử `FixedChannelPool` mà không phụ thuộc DNS, cổng TCP và hệ điều hành.

### JUnit Jupiter: hai acquire, chỉ một lease được cấp ngay

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.DefaultEventLoopGroup;
import io.netty.channel.pool.AbstractChannelPoolHandler;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.channel.local.LocalAddress;
import io.netty.channel.local.LocalChannel;
import io.netty.channel.local.LocalServerChannel;
import io.netty.util.concurrent.Future;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FixedChannelPoolTest {
    @Test
    void nextAcquireWaitsUntilFirstChannelIsReleased() {
        DefaultEventLoopGroup loops = new DefaultEventLoopGroup(2);
        LocalAddress address = new LocalAddress(
            "pool-test-" + System.nanoTime());

        Channel server = null;
        FixedChannelPool pool = null;

        try {
            server = new ServerBootstrap()
                .group(loops)
                .channel(LocalServerChannel.class)
                .childHandler(new ChannelInboundHandlerAdapter())
                .bind(address)
                .syncUninterruptibly()
                .channel();

            Bootstrap client = new Bootstrap()
                .group(loops)
                .channel(LocalChannel.class)
                .remoteAddress(address);

            pool = new FixedChannelPool(
                client,
                new AbstractChannelPoolHandler() {
                    @Override
                    public void channelCreated(Channel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter());
                    }
                },
                1, // maxConnections
                1  // maxPendingAcquires
            );

            Channel first =
                pool.acquire().syncUninterruptibly().getNow();
            Future<Channel> second = pool.acquire();

            // Pool đang có một Channel được mượn.
            assertFalse(second.isDone());

            // Quan trọng: trả lease; không phải chỉ đóng Channel.
            pool.release(first).syncUninterruptibly();

            Channel next = second.syncUninterruptibly().getNow();
            assertSame(first, next); // Active idle Channel được dùng lại.
            pool.release(next).syncUninterruptibly();
        } finally {
            if (pool != null) {
                pool.closeAsync().syncUninterruptibly();
            }
            if (server != null) {
                server.close().syncUninterruptibly();
            }
            loops.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

**Lưu ý:** Đoạn test chạy `syncUninterruptibly()` trên thread JUnit, không phải EventLoop. Không bê cách chờ này vào `channelRead0`/`channelActive`. Test này minh họa thứ tự cấp phát/return; ở môi trường thực cần thêm timeout bảo vệ test runner khỏi treo vô hạn và kiểm thử các lỗi network riêng.

### Kiểm thử Channel đã đóng nhưng vẫn phải release

```java
Channel leased = pool.acquire().syncUninterruptibly().getNow();

// Đóng connection không tự giải phóng lease đã acquire.
leased.close().syncUninterruptibly();

// Hợp đồng pool vẫn yêu cầu release cả Channel đã đóng.
pool.release(leased).syncUninterruptibly();

// Acquire sau đó có thể tạo một Channel khác khỏe mạnh.
Channel replacement =
    pool.acquire().syncUninterruptibly().getNow();
pool.release(replacement).syncUninterruptibly();
```

Snippet thứ hai giả định `pool` cùng LocalChannel test fixture và chạy trên test thread. Sau đóng, Channel cũ bị loại; không assert chắc chắn identity của replacement bằng ID nào nếu pool có nhiều Channel khác còn idle.

## 21. EmbeddedChannel kiểm thử gì trong bài pooling?

`EmbeddedChannel` chạy các handler trong bộ nhớ, nhưng không tự tạo một `FixedChannelPool` có socket/transport đúng lifecycle.

Dùng nó cho:

- `LineBasedFrameDecoder` xử lý partial frame và nhiều frame;
- Response handler chỉ hoàn tất promise khi nhận đủ một message;
- State của request handler được clear trước release;
- Unsolicited/late response bị drop/đóng theo policy;
- Error/timeout path release ByteBuf;
- Outbound encoder tạo đúng bytes.

Một ví dụ frame test:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class PooledProtocolFramingTest {
    @Test
    void waitsForCompleteReplyBeforeBusinessCanFinish() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new LineBasedFrameDecoder(4096));

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "PO", StandardCharsets.UTF_8));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.copiedBuffer(
                "NG\n", StandardCharsets.UTF_8));

            ByteBuf frame = ch.readInbound();
            try {
                assertNotNull(frame);
                assertEquals("PONG",
                    frame.toString(StandardCharsets.UTF_8));
            } finally {
                if (frame != null) frame.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test này cho thấy lý do không thể release một request–response lease khi vừa nhận vài bytes: decoder còn chờ delimiter. Nó **không** chứng minh pool release đúng một lần; điều đó cần test có pool thật hoặc một test-double theo dõi lease state.

## 22. Pooling và HTTP/1.1, HTTP/2, WebSocket, TLS

### HTTP/1.1 keep-alive

Một TCP Channel có thể phục vụ nhiều request tuần tự. Nếu app dùng một lease cho một request thì **phải tiêu thụ hết HTTP response**, bao gồm body theo `Content-Length`, chunked transfer và protocol state, trước khi trả Channel. Một response còn dang dở làm request sau bị lệch dữ liệu.

HTTP pipelining/multiplexing là một thiết kế riêng; không tự trả Channel theo completion của header khi body chưa đủ.

### HTTP/2

Một TCP/TLS Channel có thể chứa nhiều concurrent streams. Nếu bạn giữ một Channel lease cho **một** request rồi giới hạn maxConnections=8, không tận dụng cơ chế multiplexing HTTP/2. Kiểm soát concurrency nên ở mức stream và negotiated `MAX_CONCURRENT_STREAMS`, còn connection pool giữ connection-level state.

### WebSocket hoặc custom stateful session

WebSocket sau upgrade thường là một phiên hai chiều kéo dài, không thích hợp với mượn/trả Channel ngắn cho mỗi message theo nghĩa ChannelPool thông thường. Các giao thức có server push hoặc subscriptions phải có owner lâu dài hoặc router có correlation rõ ràng.

### TLS và authentication

TLS handshake thường xảy ra lúc tạo Channel mới; reuse Channel giúp tránh handshake mỗi request. Tuy nhiên:

- `Channel.isActive()` không chứng minh TLS handshake future đã thành công;
- Pool không nên cấp Channel chưa qua handshake/authentication nếu business yêu cầu ready;
- Session/token có thể hết hạn khi connection đang idle;
- TLS SNI/hostname và certificate policy phải gắn với endpoint đúng;
- Không dùng cùng pool Channel cho các host/port/tenant có authentication khác nhau nếu protocol không hỗ trợ.

Pool là cơ chế vận chuyển; nó không tự giải quyết bảo mật identity/session.

## 23. ChannelPoolMap: nhiều endpoint cần nhiều pool

Khi ứng dụng gọi nhiều backend, không nên tạo một pool duy nhất rồi gửi request với nhiều hostname đến một socket đã connected. Một TCP Channel có remote endpoint cố định.

Một key thường gồm:

```text
(hostname, port, TLS policy, proxy config, tenant/session scope)
```

Netty cung cấp `AbstractChannelPoolMap` để quản lý pool theo key. Có thể dùng một `Map<EndpointKey, FixedChannelPool>` do service sở hữu nếu cần policy riêng, nhưng phải đóng **từng pool** khi endpoint/service ngừng hoạt động.

DNS thay IP không tự đổi Channel cũ; nếu hostname/backend chuyển địa chỉ, pool cần connection age/health/reconnect policy. Với TLS, không được tái sử dụng Channel đã xác thực hostname A cho hostname B chỉ vì chúng resolve cùng IP.

### Những điều không thuộc pool

- Chọn backend qua service discovery;
- Retry idempotent request;
- Distributed load balancing giữa nhiều host;
- Application-level correlation ID;
- Circuit breaker;
- Rate limiting theo người dùng.

Các cơ chế này có thể phối hợp với pool, nhưng không được coi `FixedChannelPool` là giải pháp tất cả.

## 24. Shutdown: stop, drain, close

Pool có lifecycle dài theo TCP client service. Một trình tự vận hành:

1. Đánh dấu service **stopping**, từ chối request/borrow mới.
2. Ngừng retry/reconnect và các producer sinh thêm requests.
3. Đợi hoặc hủy các request in-flight theo deadline; không trả Channel khi callback cũ còn có thể dùng nó.
4. Với request bị timeout/cancel mà trạng thái protocol không sạch, đóng Channel rồi **release lease**.
5. Đợi release futures hoàn tất để bộ đếm và queue trong pool được cập nhật.
6. Gọi `pool.closeAsync()` hoặc `pool.close()` theo API/phương án shutdown; đóng idle Channels và xử lý pending acquisitions theo contract.
7. Đóng resolver group (nếu service tự tạo), rồi shutdown EventLoopGroup.
8. Dọn worker executors, byte buffers và application pending state còn lại.

**Không gọi close/wait blocking trong EventLoop.** `pool.closeAsync()` cung cấp future để lifecycle manager ở thread khác theo dõi.

### Close pool không thay release lease

Ngay cả khi bạn dự định `pool.close()` sau đó, việc đã `acquire()` một Channel vẫn tạo nghĩa vụ release đúng một lần. Nếu service shutdown trong lúc còn borrowed Channel, cần phối hợp client-owned cancellation/cleanup; không trông chờ pool tự biết business requests nào chưa xong.

## 25. Metrics và troubleshooting

| Metric/triệu chứng | Giải thích có thể | Cần kiểm tra |
| --- | --- | --- |
| `acquiredChannelCount` tăng tới max và không giảm | Quên release hoặc lease sống quá lâu | Đường finally/completion, timeout/cancel |
| Acquire wait p99 cao | Backend chậm, pool nhỏ, response chậm | SLA, maxConnections, response latency |
| Too many pending acquires | Producer vượt capacity | Bounded upstream, maxPendingAcquires, fail fast |
| Nhiều kết nối mới | Pool không reuse, Channel unhealthy, server closes | Health checks, TCP keepalive, idle timeout |
| Response của A đến B | Trả Channel trước khi đủ reply | Framing, protocol state, request ID |
| `IllegalReferenceCountException` | Release ByteBuf sai owner | SimpleChannelInboundHandler/decoder, ByteBuf refCnt |
| Double release Channel | Nhiều callback cùng cleanup lease | Single completion guard |
| Memory tăng dù maxConnections nhỏ | Queue/upstream ByteBuf/pending messages vô hạn | Bound bytes/requests, not only sockets |
| TCP active nhưng app không ready | TLS/authentication chưa hoàn tất | Application health checker |
| Pool close rồi acquire vẫn xảy ra | Producer/retry chưa stop | Lifecycle gate/stop flags |
| TLS lỗi chỉ khi Channel reuse | Session/hostname/tenant mismatch | Pool key, TLS state, application auth |
| Latency cao khi handler pool callback | Blocking trong EventLoop | Loại bỏ I/O/blocking work khỏi callback |

### Debug theo thứ tự

1. Với mỗi `acquire()` success, ghi một lease ID nội bộ/timestamp.
2. Xác minh đúng một `pool.release(channel)` và đúng owner pool.
3. Phân biệt `channel.close()` với `pool.release()`.
4. Xác định mốc hoàn tất giao dịch: write hay full response?
5. Kiểm tra per-Channel state có sạch khi `channelReleased` không.
6. Đo acquire wait, TCP connect, TLS handshake, request latency riêng.
7. Đếm pending acquires/rejections/timeouts.
8. Kiểm tra Channel inactive/timeout/cancel có đường cleanup.
9. Xem server có đóng idle sockets hoặc có heartbeat/keepalive policy không.
10. Test thứ tự callback bất lợi, không chỉ happy path.

Đừng log toàn bộ payload nhạy cảm để debug pool. Nên log lease ID ẩn danh, Channel ID, endpoint, thời lượng và trạng thái health theo policy.

## 26. Những lỗi tư duy phổ biến

1. **“Socket đã close nên không cần trả pool.”** Sai: `ChannelPool` yêu cầu release cả Channel đã close.
2. **“SimpleChannelPool tự giới hạn kết nối.”** Sai: không áp hard concurrent cap.
3. **“FixedChannelPool(maxConnections=8) thì queue chờ mặc định cũng chỉ 8.”** Sai: cần cấu hình maxPendingAcquires riêng.
4. **“AcquireTimeoutAction.NEW giữ hard cap.”** Sai: có thể tạo Channel mới khi timeout.
5. **“Write future success là request đã xong.”** Sai nếu còn response.
6. **“Pool release tự release ByteBuf và pending promise.”** Sai: ownership khác.
7. **“Channel active là đã TLS/auth ready.”** Sai: chỉ health cơ bản.
8. **“channelCreated chạy lại mỗi lần acquire.”** Sai: chạy khi tạo Channel vật lý mới.
9. **“channelReleased có thể xóa mọi request đang chạy.”** Sai: borrower phải hoàn thành/abort đúng.
10. **“Gọi pool.close thay cho release borrower.”** Sai: phải phối hợp drain/release.
11. **“Cancel acquire thì không cần xem kết quả callback nữa.”** Sai: có thể có Channel đã cấp cần trả.
12. **“Một pool có thể share Channel cho nhiều host chỉ vì DNS trùng IP.”** Sai: endpoint/TLS/session policy khác.
13. **“Một Channel lease dùng được cho vô hạn concurrent responses không cần request ID.”** Sai: phải có multiplexing/correlation layer.
14. **“maxConnections giới hạn cả số pending ByteBuf.”** Sai: phải bound bytes/queues riêng.
15. **“Chờ `sync()` trong channelRead0 giúp code dễ hơn.”** Sai: block EventLoop, có thể deadlock.
16. **“Health checker sẽ phát hiện mọi lỗi protocol.”** Sai: `ACTIVE` chỉ nhìn `isActive`.
17. **“Trả Channel vào pool rồi còn có thể đóng nó vì timeout cũ.”** Sai: owner lease đã chuyển.
18. **“EmbeddedChannel chứng minh pool tạo TCP connections đúng.”** Sai: cần LocalChannel hoặc TCP integration test.
19. **“Có pool là không cần DNS TTL/reconnect.”** Sai: socket vẫn gắn IP lúc connect.
20. **“Release success nghĩa là server đã xử lý request.”** Sai: nó chỉ phản ánh bookkeeping pool.

## 27. Bài tập thực hành

### Bài A — Vẽ lease state machine

Vẽ sơ đồ từ `acquire pending` tới `acquired`, `writing`, `waiting response`, `returning` và `returned`. Đánh dấu các nhánh error/timeout/cancel và xác định đúng một đường `release`.

### Bài B — Simple vs Fixed dưới tải

Tạo 20 concurrent acquires trước khi release. So sánh `SimpleChannelPool` và `FixedChannelPool(maxConnections=4, maxPendingAcquires=8)`. Đếm số Channel mới, số pending và số acquire thất bại; không block EventLoop.

### Bài C — Close mà không release

Với FixedChannelPool maxConnections=1, acquire một Channel rồi close nhưng **chưa release**. Quan sát acquire thứ hai vẫn chờ/bị từ chối theo pool policy. Sau đó release Channel đã đóng và xác nhận tiến trình có thể tạo connection mới.

### Bài D — Ngăn double release

Tạo hai sự kiện timeout và response cùng xảy ra gần nhau. Bảo vệ bằng một completion guard và xác nhận `pool.release(ch)` được gọi đúng một lần.

### Bài E — Đúng thời điểm trả Channel

Viết request–response handler dùng `LineBasedFrameDecoder`. Gửi một frame PONG bị chia làm `"PO"` và `"NG\n"`. Chỉ hoàn tất response future và release Channel sau mảnh thứ hai.

### Bài F — Channel bẩn

Tạo một request timeout, server gửi response trễ. Thử trả Channel ngay và quan sát nguy cơ ghép nhầm; sửa bằng close trước release hoặc correlation ID với late-response handling.

### Bài G — Health checker tùy biến

Tạo attribute `READY_KEY` và chỉ đánh dấu ready sau application handshake. Đảm bảo Channel còn `isActive()` nhưng chưa ready bị loại hoặc chưa được cấp cho business.

### Bài H — Shutdown với requests in-flight

Có hai Channel borrowed, một Channel idle và ba pending acquires. Ngừng producer, drain/hủy requests theo deadline, trả các lease, closeAsync pool, shutdown EventLoopGroup. Kiểm tra không mất quyền sở hữu Channel hoặc ByteBuf.

### Câu hỏi tự đánh giá

1. `SimpleChannelPool` có giới hạn số Channel đồng thời không?
2. `FixedChannelPool` giới hạn gì, và `maxPendingAcquires` khác `maxConnections` thế nào?
3. `AcquireTimeoutAction.FAIL` và `NEW` có hậu quả gì?
4. Vì sao phải release cả Channel đã close?
5. Có được release một Channel khi write future success nhưng chưa có response không?
6. Sự khác nhau giữa `pool.release(channel)` và `byteBuf.release()`?
7. `ChannelPoolHandler.channelCreated` chạy khi nào?
8. Vì sao cài pipeline trong `channelCreated` khi dùng SimpleChannelPool?
9. `ChannelHealthChecker.ACTIVE` kiểm tra điều gì?
10. Vì sao TLS handshake thành công là một điều kiện readiness riêng?
11. Nếu caller cancel acquire mà acquire về sau success, phải làm gì?
12. Nếu response đến muộn sau timeout, vì sao Channel có thể bị nhiễm state?
13. Làm sao tránh double release do timeout và response cạnh tranh?
14. Khi FixedChannelPool giới hạn tám Channel, vẫn có thể OOM do đâu?
15. `LocalChannel` test được gì mà `EmbeddedChannel` không test được?
16. Khi service shutdown, pool.close() thay release lease được không?
17. Vì sao HTTP/2 thường nên quản lý concurrency theo stream?
18. Vì sao không share một Channel giữa hai host có TLS identity khác nhau?
19. `channelReleased` có thể tự động xem như đã hủy mọi request không?
20. Release future success chứng minh điều gì và không chứng minh điều gì?

## 28. Ghi nhớ

**Channel pool tiết kiệm chi phí tạo kết nối, nhưng cũng tạo ra một hợp đồng ownership.** `SimpleChannelPool` tái sử dụng Channel idle mà không giới hạn concurrent Channel; `FixedChannelPool` thêm giới hạn borrowed connections, pending acquire queue và timeout policy. Mỗi `acquire()` thành công phải có **đúng một** `pool.release(channel)` về **cùng pool**, **kể cả Channel đã đóng**. Một Channel chỉ được trả khi protocol state sạch và request tương ứng đã hoàn tất; với timeout hoặc lỗi có nguy cơ response đến muộn, **đóng rồi vẫn release** để pool discard.

Dùng `ChannelPoolHandler.channelCreated` để cấu hình pipeline, `channelAcquired`/`channelReleased` để theo dõi và kiểm tra state. `ChannelHealthChecker.ACTIVE` không tự xác minh TLS/authentication hay pending business reply. Giới hạn queue và bytes, theo dõi acquire wait, close pool sau khi drain leases, tránh blocking EventLoop, và kiểm thử cả handler-level bằng `EmbeddedChannel` lẫn pool-level bằng `LocalChannel` hoặc TCP thật.

## 29. Tài liệu API Netty

Các tài liệu Netty 4.1 dùng để đối chiếu contract chính thức:

- ChannelPool: https://netty.io/4.1/api/io/netty/channel/pool/ChannelPool.html
- ChannelPoolHandler: https://netty.io/4.1/api/io/netty/channel/pool/ChannelPoolHandler.html
- ChannelHealthChecker: https://netty.io/4.1/api/io/netty/channel/pool/ChannelHealthChecker.html
- SimpleChannelPool: https://netty.io/4.1/api/io/netty/channel/pool/SimpleChannelPool.html
- FixedChannelPool: https://netty.io/4.1/api/io/netty/channel/pool/FixedChannelPool.html
- FixedChannelPool.AcquireTimeoutAction: https://netty.io/4.1/api/io/netty/channel/pool/FixedChannelPool.AcquireTimeoutAction.html

Lưu ý API/chi tiết constructor có thể khác giữa các phiên bản Netty 4.1.x. Với hệ thống production, khóa version dependency và kiểm tra JavaDoc đúng version, đồng thời bổ sung kiểm thử networking/shutdown của chính ứng dụng.

