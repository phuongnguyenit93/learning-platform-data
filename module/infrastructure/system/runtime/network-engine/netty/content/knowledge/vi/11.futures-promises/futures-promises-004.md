# sync, await và tác động của chờ đồng bộ

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta học xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP; thực hành quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và **tránh chặn event loop**. Chương **Future và Promise** giải thích cách ứng dụng biết thao tác I/O đã hoàn tất hay chưa.

Bài này tập trung vào hai phương thức dễ dùng sai: **`sync()` và `await()`**. Chúng giúp một thread **đợi** một `Future` hoàn tất, nhưng khi dùng trong callback xử lý I/O của Netty, sự chờ đợi đó có thể làm hệ thống đình trệ hoặc gây deadlock. Muốn thiết kế hệ thống bất đồng bộ đúng, chúng ta cần hiểu rõ sự khác nhau giữa việc **khởi tạo thao tác**, **đợi hoàn tất**, **quan sát kết quả** và **tiếp tục công việc mà không block**.

> **Nguyên tắc xuyên suốt:** `sync()`/`await()` có thể hợp lý tại ranh giới `main`, một bài test hoặc một thread điều phối được phép chờ. Trong các callback chạy trên `EventLoop`, hãy ưu tiên `addListener(...)`, task bất đồng bộ và state machine. **Một API trả về Future không có nghĩa ứng dụng được phép chờ Future đó từ bất kỳ thread nào.**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `io.netty.util.concurrent.Future<V>`, `Promise<V>`, `ChannelFuture` và `ChannelPromise` trong Netty.
2. Giải thích chính xác `sync()`, `await()`, `syncUninterruptibly()` và `awaitUninterruptibly()`.
3. Hiểu rằng `await(timeout)` trả về trạng thái **đã hoàn tất hay chưa**, không phải kết quả thành công của I/O, và timeout chờ **không tự hủy** thao tác.
4. Xử lý failure/cancellation qua `isDone()`, `isSuccess()`, `cause()` và listener.
5. Nhận diện nguy cơ starvation/deadlock nếu chờ một Future trong chính EventLoop cần hoàn tất Future đó.
6. Viết server/client Netty NIO và đợi khởi tạo có kiểm soát trong `main`, nhưng không chặn handler.
7. Thay các thao tác chờ đồng bộ trong handler bằng `ChannelFutureListener` và `Promise` theo mô hình callback.
8. Thiết kế timeout, shutdown, retry, backpressure, TLS handshake và bài test với `EmbeddedChannel` mà không đánh mất ownership của `ByteBuf`.

## 2. Future và Promise không phải hai cách gọi giống nhau

**`Future<V>`** biểu diễn kết quả của một công việc có thể **chưa hoàn tất**, **thành công**, **thất bại** hoặc **bị hủy**. Người tiêu thụ Future quan tâm đến trạng thái và kết quả của công việc.

**`Promise<V>`** mở rộng Future, đồng thời cung cấp API để **chủ sở hữu công việc** chủ động thông báo kết quả, ví dụ `trySuccess(value)` hoặc `tryFailure(cause)`. Điều này giúp ghép nhiều sự kiện bất đồng bộ thành một kết quả duy nhất.

Trong Netty:

| Kiểu | Gắn với công việc nào? | Ai hoàn tất? |
|---|---|---|
| `Future<V>` | Tác vụ bất đồng bộ tổng quát trả một giá trị kiểu `V` | Executor hoặc một `Promise<V>` tương ứng |
| `Promise<V>` | Future có thể được hoàn tất bằng API của người sản xuất | Thành phần nắm quyền quyết định success/failure |
| `ChannelFuture` | Kết quả của thao tác liên quan Channel như `bind`, `connect`, `write`, `close` | Netty transport/pipeline |
| `ChannelPromise` | Promise gắn với một Channel, thường dùng trong outbound operations | Handler/transport khi hoàn tất thao tác |

```mermaid
flowchart LR
    A["Netty API / producer"] --> B["Asynchronous operation"]
    B --> C["Future: pending"]
    C --> D["success"]
    C --> E["failure"]
    C --> F["cancelled (nếu được phép)"]
    C -. "addListener" .-> G["Callback khi hoàn tất"]
    H["Promise: trySuccess / tryFailure"] -. "hoàn tất" .-> C
```

**Future không có nghĩa operation chắc chắn thành công.** Một lời gọi `bootstrap.connect(...)` có thể trả về `ChannelFuture` hợp lệ ngay, nhưng sau đó Future hoàn tất với `ConnectException` hoặc `ConnectTimeoutException`. Ngược lại, thao tác `writeAndFlush(...)` có thể thành công ở tầng Netty mà peer vẫn chưa xử lý message ở tầng ứng dụng.

### Thao tác I/O bất đồng bộ không đồng nghĩa phản hồi nghiệp vụ

Giả sử client thực hiện:

```java
ChannelFuture writeFuture = channel.writeAndFlush(message);
```

Khi `writeFuture.isSuccess() == true`, Netty đã hoàn tất thao tác ghi theo hợp đồng transport/pipeline. Điều đó **không chứng minh** server đã đọc, giải mã, xác thực hoặc commit nghiệp vụ. Nếu ứng dụng cần chắc chắn peer xử lý, thiết kế ACK/response tương quan bằng request ID và một Future/Promise **tầng nghiệp vụ** riêng.

## 3. Bảng API quan trọng của Netty Future

| API | Trả lời câu hỏi | Điểm cần thận trọng |
|---|---|---|
| `isDone()` | Công việc đã hoàn tất ở một trạng thái cuối chưa? | `true` có thể là success, failure hoặc cancellation |
| `isSuccess()` | Công việc đã thành công chưa? | `false` khi pending hoặc thất bại |
| `cause()` | Nguyên nhân lỗi là gì? | Chỉ diễn giải cùng `isDone()/isSuccess()`; không thay thế kiểm tra cancellation |
| `isCancelled()` | Future đã bị hủy chưa? | Không phải mọi thao tác I/O đều có thể hủy ở mọi thời điểm |
| `getNow()` | Có thể lấy kết quả ngay mà không block không? | Giá trị có thể `null`; không dùng nó thay `isSuccess()` |
| `addListener(...)` | Đăng ký callback khi Future hoàn tất | Callback phải ngắn, tránh blocking và xử lý exception |
| `removeListener(...)` | Bỏ listener đã đăng ký nếu còn phù hợp | Không tự hủy operation |
| `await()` | Chờ **tới khi** Future hoàn tất | Chặn thread gọi, có thể ném `InterruptedException` |
| `await(timeout, unit)` | Chờ tối đa một khoảng thời gian | Trả boolean **đã hoàn tất**, không báo success |
| `sync()` | Chờ Future hoàn tất và lan truyền lỗi nếu operation thất bại | Chặn thread, không được dùng trên EventLoop phụ thuộc Future |
| `awaitUninterruptibly()` | Chờ hoàn tất không thoát vì interrupt trong lúc đợi | Có thể trì hoãn shutdown, không dùng như default |
| `syncUninterruptibly()` | Chờ và lan truyền lỗi, không thoát vì interrupt trong lúc đợi | Có thể kéo dài việc chặn; chỉ dùng khi có lý do rõ |

`ChannelFuture` trả về chính kiểu Future gắn với Channel nên các chuỗi như `bootstrap.bind(...).sync().channel()` thường xuất hiện trong ví dụ Netty. Đó là **mã khởi động đồng bộ có chủ đích** trong thread `main`; không phải một pattern để bê nguyên vào `channelRead(...)`.

## 4. `sync()`: chờ và lan truyền nguyên nhân thất bại

`future.sync()` có hai hành vi chính:

1. **Chặn** thread gọi cho đến khi Future hoàn tất.
2. Nếu tác vụ thất bại, Netty **lan truyền nguyên nhân** tới caller theo cơ chế exception của Future; nếu thành công, lời gọi trả về Future.

Ví dụ cho TCP server trong thread khởi động:

```java
ChannelFuture bindFuture = serverBootstrap.bind("127.0.0.1", 8080);

// Chỉ sử dụng ở main / thread quản lý riêng.
Channel listener = bindFuture.sync().channel();
System.out.println("Server listening: " + listener.localAddress());
```

Nếu port bị chiếm, `sync()` không trả về như thành công mà báo lỗi. Caller cần có `try/finally` để đóng tài nguyên do nó sở hữu, kể cả khi bind không thành công.

### sync không phải thao tác tạo kết quả

Sai về tư duy:

```text
bind() -> server đã chạy thành công -> sync() chỉ để ghi log
```

Đúng:

```text
bind() -> nhận một ChannelFuture, bind có thể còn pending
sync() -> thread hiện tại chờ outcome:
          - success => tiếp tục
          - failure => exception báo nguyên nhân
```

Nếu application cần được **khởi động có điều kiện**, chờ trong thread `main` có thể làm luồng startup dễ đọc. Nhưng nếu code đang nằm trong callback EventLoop, chờ đồng bộ có thể ngăn chính EventLoop tiến hành bind/connect/write/close hoặc phục vụ các Channel khác.

### sync không trả về giá trị nghiệp vụ

Đối với `ChannelFuture`, `sync()` không tạo response từ server. Ví dụ `channel.writeAndFlush(request).sync()` chỉ chờ hoàn tất write. Nó **không chờ** peer trả response, cũng **không tự chờ** TLS handshake hoặc ACK nghiệp vụ.

## 5. `await()`: chờ nhưng không tự ném lỗi operation

`await()` chờ Future hoàn tất, nhưng **khác `sync()` ở điểm quan trọng**: nếu công việc thất bại, `await()` không tự lan truyền `cause()` như `sync()`. Ứng dụng phải **tự xem trạng thái**.

```java
ChannelFuture connectFuture =
    bootstrap.connect("127.0.0.1", 8080);

// Chỉ chờ ở main / thread được phép blocking.
connectFuture.await();

if (connectFuture.isSuccess()) {
    Channel channel = connectFuture.channel();
    System.out.println("TCP connected: " + channel.remoteAddress());
} else if (connectFuture.isCancelled()) {
    System.err.println("Connect was cancelled");
} else {
    System.err.println("Connect failed: " + connectFuture.cause());
}
```

Nếu bỏ kiểm tra `isSuccess()` và đi thẳng vào gửi dữ liệu, code có thể sử dụng một Channel không hoạt động. Điều này hay xảy ra khi người viết chuyển từ `sync()` sang `await()` nhưng vẫn giữ tư duy “không ném exception nghĩa là thành công”.

### So sánh nhanh

| Tình huống | `sync()` | `await()` |
|---|---|---|
| Future còn pending | Chặn thread cho đến khi hoàn tất | Chặn thread cho đến khi hoàn tất |
| Future thành công | Trả về Future | Trả về Future |
| Future thất bại | Lan truyền nguyên nhân thất bại | Trả về Future; **phải tự kiểm tra `isSuccess()/cause()`** |
| Thread chờ bị interrupt | Bản interruptible có thể ném `InterruptedException` | Bản interruptible có thể ném `InterruptedException` |
| Có thể gọi trong EventLoop để chờ một operation sẽ hoàn tất trên chính loop? | **Không** | **Không** |
| Gây blocking khi Future đã hoàn tất? | Không cần đợi thêm, nhưng vẫn nên dùng listener cho cấu trúc callback | Không cần đợi thêm, nhưng vẫn nên dùng listener |

Thực tế, cả hai đều **là API chờ đồng bộ**. Tên `await` nghe có vẻ “async” nhưng không giống `await` trong một số ngôn ngữ dùng coroutine. Trong Netty Java, `Future.await()` **chặn thread hiện tại** cho đến khi hoàn tất hoặc điều kiện timeout/interrupt của overload tương ứng xảy ra.

## 6. `await(timeout)` và cái bẫy lớn: true không phải success

Netty có overload `await(long timeout, TimeUnit unit)`, trả về boolean:

- `true`: Future **đã hoàn tất** trong khoảng chờ, kể cả khi hoàn tất **thất bại hoặc bị hủy**.
- `false`: Future **chưa hoàn tất** khi hết thời gian chờ.
- Lời gọi **không tự hủy** I/O và **không tự biến** Future thành thất bại chỉ vì thread gọi đã đợi hết thời gian.

Ví dụ đúng:

```java
ChannelFuture connectFuture =
    bootstrap.connect("192.0.2.10", 443);

boolean completed = connectFuture.await(2, TimeUnit.SECONDS);

if (!completed) {
    System.err.println("Local wait budget exhausted");

    // connectFuture có thể VẪN còn pending.
    // Chọn cancel/close theo chính sách, không để task mồ côi.
    connectFuture.channel().close();
} else if (connectFuture.isSuccess()) {
    System.out.println("Connected");
} else if (connectFuture.isCancelled()) {
    System.err.println("Cancelled");
} else {
    System.err.println("Failed: " + connectFuture.cause());
}
```

Địa chỉ `192.0.2.10` thuộc dải dành cho tài liệu; đoạn trên là **minh họa cách kiểm tra outcome**, không yêu cầu kết nối ngoài mạng khi học.

**Vẫn chỉ dùng đoạn chờ trên thread được phép block.** Nếu muốn đặt deadline trong EventLoop, dùng scheduled task + future listener, không dùng `await(timeout)` trong handler.

### Timeout chờ, timeout connect và timeout nghiệp vụ là ba thứ khác nhau

| Cơ chế | Đo điều gì? | Có tự dừng thao tác không? |
|---|---|---|
| `future.await(2, SECONDS)` | Thread gọi chờ tối đa 2 giây xem Future có hoàn tất hay chưa | **Không**, chỉ hết thời gian đợi cục bộ |
| `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Giới hạn thời gian kết nối TCP theo Netty transport | Khi hết hạn Netty báo connect failure theo cơ chế của nó |
| `SslHandler` handshake timeout/future | Bắt tay TLS đã hoàn tất hay lỗi? | Theo chính sách TLS handler |
| Response timeout của ứng dụng | Request gửi đi nhưng chưa nhận response nghiệp vụ | Ứng dụng phải đánh dấu request timeout và cleanup |
| Deadline tổng | Ngân sách thời gian DNS + TCP + TLS + request | Cần triển khai phối hợp/cancellation xuyên các giai đoạn |

Giả sử `await(2s)` trả về `false` nhưng ngay sau đó Netty kết nối thành công. Nếu không có logic close/cancel/check generation, ứng dụng có thể tạo một connection **không ai quản lý**. Ngược lại, chỉ gọi `cancel()` mà không kiểm tra kết quả cũng không đủ: cancellation không được đảm bảo khả dụng cho mọi trạng thái operation.

### Race khi timeout và completion đến sát nhau

Có thể xảy ra:

```text
t = 2000ms    await(timeout) trả false
t = 2001ms    connect Future thành công trên EventLoop
t = 2002ms    thread khác yêu cầu close
```

Vì vậy, timeout nên chuyển state machine sang `TIMED_OUT`, hủy/đóng Channel thích hợp và khiến callback **kiểm tra trạng thái hiện hành** trước khi sử dụng connection. Các operation cũ cần id/generation để không làm ảnh hưởng lần reconnect mới.

## 7. `syncUninterruptibly()` và `awaitUninterruptibly()`

Các biến thể `Uninterruptibly` chờ hoàn tất **mà không thoát khỏi việc chờ chỉ vì thread bị interrupt**. Chúng có thể hữu ích ở một số đoạn shutdown/cleanup có kiểm soát, nhưng đồng thời làm ứng dụng khó phản ứng nhanh với yêu cầu dừng.

| API | Chặn? | Có lan truyền lỗi operation? | Có thể chờ đến khi hoàn tất dù bị interrupt? |
|---|---|---|---|
| `sync()` | Có | Có | Không, có thể ném `InterruptedException` |
| `await()` | Có | Không | Không, có thể ném `InterruptedException` |
| `syncUninterruptibly()` | Có | Có | Có |
| `awaitUninterruptibly()` | Có | Không | Có |

Đừng dùng `Uninterruptibly` như cách “sửa” mọi exception `InterruptedException`. Khi thread của ứng dụng được yêu cầu dừng, interrupt là tín hiệu điều khiển quan trọng; code thường nên **phản ứng**, khôi phục interrupt status nếu bắt exception và không thể ném tiếp, hoặc tuân theo chính sách shutdown.

```java
try {
    future.await(); // Trên một thread cho phép chờ.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Hủy hoặc chuyển giao cleanup theo chính sách ứng dụng.
    return;
}
```

Đoạn này là trích đoạn trong một method trả `void`; `future` đã được khai báo trước đó. Cấm sử dụng cách chờ này trong handler EventLoop, dù bản interruptible hay uninterruptible.

## 8. Vì sao chờ trong EventLoop nguy hiểm?

Trong Netty NIO, mỗi `EventLoop` thực thi callback I/O và task trên thread của nó. Một EventLoop có thể phục vụ **nhiều Channel**. Nếu callback chặn thread, tất cả Channel dùng chung EventLoop đều bị trì hoãn.

```mermaid
sequenceDiagram
    participant C as TCP Channel A
    participant E as EventLoop #1
    participant F as ChannelFuture
    participant B as TCP Channel B
    C->>E: channelRead(A)
    E->>F: writeAndFlush(response)
    E->>F: sync() / await() chờ hoàn tất
    Note over E,F: EventLoop bị chặn, không thể xử lý I/O/task cần thiết
    B->>E: channelRead(B) chờ được xử lý
    Note over E,B: Callback của B bị trì hoãn
```

Nếu Future đang được chờ **phải được hoàn tất nhờ thao tác chạy trên chính EventLoop đó**, một vòng phụ thuộc hình thành:

```text
EventLoop phải hoàn tất I/O -> Future hoàn tất
       ^                           |
       |                           v
       +------ handler đang chờ sync/await
```

Đây là **deadlock** hoặc tình trạng gần tương tự tùy implementation. Netty có cơ chế phát hiện một số trường hợp chờ Future chưa hoàn tất trên EventLoop, thường ném `BlockingOperationException` thay vì để thread chờ vô hạn. **Đừng coi exception đó là lý do để tắt phát hiện deadlock**: nguyên nhân thiết kế vẫn là gọi API blocking trong execution context không được phép block.

### Chặn EventLoop còn có thể xảy ra mà không gọi sync/await

`Thread.sleep(...)`, `Future.get(...)` của Java, gọi REST/DB đồng bộ, `CountDownLatch.await(...)`, locks dài hoặc chạy CPU nặng trong handler đều có thể gây starvation. Dù Future là Netty hay `CompletableFuture`, phải nhìn **thread đang chờ** và nơi **công việc được hoàn tất**.

**Không có bảo đảm một callback ghi trong pipeline chỉ ảnh hưởng chính Channel của nó.** Nếu EventLoop bị chặn, các Channel khác dùng cùng thread cũng phải chờ lượt.

## 9. Anti-pattern: sync/await trong channelRead

Đoạn code sau có vẻ dễ hiểu nhưng **sai kiến trúc**:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // KHÔNG COPY làm production code:
    ChannelFuture written = ctx.writeAndFlush(msg);

    try {
        written.sync(); // Chặn EventLoop nếu write Future chưa done.
        System.out.println("Write done");
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        ctx.close();
    }
}
```

Handler sử dụng `ChannelInboundHandlerAdapter` nên việc gọi `writeAndFlush(msg)` chuyển quyền sở hữu message sang outbound pipeline. Code minh họa sai **ở hành vi chờ**, không phải vì nhất thiết thiếu `release` ở nhánh ghi thành công. Với lỗi của write, ownership còn phụ thuộc pipeline; không nên tự `release` cùng message sau khi đã bàn giao.

**Sửa bằng listener:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ChannelFuture written = ctx.writeAndFlush(msg);

    written.addListener((ChannelFutureListener) result -> {
        if (!result.isSuccess()) {
            System.err.println("Write failure: " + result.cause());
            result.channel().close();
        }
    });

    // Hàm trả về ngay; EventLoop tiếp tục phục vụ sự kiện khác.
}
```

Điểm khác biệt:

- `writeAndFlush(...)` không buộc thread hiện tại đợi transport.
- `addListener(...)` chỉ đăng ký logic chạy **khi Future hoàn tất**.
- Listener phải xử lý nhanh, tránh `Thread.sleep`, blocking database hoặc gọi `sync()` lên Future khác cần cùng EventLoop.
- Nếu cần báo kết quả cho một Future nghiệp vụ, dùng `Promise`/state machine thay vì chặn handler.

### Callback cũng cần xử lý lỗi

Không nên viết:

```java
written.addListener(result -> {
    // Mặc định mọi thứ đều ổn -> sai.
    replyToCaller();
});
```

Nếu Future thất bại, `replyToCaller()` có thể báo thành công sai. Phải kiểm tra `result.isSuccess()` hoặc truyền `cause()` cho ứng dụng theo chính sách. `replyToCaller` trong đoạn trên là hàm minh họa do ứng dụng định nghĩa.

## 10. Khi nào `sync()` được dùng hợp lý?

Có những đoạn code **chủ ý đồng bộ** để khởi động/hủy tài nguyên từ một thread được phép chờ. Ví dụ:

```java
public static void main(String[] args) throws InterruptedException {
    EventLoopGroup boss = new NioEventLoopGroup(1);
    EventLoopGroup workers = new NioEventLoopGroup();

    try {
        Channel listener = new ServerBootstrap()
            .group(boss, workers)
            .channel(NioServerSocketChannel.class)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast(new MyServerHandler());
                }
            })
            .bind("127.0.0.1", 8080)
            .sync()             // Trong main, trước khi dùng listener.
            .channel();

        listener.closeFuture().sync(); // main chờ yêu cầu dừng.
    } finally {
        workers.shutdownGracefully().syncUninterruptibly();
        boss.shutdownGracefully().syncUninterruptibly();
    }
}
```

`MyServerHandler` là handler phải do ứng dụng cung cấp. Ví dụ thể hiện **vị trí được phép chờ**, chưa phải server hoàn chỉnh và không có signal shutdown; muốn chương trình dừng phải có cơ chế đóng listener.

### Điều kiện để chờ đồng bộ hợp lý

1. Thread gọi **không** phải EventLoop đang được yêu cầu phục vụ Future đó.
2. Lý do chờ rõ ràng: startup barrier, test integration, main shutdown.
3. Có xử lý lỗi khi `sync()` ném, hoặc kiểm tra `isSuccess()/cause()` sau `await()`.
4. Có ngân sách thời gian thích hợp cho mỗi giai đoạn; không đợi vô hạn khi nghiệp vụ cần deadline.
5. Có quản lý ownership của `Channel`, `EventLoopGroup` và task nếu Future lỗi.
6. Các Channel khác dùng group chung không bị tắt vì một kết nối đơn lẻ thất bại.

**Đừng biến ví dụ `main` thành handler.** Đoạn `listener.closeFuture().sync()` là cách giữ tiến trình server sống bằng cách chờ **từ main**; nếu chuyển nó vào `channelActive(...)`, server sẽ gặp rủi ro chặn EventLoop.

## 11. Ví dụ hoàn chỉnh: sync và await đúng chỗ trong TCP Echo

Ví dụ sau sử dụng API **Netty 4.1.x** và Java NIO transport. Tất cả những lần chờ đồng bộ nằm trong `main`; các handler sử dụng `ChannelFutureListener`. Chương trình tạo một TCP server và một TCP client trên loopback trong cùng JVM.

Giao thức: mỗi message là một dòng UTF-8 kết thúc bằng `\n`. `LineBasedFrameDecoder` phục hồi ranh giới message; `StringDecoder`/`StringEncoder` chuyển đổi giữa byte và chuỗi. Server Echo phản hồi `echo: hello`.

Tạo `SyncAwaitEchoDemo.java`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SyncAwaitEchoDemo {
    private SyncAwaitEchoDemo() {}

    private static void addCodec(SocketChannel channel) {
        channel.pipeline()
            .addLast(new LineBasedFrameDecoder(256))
            .addLast(new StringDecoder(CharsetUtil.UTF_8))
            .addLast(new StringEncoder(CharsetUtil.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup serverWorkers = new NioEventLoopGroup(1);
        EventLoopGroup clientWorkers = new NioEventLoopGroup(1);

        Channel listener = null;
        Channel client = null;
        CountDownLatch gotReply = new CountDownLatch(1);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, serverWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        addCodec(ch);
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String msg) {
                                    ctx.writeAndFlush("echo: " + msg + "\n")
                                        .addListener((ChannelFutureListener) f -> {
                                            if (!f.isSuccess()) {
                                                f.channel().close();
                                            }
                                        });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    System.err.println("Server error: " + error);
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // sync(): trong main; ném lỗi khi bind thất bại.
            listener = server.bind("127.0.0.1", 0)
                .sync()
                .channel();

            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();
            System.out.println("Server port=" + port);

            Bootstrap bootstrap = new Bootstrap()
                .group(clientWorkers)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        addCodec(ch);
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String reply) {
                                    System.out.println("Client got: " + reply);
                                    gotReply.countDown();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    System.err.println("Client error: " + error);
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // await(): chỉ chờ ở main, phải tự kiểm tra success/failure.
            ChannelFuture connected =
                bootstrap.connect("127.0.0.1", port);
            connected.await();

            if (!connected.isSuccess()) {
                throw new IllegalStateException(
                    "TCP connect failed", connected.cause()
                );
            }
            client = connected.channel();

            // sync(): chờ write hoàn tất từ main, KHÔNG phải ACK nghiệp vụ.
            client.writeAndFlush("hello\n").sync();

            // CountDownLatch dùng trong main để demo chờ response nghiệp vụ.
            if (!gotReply.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("No echo reply in time");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clientWorkers.shutdownGracefully().syncUninterruptibly();
            serverWorkers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Đầu ra minh họa:

```text
Server port=49153
Client got: echo: hello
```

Port do hệ điều hành tự cấp sẽ thay đổi giữa các lần chạy.

**Tại sao đoạn demo đúng về vị trí chờ?**

- `bind(...).sync()` và `connectFuture.await()` chạy trong **`main`**, không chạy trong handler xử lý Channel.
- Sau `await()`, chương trình **kiểm tra `connected.isSuccess()`** và ném lỗi rõ ràng nếu connect thất bại.
- `client.writeAndFlush(...).sync()` trong `main` chờ hoàn tất write; **phản hồi ứng dụng** được đợi riêng bằng `CountDownLatch`.
- Mọi `channelRead0` và `exceptionCaught` đều **không** gọi API blocking.
- `StringEncoder` đứng trước handler nghiệp vụ để `ctx.writeAndFlush(String)` đi qua outbound encoder đúng chiều.
- Mỗi accepted TCP child có pipeline/handler riêng. Đây không phải ví dụ gửi vô hạn, nên chưa triển khai producer backpressure cho luồng tải lớn.
- `finally` đóng client, listener và groups. Việc đóng child còn sống của server thực tế cần một chính sách shutdown riêng nếu chương trình có nhiều client tồn tại lâu.

**Giới hạn:** chương trình dành cho học tập, không kiểm tra TLS, xác thực, timeout chi tiết từng request, các trường hợp peer gửi frame không hợp lệ hay độ bền ACK. Một tích hợp sản xuất cần connection manager và lifecycle đầy đủ.

## 12. Thay blocking bằng listener trong ứng dụng thực

Một service client có thể cần kết nối tới remote, gửi message rồi trả kết quả cho tầng gọi. Cấu trúc bất đồng bộ:

```java
ChannelFuture connected = bootstrap.connect(host, port);

connected.addListener((ChannelFutureListener) connectResult -> {
    if (!connectResult.isSuccess()) {
        reportConnectFailure(connectResult.cause());
        connectResult.channel().close();
        return;
    }

    Channel channel = connectResult.channel();

    ChannelFuture written = channel.writeAndFlush(outboundMessage);
    written.addListener((ChannelFutureListener) writeResult -> {
        if (writeResult.isSuccess()) {
            onWriteAcceptedByTransport(channel);
        } else {
            onWriteFailed(writeResult.cause());
            channel.close();
        }
    });
});
```

Các tên `bootstrap`, `host`, `port`, `outboundMessage`, `reportConnectFailure`, `onWriteAcceptedByTransport` và `onWriteFailed` là biến/hàm do ứng dụng định nghĩa; đây là trích đoạn mô tả flow, **không phải class Java hoàn chỉnh**.

**Lưu ý ownership của `outboundMessage`:** nếu message là `ByteBuf`, lời gọi `writeAndFlush(...)` chuyển quyền sở hữu tới outbound pipeline. Khi connect thất bại **trước khi write**, buffer có thể vẫn thuộc ứng dụng và phải được release nếu không dùng nữa. Không vừa chuyển buffer vào pipeline vừa tự release lại cùng quyền sở hữu.

### Listener được gọi ở đâu?

`ChannelFutureListener` được Netty điều phối theo executor liên quan đến Future/Channel. Không nên suy rằng callback luôn chạy trong thread `main` đã đăng ký listener. Và mặc dù Netty giúp thực thi listener đúng execution context của nó, **không tự suy rằng mọi callback của các loại Future khác nhau đều cùng một executor**.

Khi listener cập nhật state mutable thuộc một handler đã được gắn `EventExecutorGroup` riêng, dùng **`ctx.executor().execute(...)`** để đưa cập nhật về đúng owner context theo thiết kế. Nếu state thuộc Channel EventLoop, dùng **`channel.eventLoop().execute(...)`** khi Channel đã đăng ký và group còn hoạt động.

### Tránh callback quá dài

`addListener(...)` giải quyết **blocking wait**, không tự biến code bên trong callback thành bất đồng bộ. Nếu callback thực hiện một truy vấn DB blocking dài, EventLoop vẫn bị chiếm. Offload công việc blocking sang executor phù hợp với **queue hữu hạn**, và chuyển immutable result về owner executor khi hoàn thành.

## 13. Promise để biểu diễn kết quả nghiệp vụ thay vì chờ write Future

Giả sử bạn phải xử lý một yêu cầu qua nhiều bước bất đồng bộ: gửi message, đợi phản hồi khớp request ID và timeout nếu không có phản hồi. Chỉ `ChannelFuture` của write là chưa đủ. Một `Promise<Response>` (hoặc một abstraction khác tương đương) có thể đại diện cho **kết quả nghiệp vụ**.

### Producer hoàn tất, consumer đăng ký listener

Ví dụ tối giản với `Promise<String>` trên một `EventExecutor`:

```java
// Đoạn này chạy ở một EventExecutor đã tồn tại.
Promise<String> response = ctx.executor().newPromise();

response.addListener(done -> {
    if (done.isSuccess()) {
        System.out.println("Business result: " + done.getNow());
    } else if (done.isCancelled()) {
        System.out.println("Business operation cancelled");
    } else {
        System.err.println("Business error: " + done.cause());
    }
});

// Khi xử lý nghiệp vụ hoàn tất, có thể ở callback thích hợp:
boolean accepted = response.trySuccess("ACK request-42");
// Nếu Promise đã timeout/cancel trước đó, accepted có thể là false.
```

Cần import `io.netty.util.concurrent.Promise`. `ctx` là `ChannelHandlerContext` đã tồn tại. Trong mã thực, completion cần được tuần tự hóa với request state và xác minh response thực sự khớp request ID, không đánh dấu thành công chỉ vì write future success.

### `setSuccess` khác `trySuccess`

| API Promise | Hành vi khi Promise chưa hoàn tất | Khi Promise đã hoàn tất |
|---|---|---|
| `setSuccess(value)` | Đặt success | Có thể ném `IllegalStateException` nếu đã completed |
| `trySuccess(value)` | Đặt success, trả `true` | Trả `false`, không ghi đè kết quả |
| `setFailure(cause)` | Đặt failure | Có thể ném lỗi khi đã completed |
| `tryFailure(cause)` | Đặt failure, trả `true` | Trả `false` |
| `setUncancellable()` | Ngăn cancellation theo hợp đồng nếu phù hợp | Không thay thế state machine/timeouts của ứng dụng |

Trong hệ thống có race giữa timeout và response, `trySuccess`/`tryFailure` hữu ích để bảo đảm **một operation chỉ có một terminal outcome**. Tuy nhiên, Promise chỉ giúp quyết định **terminal state** của Future; nó **không tự cancel** công việc DB/HTTP/worker còn chạy và không tự dọn `ByteBuf` hay map request còn giữ.

### Promise và pending requests

Kiến trúc thường gặp:

```text
Client request:
    requestId = nextId
    pending[requestId] = Promise<Response>
    write requestId + payload
    schedule response timeout

On inbound response:
    read requestId
    remove pending[requestId]
    trySuccess(response)

On timeout:
    remove pending[requestId]
    tryFailure(timeout)

On channelInactive:
    fail all pending promises
    release owned buffers
    clear state
```

**Quyền sở hữu `pending` cần rõ:** nếu map thuộc Channel EventLoop, cả timeout task và inbound handler phải sửa map trên cùng executor; callback từ worker pool cần gửi command về owner. Một Promise hoàn tất không tự xác nhận rằng client phía bên kia còn hoạt động, và timeout không thể biến kết quả đến muộn thành phản hồi hợp lệ.

## 14. Scheduled timeout không chặn EventLoop

Thay vì `await(5, TimeUnit.SECONDS)` ngay trong handler, có thể sử dụng scheduled task và Promise:

```java
Promise<String> reply = ctx.executor().newPromise();

ScheduledFuture<?> timeoutTask = ctx.executor().schedule(
    () -> reply.tryFailure(
        new TimeoutException("Reply not received within deadline")
    ),
    5,
    TimeUnit.SECONDS
);

reply.addListener(completed -> {
    timeoutTask.cancel(false);

    if (completed.isSuccess()) {
        sendResultToCaller(completed.getNow());
    } else {
        handleFailure(completed.cause());
    }
});

// Sau này, khi handler nhận đúng response tương quan:
reply.trySuccess("response-for-request");
```

Cần imports `Promise`, `ScheduledFuture`, `TimeoutException`, `TimeUnit`; `sendResultToCaller` và `handleFailure` là hàm ứng dụng minh họa. Đây là đoạn mẫu về **cơ chế deadline**, chưa gồm registry request ID, giới hạn số in-flight, xử lý close và cancellation thực tế.

Điểm cần phân biệt:

- `schedule(...)` **không** chặn EventLoop để chờ 5 giây; nó hẹn một Runnable sẽ được thực thi sau khoảng thời gian phù hợp.
- Nếu reply đã hoàn tất trước, listener **cancel timeout task** để tránh task dư thừa.
- Nếu timeout thắng race, `tryFailure` đặt trạng thái thất bại. Response đến muộn sẽ gọi `trySuccess` và nhận `false`.
- Nếu response đến đúng lúc, `trySuccess` có thể thắng; timeout sau đó không ghi đè được outcome.
- Dù Promise đã failed, operation mạng hoặc worker có thể vẫn chạy; manager phải quyết định close/cancel và cleanup theo quyền sở hữu.

### Không xếp hàng response vô hạn

Nếu mỗi request tạo một Promise, timeout task và giữ một `ByteBuf` riêng, client có thể làm đầy bộ nhớ dù **không** chặn EventLoop. Cần giới hạn số in-flight, pending bytes, thời gian tồn tại request và chính sách drop/close/backpressure.

## 15. Write Future, backpressure và ý nghĩa của "ghi xong"

`write(...)`, `flush()` và `writeAndFlush(...)` không giống nhau:

- `write(msg)` đưa message vào outbound pipeline nhưng **chưa nhất thiết flush**.
- `flush()` yêu cầu đẩy những write đang chờ qua transport trong phạm vi khả năng hiện tại.
- `writeAndFlush(msg)` thực hiện cả hai thao tác.
- `ChannelFuture` cho biết kết quả của **thao tác ghi**, chứ không chứng minh đã được peer xử lý.

Một ví dụ tránh chờ:

```java
channel.write(first);
channel.write(second);

ChannelFuture last = channel.writeAndFlush(third);
last.addListener((ChannelFutureListener) written -> {
    if (!written.isSuccess()) {
        System.err.println("Write error: " + written.cause());
        written.channel().close();
    }
});
```

`first`, `second`, `third` là message phù hợp pipeline và đã được ứng dụng tạo; nếu chúng là `ByteBuf`, quyền sở hữu chuyển theo từng lời gọi write.

### Tại sao không dùng sync() để giải quyết client đọc chậm?

Nếu producer tạo dữ liệu nhanh hơn network hoặc peer đọc:

```text
producer -> application queue -> Netty outbound pending -> OS socket -> peer
```

Chờ `writeFuture.sync()` trong EventLoop không giải quyết được nguyên nhân. Nó cản trở I/O, có thể deadlock. Đúng hơn là dùng:

- `channel.isWritable()` và `channelWritabilityChanged(...)` để tạm dừng/tiếp tục producer.
- `WRITE_BUFFER_WATER_MARK` để nhận tín hiệu khi pending outbound tăng.
- Giới hạn queue/in-flight/bytes, chia batch nhỏ và theo dõi timeout/write failure.
- Ở TCP proxy, điều tiết inbound source tương ứng, tránh chỉ tạm dừng khâu cuối trong khi queue trước đó tiếp tục tăng.

**`isWritable() == false` không tự cấm mọi `write`.** Producer phải chủ động điều tiết, còn writability không phải trần cứng của toàn bộ buffer ứng dụng, TLS, kernel.

### Quản lý ByteBuf khi write failure

Khi đã đưa `ByteBuf` vào outbound pipeline, Netty/pipeline chịu trách nhiệm việc release theo hợp đồng ownership của message. Không tự release lại buffer trong listener failure một cách mặc định. Nhưng `ByteBuf` **vẫn nằm trong queue ứng dụng vì chưa gọi write** phải được ứng dụng giải phóng khi timeout/cancel/close.

Đặc biệt, nếu dùng `SimpleChannelInboundHandler<ByteBuf>`, buffer inbound được auto-release sau `channelRead0` theo mặc định. Khi đưa dữ liệu sang worker async, hãy copy hoặc retain trước khi callback trả về, rồi release cân bằng. Không đặt `await()` trong handler để cố “kéo dài tuổi thọ” buffer: điều đó vừa blocking, vừa không phải mô hình ownership đúng.

## 16. TLS, DNS và các giai đoạn Future khác nhau

Một client sản xuất có thể trải qua:

```mermaid
sequenceDiagram
    participant App as Client
    participant DNS as Resolver
    participant TCP as TCP Channel
    participant TLS as SslHandler
    participant Peer as Remote application
    App->>DNS: resolve hostname
    DNS-->>App: IP / failure
    App->>TCP: connect
    TCP-->>App: ChannelFuture success/failure
    App->>TLS: handshake
    TLS-->>App: handshakeFuture success/failure
    App->>Peer: send request
    Peer-->>App: application response/ACK
```

Một lệnh `bootstrap.connect(...).sync()` chỉ chờ thao tác **connect Future**. Nó **không đảm bảo** DNS/TLS/request đều thành công trong một deadline tổng:

- DNS có cơ chế resolution/cache/timeout riêng; thời gian tra cứu không nên mặc định tính trọn trong `CONNECT_TIMEOUT_MILLIS`.
- TLS cần `SslHandler` và quan sát `handshakeFuture()`/sự kiện tương ứng. TCP `channelActive` không đồng nghĩa TLS đã sẵn sàng theo chính sách ứng dụng.
- Nếu peer gửi response sau một khoảng dài, cần request timeout/ACK tracking riêng.
- Khi hệ thống cần tổng ngân sách 10 giây, phải truyền thời gian còn lại qua từng giai đoạn và xử lý cancellation/late callback, không đặt mỗi future một timeout 10 giây rồi làm vượt deadline.

**Không dùng `sync()` chờ handshake trong callback EventLoop.** Thêm listener cho TLS handshake future, chỉ cho phép nghiệp vụ khi handshake và bước xác thực thích hợp đã hoàn tất; không tắt xác thực certificate/hostname để tránh lỗi.

## 17. Cancellation, shutdown và Future còn pending

Future có thể bị hủy **nếu operation cho phép**, nhưng cần tránh ba nhầm lẫn:

1. `cancel()` không phải lệnh đảm bảo kết nối/worker bị dừng ngay lập tức ở mọi thời điểm.
2. Timeout của `await(timeout)` **không tự gọi `cancel()`**.
3. Hủy Future không tự giải phóng tài nguyên ứng dụng, timer, pending request map hoặc buffer ngoài Netty.

### Khi Channel bị đóng trước khi write Future hoàn tất

Một write đang pending có thể chuyển sang failure khi Channel đóng. Listener cần xử lý failure và thông báo cho request tracker nếu có; không nên giữ Promise nghiệp vụ ở trạng thái pending mãi.

```java
ChannelFuture writeFuture = channel.writeAndFlush(outbound);

writeFuture.addListener((ChannelFutureListener) result -> {
    if (!result.isSuccess()) {
        notifyPendingRequestFailure(result.cause());
    }
});
```

`notifyPendingRequestFailure` là hàm nghiệp vụ minh họa, nên được thực hiện trên executor sở hữu state. Khi listener thất bại, application protocol vẫn phải quyết định có retry request hay không; retry viết/ghi dữ liệu không tự đảm bảo exactly-once.

### Shutdown EventLoopGroup

`group.shutdownGracefully()` trả Future cho việc dừng nhóm; cần quan sát completion. Nếu gọi shutdown nhóm được **chia sẻ** bởi nhiều Channel chỉ vì một kết nối lỗi, các kết nối khác sẽ bị ảnh hưởng. Và tuyệt đối không gọi `shutdownGracefully().sync()` từ chính thread EventLoop mà quá trình shutdown cần kết thúc.

Pattern ở thread `main`:

```java
try {
    // Startup và điều phối ứng dụng.
} finally {
    group.shutdownGracefully().syncUninterruptibly();
}
```

Nếu ứng dụng shutdown từ một callback EventLoop, hãy yêu cầu dừng **bất đồng bộ**, đăng ký listener và để một owner/coordinator độc lập quản lý việc báo hoàn tất thay vì block EventLoop.

## 18. Kiểm thử Future/Promise bằng EmbeddedChannel

`EmbeddedChannel` chạy pipeline và event-loop mô phỏng trong bộ nhớ; nó hữu ích để kiểm tra state/result của handler, listener và promise, nhưng **không mô phỏng đầy đủ TCP connect/accept, Java NIO Selector, OS buffer và mạng thật**.

### Kiểm tra success/failure không dùng sync trên EventLoop

Ví dụ sau tạo một `ChannelPromise`, đăng ký listener và hoàn tất với lỗi có chủ đích:

```java
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

public final class PromiseOutcomeCheck {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger notified = new AtomicInteger();

        try {
            ChannelPromise promise = channel.newPromise();

            promise.addListener(future -> {
                if (!future.isSuccess() &&
                        future.cause() instanceof IOException) {
                    notified.incrementAndGet();
                }
            });

            boolean first = promise.tryFailure(
                new IOException("simulated outbound failure")
            );
            boolean second = promise.trySuccess();

            channel.runPendingTasks();

            if (!first || second || !promise.isDone() ||
                    promise.isSuccess() || notified.get() != 1) {
                throw new AssertionError("Unexpected Promise behavior");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Bài test xác minh Promise chỉ nhận **một outcome cuối** và listener được báo. Nó không chứng minh kết nối TCP thật bị lỗi như thế nào. Đừng cố tạo một deadlock thật trong CI chỉ để kiểm tra rằng `sync()` nguy hiểm; tốt hơn là kiểm thử thiết kế **không có blocking call trong handler**.

### Test sự khác nhau giữa completed và success

```java
// Sau khi tạo Future/Promise giả lập hợp lệ:
Promise<String> pending = executor.newPromise();

pending.setFailure(new IllegalStateException("simulated error"));

boolean done = pending.await(10, TimeUnit.MILLISECONDS);
if (!done || pending.isSuccess() ||
        !(pending.cause() instanceof IllegalStateException)) {
    throw new AssertionError("await completion != operation success");
}
```

`executor` là một `EventExecutor` do test khởi tạo và **được shutdown sau test**. Ở đây Future đã hoàn tất trước `await` nên lời gọi không cần chờ; không sử dụng `await` này trong handler EventLoop thật.

**Integration test vẫn cần:** bind thành công/port bị chiếm, connect refused, connect timeout trong network test kiểm soát được, TLS handshake failure, server đóng sớm, write failure và response timeout. Với timeout TCP, không chọn ngẫu nhiên một IP ngoài mạng rồi khẳng định kết quả luôn là timeout; OS/firewall có thể báo lỗi từ chối hoặc không có tuyến ngay.

## 19. Chẩn đoán và quan sát trong sản xuất

Khi hệ thống Netty có biểu hiện “treo” hoặc latency tăng, hãy kiểm tra:

| Chỉ số hoặc log | Ý nghĩa |
|---|---|
| EventLoop task delay / event processing lag | Callback có bị chặn hoặc chạy quá lâu không? |
| Thread dump ở `sync()/await()/get()` | Có chờ trong EventLoop hoặc worker pool không? |
| `BlockingOperationException` | Dấu hiệu có thể đang chờ sai executor |
| `ChannelFuture.cause()` của bind/connect/write | Lỗi thực sự của transport/pipeline |
| Số pending requests/promises | Có operation không được hoàn tất khi close/timeout? |
| Thời gian từ start đến completion mỗi phase | Phân biệt DNS, TCP, TLS, write và response |
| Số scheduled timers còn lại | Có hủy timeout task khi request kết thúc không? |
| `Channel.isWritable()` và pending bytes | Producer có đang bỏ qua backpressure không? |
| Số Channel active/inactive, connect retries | Có reconnect storm hoặc socket leak không? |
| Buffer leak và heap/direct memory | Queue/`ByteBuf` có được release khi failure không? |

Log nên mang `operation`, `phase`, `channel.id()`, remote endpoint, attempt/generation ID, elapsed time, failure class và correlation/request ID. Không log mật khẩu, token, payload nhạy cảm. Không dùng `ChannelId` làm label metric trên từng connection khi số Channel rất lớn vì cardinality có thể tăng không kiểm soát.

### Một quy trình điều tra deadlock/starvation

```text
1. Xác định EventLoop thread có bận/chờ không.
2. Kiểm tra stack trace: sync, await, get, sleep, blocking DB?
3. Tìm Future mà thread đang chờ và executor phải hoàn tất nó.
4. Kiểm tra có vòng phụ thuộc cùng EventLoop hay handler executor.
5. Thay blocking bằng listener/scheduled state machine.
6. Kiểm thử lỗi, timeout, close và overload với nhiều Channel.
7. Theo dõi EventLoop lag + pending queue sau khi sửa.
```

**Không chỉ tăng số EventLoop thread** để che một handler blocking. Một thao tác chờ sai vẫn nguy hiểm cho những Channel được gán vào thread tương ứng và có thể làm deadlock trên chính loop đó.

## 20. Các anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| `channel.writeAndFlush(msg).sync()` trong `channelRead` | Có thể block EventLoop/deadlock | Dùng listener và trả callback sớm |
| `future.await()` rồi coi là thành công | Future có thể thất bại mà không ném cause | Kiểm tra `isSuccess()/cause()/isCancelled()` |
| `await(timeout) == true` suy ra I/O success | True chỉ là đã completed | Xem trạng thái sau khi completed |
| `await(timeout) == false` và bỏ mặc operation | Connection/task có thể hoàn tất muộn, rò tài nguyên | Close/cancel, generation check và cleanup |
| Dùng `syncUninterruptibly()` trong EventLoop | Chặn EventLoop và khó phản ứng shutdown | Hoàn toàn tránh blocking trong callback |
| Dùng `Thread.sleep` để đợi TCP writable | Chặn I/O, không phục hồi throughput | `channelWritabilityChanged`, producer pause/resume |
| Dùng write future như ACK nghiệp vụ | Báo thành công sai tầng | Promise response với correlation ID |
| Không kiểm tra failure trong listener | Nuốt lỗi, pending request chờ vô hạn | Kiểm tra outcome, fail promise và close khi cần |
| Gọi `getNow()` của future pending rồi coi `null` là lỗi | Nhầm pending với response null | Kiểm tra `isDone()/isSuccess()` |
| Dùng `Promise.setSuccess` trong race timeout/response | Có thể ném khi đã completed | `trySuccess/tryFailure` và cleanup riêng |
| Tạo một timer/Promise mỗi request không giới hạn | Queue/memory tăng, OOM | Quota in-flight, deadline và giới hạn bytes |
| Shutdown shared EventLoopGroup khi một connect lỗi | Các Channel khác mất khả năng I/O | Owner quản lý lifecycle group |
| Giữ `ByteBuf` sau callback mà không retain/copy | Use-after-release hoặc leak | Ownership rõ, release đúng nhánh |
| Callback Promise chạy trên worker rồi sửa state EventLoop | Data race/ordering sai | Đưa completion về owner executor |
| Bật TLS nhưng chỉ chờ TCP connect | Dùng kết nối chưa xác thực TLS | Theo dõi handshake Future, deadline riêng |
| Retry request sau timeout mà không dùng idempotency | Server có thể xử lý trùng | Request ID, idempotency key, kiểm tra kết quả |

## 21. Bài tập thực hành

### Bài A — Đổi sync thành await

Trong `SyncAwaitEchoDemo`, thay `server.bind(...).sync()` bằng `await()` ở thread `main`. Viết đủ ba nhánh: success, failure và cancellation. Chứng minh tại sao không thể chỉ gọi `await()` rồi lập tức công bố server ready.

### Bài B — Thêm timeout chờ có kiểm soát

Đối với `bootstrap.connect(...)`, dùng `await(1, TimeUnit.SECONDS)` trong integration test ở thread độc lập. Nếu hết thời gian chờ, yêu cầu đóng Channel và bảo đảm listener không sử dụng Channel đến muộn. So sánh với `CONNECT_TIMEOUT_MILLIS`. Không kiểm tra timeout bằng cách chờ trong EventLoop.

### Bài C — Chuyển handler sang listener

Từ đoạn anti-pattern ở mục 9, bỏ `sync()` khỏi `channelRead`, đăng ký listener xử lý success/failure. Sau đó tạo một server gửi nhiều phản hồi nhỏ; quan sát EventLoop vẫn có thể phục vụ các Channel khác.

### Bài D — Promise cho ACK nghiệp vụ

Thiết kế protocol request-response có `requestId`. Khi gửi request, tạo `Promise<Response>`, thêm vào map pending, lên lịch deadline. Khi nhận response đúng ID, hoàn tất Promise và xóa timer; khi `channelInactive`, fail tất cả pending. Kiểm tra response đến sau timeout không làm operation thành công lần thứ hai.

### Bài E — Tải lớn và backpressure

Tạo producer gửi dữ liệu liên tục tới server đọc chậm. Thay vì gọi `writeFuture.sync()` sau mỗi message, dùng quota bytes/in-flight, `isWritable()` và sự kiện writability để điều tiết. Theo dõi queue size, throughput, EventLoop lag và memory.

### Bài F — TLS, reconnect và shutdown

Thiết kế state machine `RESOLVING → CONNECTING → TLS_HANDSHAKING → READY → CLOSING`. Mỗi giai đoạn có Future/timeout riêng và deadline tổng. Khi một giai đoạn thất bại, đóng Channel và xác định có được retry hay không; khi shutdown, hủy timer và không sinh connect mới.

### Câu hỏi tự kiểm tra

1. **`sync()` khác `await()` ở điều gì quan trọng nhất?** `sync` chờ và lan truyền lỗi operation; `await` chờ nhưng phải tự kiểm tra kết quả.
2. **`await(3s)` trả về `true` có nghĩa connect thành công?** Không. Nó chỉ cho biết Future đã hoàn tất.
3. **`await(3s)` trả `false` có tự cancel connect?** Không.
4. **Có thể dùng `sync()` trong `channelRead(...)` nếu Future “thường nhanh”?** Không an toàn; Future có thể pending và cần EventLoop đó để hoàn tất.
5. **Netty `BlockingOperationException` nên được xử lý bằng cách tắt check deadlock?** Không. Hãy bỏ chờ blocking ở sai execution context.
6. **Write future success có nghĩa server đã commit message?** Không. Cần xác nhận nghiệp vụ riêng.
7. **Có nên dùng `trySuccess` khi response race với timeout không?** Có, vì chỉ một nhánh được quyền hoàn tất Promise; vẫn cần cleanup.
8. **Promise tự hủy worker job sau khi timeout?** Không. Ứng dụng cần quản lý công việc và tài nguyên.
9. **`syncUninterruptibly` có phù hợp với EventLoop hơn `sync` không?** Không, vẫn chặn thread.
10. **`EmbeddedChannel` kiểm tra được mạng TCP timeout thật không?** Không; cần integration test socket và môi trường mạng kiểm soát được.

## 22. Checklist trước khi dùng sync/await

- [ ] Thread gọi có phải EventLoop hoặc handler executor đang phải hoàn tất Future không? Nếu có, **không chờ**.
- [ ] Tôi cần chờ tại startup/test/main, hay thực ra có thể dùng `addListener`?
- [ ] Tôi đã phân biệt `isDone` và `isSuccess`, cancellation và failure chưa?
- [ ] Tôi có nhầm `await(timeout)` thành connect/response timeout không?
- [ ] Khi timeout, late completion/cancel/close có được xử lý bằng state machine không?
- [ ] Future được chờ thuộc TCP connect, write, TLS handshake hay ACK nghiệp vụ?
- [ ] Nếu thao tác lỗi, những `Channel`, timer, Promise và `ByteBuf` nào cần dọn?
- [ ] Việc shutdown có làm ảnh hưởng những Channel khác dùng chung `EventLoopGroup` không?
- [ ] Callback có gọi blocking I/O hoặc sửa state thuộc executor khác không?
- [ ] Queue/tác vụ pending và buffer có **giới hạn** khi peer chậm hoặc mất kết nối không?

## 23. Tổng kết

**`sync()` và `await()` đều chờ đồng bộ**, nhưng **`sync()` còn lan truyền lỗi của operation**, trong khi **`await()` chỉ chờ và yêu cầu bạn tự kiểm tra trạng thái**. Overload `await(timeout)` trả về thông tin **Future đã hoàn tất hay chưa**, không phải success và không tự dừng I/O khi quá thời gian chờ.

Trong Netty, ưu tiên **Future listener, Promise, scheduled timeout và state machine** ở các handler/`EventLoop`. Chỉ dùng blocking wait tại các ranh giới được kiểm soát như `main` hoặc integration test, và luôn bảo đảm cleanup. Tách bạch **TCP connect, TLS handshake, write completion và xác nhận nghiệp vụ**, quản lý ownership của `ByteBuf` cùng backpressure, và kiểm thử cả success, failure, timeout, close lẫn late callback. Đó là cách tận dụng client/server bất đồng bộ của Netty mà không đánh đổi độ ổn định chỉ vì một lời gọi `sync()` hoặc `await()` đặt sai chỗ.
