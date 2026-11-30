# Truyền Promise qua handler outbound

> **Chương:** Future và Promise  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty; hiểu EventLoop, Channel, ChannelPipeline, handler, codec và transport TCP/UDP; thực hành ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Khi một ứng dụng Netty gọi `ctx.writeAndFlush(response)`, thao tác ghi không nhất thiết hoàn thành ngay trong lúc gọi phương thức. Message còn có thể đi qua nhiều handler outbound: mã hóa đối tượng thành bytes, thêm độ dài frame, quan sát metrics, xử lý TLS, xếp vào outbound buffer rồi mới được transport ghi xuống socket. Bên gọi cần một đối tượng để biết **thao tác ghi đã thành công hay thất bại**. Trong Netty, đối tượng đó thường là `ChannelFuture`; với những API truyền trực tiếp đối tượng hoàn tất cho handler, đó là `ChannelPromise`.

Trong một `ChannelOutboundHandler.write(ctx, msg, promise)`, `promise` **không phải tham số phụ để bỏ qua**. Nó mang trạng thái hoàn tất của thao tác write logic qua chuỗi handler. Nếu handler chỉ quan sát hoặc biến đổi một message rồi chuyển tiếp, nguyên tắc cốt lõi là **chuyển tiếp cùng promise**. Nếu handler chủ động từ chối message thì nó phải làm rõ kết quả thất bại và dọn quyền sở hữu message. Nếu một write được tách thành nhiều write con, cần phối hợp kết quả của các phần thay vì dùng cùng một promise một cách tùy tiện.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `ChannelFuture` (quan sát kết quả) và `ChannelPromise` (có thể hoàn tất kết quả) trong Netty 4.x.
2. Giải thích quan hệ giữa `write`, `flush`, `writeAndFlush` với thời điểm một promise được hoàn tất.
3. Viết `ChannelOutboundHandlerAdapter.write(ctx, msg, promise)` chuyển tiếp **nguyên cùng `msg` và `promise`** khi chỉ theo dõi thao tác.
4. Biết khi nào phải `tryFailure(...)`/`setFailure(...)` và `ReferenceCountUtil.release(msg)` nếu handler tiêu thụ hoặc từ chối message.
5. Không tự `setSuccess` khi đã chuyển tiếp write và không dùng một promise độc lập cho mỗi tầng outbound.
6. Biết cách tổng hợp nhiều write con theo kết quả tổng, hiểu sự khác biệt giữa `ChannelPromise` và `PromiseCombiner`.
7. Dùng listener bất đồng bộ để xử lý success/failure, tránh `sync()`, `await()` hoặc `get()` trên EventLoop.
8. Thực hành server TCP với outbound observer giữ nguyên promise và kiểm thử success, failure, write-before-flush bằng `EmbeddedChannel`.
9. Nhận ra giới hạn của write success: không phải TCP ACK, không phải peer đã đọc/giải mã và không phải nghiệp vụ đã xử lý.
10. Kết hợp promise với ByteBuf ownership, timeout, backpressure, TLS và vòng đời Channel.

## 2. Tại sao outbound cần Promise?

Giả sử server xử lý `PING` và phản hồi `PONG`. Lời gọi:

```java
ChannelFuture future = ctx.writeAndFlush("PONG\n");
```

không phải một API gửi dữ liệu đồng bộ theo kiểu “chờ client đọc xong mới return”. Nó **khởi phát thao tác outbound** và trả về một đối tượng theo dõi trạng thái. Tùy EventLoop, encoder, hàng đợi và transport, việc ghi có thể thành công ngay, thành công sau đó hoặc thất bại.

```mermaid
flowchart LR
    B["Business handler<br/>ctx.writeAndFlush"] --> E["StringEncoder"]
    E --> O["Outbound metrics handler"]
    O --> T["Channel transport"]
    T --> K["Kernel send buffer"]
    B -. "ChannelFuture/Promise theo dõi write" .-> T
```

Nếu bên gọi không có future/promise, nó không biết phải phản ứng thế nào khi:

- Channel đã đóng;
- Transport gặp lỗi I/O;
- Một handler outbound từ chối message;
- Một encoder không thể chuyển message sang wire format;
- Một timeout/điều kiện lỗi khiến write không hoàn thành.

Dù callback đã phát sinh, ứng dụng vẫn phải phân biệt **write hoàn tất trong Netty** với **client đã đọc hoặc xử lý phản hồi**.

## 3. Future và Promise khác nhau ở quyền tác động lên kết quả

### 3.1. `ChannelFuture`: bên quan sát

`ChannelFuture` mô tả kết quả của một thao tác bất đồng bộ gắn với `Channel`. Người dùng thông thường có thể:

- Gắn `ChannelFutureListener` bằng `addListener(...)`.
- Dùng `isDone()` để kiểm tra thao tác đã ở trạng thái hoàn tất chưa.
- Dùng `isSuccess()` để biết có thành công không.
- Dùng `cause()` để lấy nguyên nhân thất bại nếu có.
- Theo dõi `isCancelled()` khi có trạng thái hủy.
- Ở **thread phù hợp, không phải EventLoop callback**, có thể dùng `sync()`/`await()` nếu thật sự muốn chờ, ví dụ `bootstrap.bind(port).sync()` trong `main`.

Future không cấp API cho người quan sát tự ý gọi `setSuccess` để “ép” một write thành công.

### 3.2. `ChannelPromise`: bên có quyền hoàn tất

`ChannelPromise` là một `ChannelFuture` có thêm khả năng của `Promise<Void>`, cho phép bên **chịu trách nhiệm thực hiện thao tác** báo kết quả:

- `setSuccess()` / `trySuccess()`;
- `setFailure(Throwable)` / `tryFailure(Throwable)`;
- các thao tác liên quan hủy và kiểm soát trạng thái hoàn tất.

Trong pipeline, transport hoặc handler **thực sự tiêu thụ/hoàn tất write** có thể hoàn tất promise. Handler trung gian chỉ forward **không nên tự hoàn tất**.

```text
Business code: tạo / quan sát completion
       │
       ▼
ChannelPromise p  ────────────────────────────────────────────┐
       │                                                     │
       ▼                                                     │
Outbound handler A ── write(msg, p) ───────────────────────────┤
       ▼                                                     │
Outbound handler B ── write(msg', p) ──────────────────────────┤
       ▼                                                     │
Transport: hoàn thành hoặc thất bại ──► p.success / p.failure ┘
       │
       ▼
Listener của bên gọi quan sát kết quả
```

**Một promise đại diện cho một thao tác ghi logic**, không phải mỗi handler một promise. Không cần tạo thêm promise chỉ vì message đi qua thêm một handler.

### 3.3. Bảng so sánh

| Đặc điểm | `ChannelFuture` | `ChannelPromise` |
| --- | --- | --- |
| Mục đích | Quan sát trạng thái thao tác | Quan sát **và** cho bên sở hữu thao tác hoàn tất |
| `isSuccess()`, `cause()`, `addListener()` | Có | Có |
| `setSuccess()`, `tryFailure(...)` | Không có trong API quan sát | Có |
| Thường gặp ở đâu? | Kết quả của `writeAndFlush`, `connect`, `bind`, `close` | Tham số `write(ctx,msg,promise)`, `ctx.newPromise()` |
| Nên ai hoàn tất? | Người quan sát không hoàn tất | Transport / handler thực sự chịu trách nhiệm thao tác |
| Loại dữ liệu kết quả | Trạng thái của I/O, không phải body response | Trạng thái của I/O, không phải DTO nghiệp vụ |

`ChannelPromise` không phải một đối tượng chứa response của client. Với request/response, phải thiết kế message phản hồi hoặc ACK ở **giao thức ứng dụng** nếu muốn biết peer đã xử lý.

## 4. Đường truyền outbound: vì sao Promise đi qua nhiều handler?

Trong `ChannelPipeline`, inbound thường lan truyền **HEAD → TAIL**, còn outbound đi **theo chiều ngược lại, về HEAD**. Xét thứ tự cấu hình:

```java
pipeline.addLast("wireAudit", new OutboundPromiseObserver());
pipeline.addLast("stringEncoder",
    new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new PingHandler());
```

Khi `PingHandler` gọi:

```java
ChannelPromise promise = ctx.newPromise();
ctx.writeAndFlush("PONG\n", promise);
```

Đường outbound là:

```mermaid
sequenceDiagram
    participant B as PingHandler
    participant E as StringEncoder
    participant O as OutboundPromiseObserver
    participant T as Channel transport

    B->>E: write(String PONG, promise P)
    E->>O: write(ByteBuf UTF-8, promise P)
    O->>T: write(ByteBuf UTF-8, promise P)
    B->>T: flush qua outbound pipeline
    T-->>O: promise P hoàn tất
    O-->>B: listener của P được kích hoạt
```

Sơ đồ mô tả **cùng identity của promise P trên một đường write logic**. Trong triển khai thực tế, encoder có thể tạo message mới và lớp nền quản lý propagation/promise; không nên kết luận các callback được gọi đúng ở thứ tự thời gian tuyệt đối trong mọi transport và mọi trạng thái đã hoàn thành.

Cần nhớ:

- `ctx.write(msg,promise)` bắt đầu outbound từ **trước context hiện tại**.
- `ctx.channel().write(msg,promise)` bắt đầu từ **TAIL**.
- `ctx.writeAndFlush(msg,promise)` vừa write vừa khởi phát flush.
- `ChannelOutboundHandler.write(...)` nhận promise đi cùng một thao tác write.
- `ChannelOutboundHandler.flush(...)` là callback riêng; nếu observer override `flush`, nó phải `ctx.flush()` để đẩy flush tiếp.
- Một `ChannelInboundHandler` không nhất thiết nhận callback outbound; thứ tự handler phù hợp mới quan trọng.

**Lỗi điển hình:** Đặt `StringEncoder` *sau* `PingHandler` rồi gọi `ctx.writeAndFlush(String)` từ PingHandler. Outbound bắt đầu từ context PingHandler và đi ngược nên có thể bỏ qua encoder.

## 5. Truyền promise đúng cách trong `write(...)`

Đây là mẫu quan trọng nhất của bài học:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

public final class TransparentOutboundHandler
        extends ChannelOutboundHandlerAdapter {

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg,
                      ChannelPromise promise) {
        // Có thể quan sát metadata; không tiêu thụ msg.
        ctx.write(msg, promise); // Giữ nguyên msg VÀ cùng promise.
    }
}
```

`ctx.write(msg, promise)` chuyển write đến **outbound handler thích hợp tiếp theo** về HEAD. Khi transport hoàn tất, **cùng promise** này có trạng thái success/failure để bên gọi quan sát.

### Quy tắc của handler chỉ quan sát

1. **Không nuốt message.** Nếu không có chính sách từ chối, luôn chuyển write đi tiếp.
2. **Không thay promise.** Forward cùng `promise`, trừ khi chủ động thực hiện một operation mới với quy tắc tổng hợp rõ ràng.
3. **Không tự `setSuccess()`.** Handler không biết transport đã ghi được hay chưa.
4. **Không release message đã forward.** Quyền sở hữu chuyển sang handler sau; release thêm có thể gây double-release hoặc use-after-release.
5. **Không tự flush vô điều kiện trong `write`.** Một write chỉ mới enqueue có thể được ứng dụng cố ý gom với các write sau.
6. **Không chặn EventLoop.** Việc ghi metrics hoặc log phải đủ nhẹ; listener không nên chờ mạng hoặc database.
7. **Không nuốt exception hoặc đóng Channel tự động nếu chỉ là observer.** Có thể gắn listener để ghi nhận lỗi và để handler lỗi/chính sách của hệ thống quyết định tiếp.

### Một số cách sai

```java
// SAI 1: nuốt write, để promise không hoàn thành.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    log(msg);
    // Không ctx.write, không complete promise, không release msg.
}
```

```java
// SAI 2: báo success trước khi transport ghi.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    promise.setSuccess();
    ctx.write(msg, promise); // Promise đã hoàn tất quá sớm.
}
```

```java
// SAI 3: tạo promise khác rồi bỏ promise gốc.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, ctx.newPromise());
    // Bên gọi vẫn chờ promise cũ.
}
```

Trong ví dụ sai 1 còn có **rò rỉ ByteBuf** nếu `msg` reference-counted và không được giải phóng. Ví dụ sai 2 có thể khiến bên gọi tin write thành công dù về sau lỗi; ví dụ sai 3 làm mất quan hệ completion của thao tác gốc.

## 6. Observer theo dõi kết quả mà không thay đổi Promise

Một outbound observer có thể đăng ký listener **trước khi forward**, để đo cả những write thất bại ở handler phía trước hoặc transport.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

import java.util.concurrent.atomic.LongAdder;

public final class OutboundMetricsHandler
        extends ChannelOutboundHandlerAdapter {

    private final LongAdder submitted;
    private final LongAdder succeeded;
    private final LongAdder failed;

    public OutboundMetricsHandler(LongAdder submitted,
                                  LongAdder succeeded,
                                  LongAdder failed) {
        this.submitted = submitted;
        this.succeeded = succeeded;
        this.failed = failed;
    }

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg,
                      ChannelPromise promise) {
        submitted.increment();

        // voidPromise không hỗ trợ đăng ký completion listener.
        if (!promise.isVoid()) {
            promise.addListener((ChannelFutureListener) future -> {
                if (future.isSuccess()) {
                    succeeded.increment();
                } else {
                    failed.increment();
                    // Ghi metric failure nếu có; không block EventLoop.
                }
            });
        }

        ctx.write(msg, promise);
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        ctx.flush(); // Giữ nguyên semantics flush.
    }
}
```

### Vì sao listener phải được gắn trước khi forward?

Nếu transport hoàn tất rất nhanh, sau `ctx.write(msg,promise)` promise **có thể đã complete**. Gắn listener trước giúp dễ hiểu thứ tự đăng ký. Netty cũng hỗ trợ gắn listener vào future đã hoàn tất; tuy nhiên không nên dựa vào giả định callback sẽ luôn chạy *sau* khi phương thức đăng ký trả về, trên một thread tùy ý.

Các điểm cần chú ý:

- Listener phải **ngắn và không blocking**; thường nó được điều phối qua executor gắn với future/Channel, có thể là EventLoop.
- Nếu caller sử dụng `voidPromise()`, handler quan sát phải **tránh gắn listener** vào promise đó (`promise.isVoid()`), hoặc chọn một chiến lược instrument khác theo chính sách; không tự thay promise gốc.
- Không cập nhật state không thread-safe của nhiều Channel một cách tùy tiện. `LongAdder` hỗ trợ thống kê tổng từ nhiều thread; state phiên cần owner rõ.
- Không đếm `submitted` như số TCP packet hoặc số syscall; mỗi write logic có thể được ghi thành nhiều phần.
- Listener fail không thay thế cơ chế cleanup ByteBuf của bên sở hữu. Nếu handler tự nuốt message, chính handler đó phải release khi thích hợp.
- Không dùng `future.cause()` khi future chưa hoàn thành để kết luận thao tác thành công/thất bại.

### Khi muốn phản ứng bằng hành động

```java
ChannelFuture writeFuture = ctx.writeAndFlush(response);
writeFuture.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        // Chính sách ví dụ: đóng kết nối khi không thể ghi phản hồi.
        future.channel().close();
    }
});
```

Có thể dùng sẵn `ChannelFutureListener.CLOSE_ON_FAILURE` cho chính sách đóng đơn giản. Nhưng không đóng Channel cho mọi thất bại mà không hiểu loại lỗi và vòng đời giao thức; chính sách production cần phân biệt lỗi protocol, timeout, cancel và transport.

## 7. `write` khác `flush`: Promise hoàn tất lúc nào?

Đây là một trong những nguồn nhầm lẫn lớn nhất.

```java
ChannelFuture pending = ctx.write(message);
// Chưa gọi flush: message có thể đang nằm trong outbound buffer.

ctx.flush();
// Transport mới được yêu cầu đẩy các write đã enqueue.
```

`write` chuyển message qua outbound handlers và xếp thao tác gửi; `flush` đẩy các write đang pending ra transport khi có thể. `writeAndFlush` gộp hai lời gọi:

```java
ChannelFuture future = ctx.writeAndFlush(message);
```

Tại nhiều transport Netty, một write chưa flush sẽ **chưa được hoàn tất chỉ vì lời gọi `write` đã return**. Nhưng không nên đồng nhất số lần flush với syscall hay TCP packet: transport, kernel và khả năng ghi có thể gộp hoặc chia.

```text
t0: ctx.write(A, promiseA)   → A pending
t1: ctx.write(B, promiseB)   → B pending
t2: ctx.flush()              → transport thử ghi A và B
t3: promiseA SUCCESS hoặc FAILURE
t4: promiseB SUCCESS hoặc FAILURE
```

Không có hợp đồng rằng t3/t4 cách nhau thời gian cố định hoặc bằng đúng số packet. Nếu Channel không còn writable, phần write còn lại có thể tiếp tục ở lần xử lý I/O sau.

### Không vô tình thêm flush trong observer

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    ctx.writeAndFlush(msg, promise); // Không còn là observer trong suốt!
}
```

Đoạn trên **thay đổi semantics**: ứng dụng có thể cố ý gom nhiều `write` rồi gọi `flush` một lần, nhưng handler ép flush cho từng write. Nó có thể tăng overhead và thay đổi p99 latency. Nếu handler không có nhiệm vụ lập lịch flush, chỉ gọi `ctx.write(msg,promise)` và forward `flush` riêng.

### Không tự complete promise chỉ vì đã flush

`ctx.flush()` không phải thông báo “đã được client xử lý”. Người gọi cần đợi listener của write future nếu muốn biết kết quả thao tác ở Netty. Kể cả success, peer vẫn có thể đóng kết nối hoặc không xử lý được message ở tầng ứng dụng.

## 8. Chủ động từ chối outbound write: Promise phải thất bại

Không phải handler nào cũng chỉ forward. Một protocol policy handler có thể từ chối message quá lớn hoặc không hợp lệ **trước khi gửi xuống transport**.

Khi handler **tiêu thụ và không forward** message, nó phải xử lý:

1. **Ownership:** release message nếu nó còn sở hữu một đối tượng reference-counted.
2. **Completion:** làm promise hoàn tất ở trạng thái phù hợp, thường `tryFailure(cause)`.
3. **Ngữ nghĩa giao thức:** có cần log, metric, phản hồi lỗi riêng hoặc đóng Channel không?
4. **Thread/exception:** không để callback lỗi làm block EventLoop, không để promise treo vô hạn.

Ví dụ từ chối một outbound `ByteBuf` có kích thước vượt 64 KiB:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

public final class OutboundSizeGuard
        extends ChannelOutboundHandlerAdapter {

    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg,
                      ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {

            // Không forward => handler vẫn sở hữu msg, phải giải phóng.
            ReferenceCountUtil.release(msg);

            // Đánh dấu chính thao tác write ban đầu là thất bại.
            promise.tryFailure(new IllegalArgumentException(
                "Outbound frame exceeds " + MAX_BYTES + " bytes"));
            return;
        }

        // Khi hợp lệ: giữ nguyên đối tượng promise.
        ctx.write(msg, promise);
    }
}
```

### `setFailure` hay `tryFailure`?

- `setFailure(cause)` thường ném `IllegalStateException` nếu promise đã hoàn tất và không thể được set lại.
- `tryFailure(cause)` trả về boolean, không ném chỉ vì promise đã hoàn tất trước đó.
- Dùng `tryFailure` giúp nhánh xử lý lỗi/cancellation đỡ bị lỗi phụ; nếu nó trả về `false`, cần phân tích vì sao thao tác đã complete và không được che giấu double completion có hệ thống.
- Tương tự, `trySuccess` chỉ thích hợp cho handler thật sự chịu trách nhiệm hoàn tất một thao tác thành công, **không** cho observer đang forward.

**Không được** chỉ gọi `ReferenceCountUtil.release(msg)` rồi return: bên gọi sẽ có write future không có kết quả rõ ràng. Cũng không được chỉ `tryFailure(...)` mà quên giải phóng một `ByteBuf` đã bị chặn.

### Khi nào không nên từ chối bằng promise?

Nếu client gửi request sai cú pháp nhưng muốn nhận **response lỗi** theo protocol, lỗi đó có thể được xử lý ở **inbound protocol/business layer**, tạo một response lỗi outbound hợp lệ. `ChannelPromise` của thao tác gửi response vẫn phải thành công/thất bại theo **việc ghi** response ấy; đừng dùng write promise để mã hóa “business error” đã được xử lý hợp lệ.

## 9. Thay đổi message trong outbound mà vẫn giữ completion

Một encoder/transformer có thể biến `Response` thành `ByteBuf`. Với một **write logic → một output message**, có thể giữ cùng promise:

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    if (!(msg instanceof MyResponse)) {
        ctx.write(msg, promise);
        return;
    }

    MyResponse response = (MyResponse) msg;
    ByteBuf encoded = encodeResponse(ctx.alloc(), response);

    // Nếu encoder đã nhận ownership đầu vào và đầu vào là
    // ReferenceCounted, phải release theo đúng hợp đồng.
    // Ví dụ giả định MyResponse là DTO không ReferenceCounted.
    ctx.write(encoded, promise);
}
```

Đây là **snippet minh họa**: `MyResponse`, `encodeResponse` và import `ByteBuf` do ứng dụng định nghĩa. Khi `encodeResponse` có thể ném exception, code production phải xử lý đường lỗi trước khi bàn giao buffer/đầu vào. Nếu encoder tạo buffer rồi không thể forward, buffer đó vẫn cần release và promise cần được fail theo hợp đồng.

Thông thường nên dùng `MessageToMessageEncoder<T>` hoặc `MessageToByteEncoder<T>` của Netty thay vì tự viết toàn bộ ownership/exception handling. Base class codec đảm nhận những bước quan trọng theo hợp đồng, nhưng cần biết chính xác kiểu message và cách encoder phát output.

### Một write logic tách thành nhiều write con: không reuse promise bừa bãi

Giả sử muốn chia một response thành header và body để chuyển tiếp hai lần:

```java
// SAI: dùng cùng promise cho cả hai thao tác con.
ctx.write(header, originalPromise);
ctx.write(body, originalPromise);
```

Promise có một trạng thái terminal; nếu sub-write thứ nhất complete, sub-write thứ hai có thể chưa hoàn tất. Dùng cùng promise cho hai write riêng không biểu diễn đúng “cả hai đã xong”, và có thể gây lỗi double-completion.

Có thể thay bằng:

- Tạo **một frame ByteBuf/CompositeByteBuf hợp lệ** rồi forward bằng **một** promise, nếu phù hợp;
- Hoặc dùng **hai promise con** và một cơ chế **kết hợp kết quả** như `PromiseCombiner` của Netty, để promise gốc chỉ complete khi cả hai write con đã có kết quả.

Mẫu ý tưởng (cần đặt trong đúng executor và bổ sung đầy đủ ownership/error paths):

```java
// Pseudocode: xử lý ở executor đúng của Channel.
// header và body là hai ByteBuf đang thuộc sở hữu handler.
PromiseCombiner combiner = new PromiseCombiner(ctx.executor());
ChannelPromise headerPromise = ctx.newPromise();
ChannelPromise bodyPromise = ctx.newPromise();

combiner.add(headerPromise);
combiner.add(bodyPromise);

ctx.write(header, headerPromise);
ctx.write(body, bodyPromise);

combiner.finish(originalPromise);
// Không gọi setSuccess trên originalPromise.
// Một lệnh flush phù hợp vẫn cần xảy ra sau hai write con.
```

`PromiseCombiner` nằm trong `io.netty.util.concurrent`, kết hợp trạng thái các future đã đăng ký để hoàn tất promise tổng. **Đây là pseudocode cấu trúc**, không phải implementation production đầy đủ: cần xử lý trường hợp write thứ nhất ném exception, buffer chưa bàn giao, promise bị từ chối, flush, cancellation và các yêu cầu executor của phiên bản Netty dùng trong dự án.

Với encoder bình thường, **đừng tách write thủ công nếu không cần**; xử lý đúng một outbound message thường đơn giản, dễ kiểm thử và ít sai ownership hơn.

## 10. Ví dụ hoàn chỉnh: server TCP với observer truyền cùng Promise

Ví dụ sau dùng **Netty 4.x**. Client gửi mỗi request là một dòng UTF-8, server trả `PONG\n` cho `PING`, `ERR unknown_command\n` cho lệnh khác.

Pipeline gồm:

- `LineBasedFrameDecoder` và `StringDecoder` ở inbound để tách message TCP;
- `PingHandler` xử lý lệnh;
- `StringEncoder` mã hóa outbound response;
- `PromiseAuditHandler` ở phía HEAD so với encoder để quan sát outbound `ByteBuf` và giữ **nguyên promise**.

Ví dụ lưu trong `PromisePropagationServer.java`, dự án cần dependency Netty 4.x và Java tương thích.

### 10.1. Source code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

public final class PromisePropagationServer {

    static final class Counters {
        final LongAdder writes = new LongAdder();
        final LongAdder succeeded = new LongAdder();
        final LongAdder failed = new LongAdder();
        final LongAdder outboundBytes = new LongAdder();
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Counters metrics = new Counters();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPipeline(ch.pipeline(), metrics);
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Mỗi child có decoder và handler mới; Counters dùng chung thread-safe.
    static void installPipeline(ChannelPipeline p, Counters metrics) {
        p.addLast("promiseAudit", new PromiseAuditHandler(metrics))
         .addLast("frameDecoder", new LineBasedFrameDecoder(8192))
         .addLast("requestDecoder",
             new StringDecoder(StandardCharsets.UTF_8))
         .addLast("responseEncoder",
             new StringEncoder(StandardCharsets.UTF_8))
         .addLast("business", new PingHandler());
    }

    static final class PromiseAuditHandler
            extends ChannelOutboundHandlerAdapter {
        private final Counters metrics;

        PromiseAuditHandler(Counters metrics) {
            this.metrics = metrics;
        }

        @Override
        public void write(ChannelHandlerContext ctx,
                          Object msg,
                          ChannelPromise promise) {
            metrics.writes.increment();

            // Handler audit nằm SAU StringEncoder trên đường outbound,
            // vì vậy ở giao thức demo msg thường là ByteBuf.
            if (msg instanceof ByteBuf) {
                metrics.outboundBytes.add(
                    ((ByteBuf) msg).readableBytes());
            }

            // Không cố addListener cho voidPromise.
            if (!promise.isVoid()) {
                promise.addListener((ChannelFutureListener) future -> {
                    if (future.isSuccess()) {
                        metrics.succeeded.increment();
                    } else {
                        metrics.failed.increment();
                    }
                });
            }

            // Không thay message, không thay Promise, không complete sớm.
            ctx.write(msg, promise);
        }

        @Override
        public void flush(ChannelHandlerContext ctx) {
            ctx.flush(); // Giữ nguyên chính sách flush của ứng dụng.
        }
    }

    static final class PingHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            String response = command.equals("PING")
                ? "PONG\n"
                : "ERR unknown_command\n";

            // Tạo một promise cho CHÍNH thao tác ghi response này.
            ChannelPromise responsePromise = ctx.newPromise();
            responsePromise.addListener(
                ChannelFutureListener.CLOSE_ON_FAILURE);

            // Promise đi ngược qua encoder, audit và transport.
            ctx.writeAndFlush(response, responsePromise);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Ví dụ đơn giản: ghi log có giới hạn và đóng child Channel.
            System.err.println("Client connection failed: " + cause);
            ctx.close();
        }
    }
}
```

### 10.2. Vì sao ví dụ đúng với chủ đề?

**`PromiseAuditHandler.write` nhận chính promise của `PingHandler`**:

```text
PingHandler:
  p = ctx.newPromise()
  ctx.writeAndFlush("PONG\n", p)
          │
          ▼
StringEncoder:
  String → ByteBuf, promise p gắn với write logic
          │
          ▼
PromiseAuditHandler:
  attach listener(p)
  ctx.write(ByteBuf, p)  ← forwarding cùng p
          │
          ▼
Channel transport:
  xử lý write / flush / pending buffer
          │
          ▼
p.success hoặc p.failure
          │
          ▼
Metrics listener và CLOSE_ON_FAILURE listener quan sát p
```

- Audit chỉ quan sát và forward, **không** tự set success/failure.
- Audit có thể thấy `ByteBuf` đã mã hóa vì outbound đi ngược qua `StringEncoder` trước.
- Counter `writes` tăng khi write đi qua audit; `succeeded`/`failed` tăng khi promise có kết quả.
- Khi caller dùng `voidPromise`, audit vẫn có thể đếm `writes` nhưng **không** có callback completion để cộng `succeeded`/`failed`; do đó các counter hoàn tất không nhất thiết có tổng bằng số write đã thấy.
- `outboundBytes` đếm bytes ứng dụng sau encoder trong **message quan sát được**, **không phải bytes thực tế đi trên mạng nếu sau này thêm TLS hoặc framing**.
- `CLOSE_ON_FAILURE` đóng Channel khi write có kết quả thất bại; không chặn EventLoop chờ future.
- `LineBasedFrameDecoder` giới hạn một dòng inbound ở 8192 byte; outbound muốn an toàn cần thêm hạn mức response, queue, timeout phù hợp.

### 10.3. Một phản hồi có thể chưa gửi xong khi handler đã return

`PingHandler.channelRead0` kết thúc sau `ctx.writeAndFlush(...)` mà không đợi peer. Điều này là đúng đối với server bất đồng bộ. Khi kết quả failure đến sau đó, listener sẽ xử lý theo chính sách.

Nếu handler cần xử lý ACK nghiệp vụ, phải định nghĩa một message ACK riêng từ phía client và ghép bằng request ID/sequence. Promise chỉ theo dõi **outbound write**, không thay thế giao thức xác nhận đó.

## 11. Kiểm thử `EmbeddedChannel`: promise giữ nguyên trên đường write

`EmbeddedChannel` chạy pipeline trong bộ nhớ, cho phép kiểm tra identity của promise, kết quả write và quản lý ByteBuf mà không mở socket thật. Cần JUnit Jupiter và Netty 4.x.

### 11.1. Test pass-through giữ đúng cùng promise

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class PromiseForwardingTest {
    @Test
    void observerForwardsTheOriginalPromise() {
        AtomicReference<ChannelPromise> seen =
            new AtomicReference<>();

        ChannelOutboundHandlerAdapter observer =
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(ChannelHandlerContext ctx,
                                  Object msg,
                                  ChannelPromise promise) {
                    seen.set(promise);
                    ctx.write(msg, promise);
                }
            };

        EmbeddedChannel ch = new EmbeddedChannel(observer);
        ChannelPromise original = ch.newPromise();

        try {
            ByteBuf message = Unpooled.copiedBuffer(
                "PONG\n", StandardCharsets.UTF_8);

            ch.writeAndFlush(message, original);

            assertSame(original, seen.get());
            assertTrue(original.isDone());
            assertTrue(original.isSuccess());

            ByteBuf sent = ch.readOutbound();
            try {
                assertNotNull(sent);
                assertSame(message, sent);
                assertEquals("PONG\n",
                    sent.toString(StandardCharsets.UTF_8));
            } finally {
                if (sent != null) {
                    sent.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test xác nhận:

- `ChannelOutboundHandler.write` nhận **chính `original`**.
- `ctx.write(msg, promise)` giữ identity promise qua observer.
- Khi `EmbeddedChannel` xử lý ghi vào outbound queue, promise hoàn thành thành công.
- Outbound `ByteBuf` được trả về cho test; test release sau khi kiểm tra.

**Giới hạn:** `EmbeddedChannel` ghi vào queue giả lập, không chứng minh TCP thật đã gửi bytes. Vì vậy success trong test chỉ xác nhận kết quả write theo mô phỏng của EmbeddedChannel.

### 11.2. Test từ chối write: failure và release

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PromiseFailureTest {
    @Test
    void rejectingHandlerFailsPromiseAndReleasesBuffer() {
        ChannelOutboundHandlerAdapter reject =
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(ChannelHandlerContext ctx,
                                  Object msg,
                                  ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(
                        new IllegalArgumentException("blocked"));
                }
            };

        EmbeddedChannel ch = new EmbeddedChannel(reject);
        ChannelPromise original = ch.newPromise();
        ByteBuf message = Unpooled.copiedBuffer(
            "too large", StandardCharsets.UTF_8);

        try {
            ch.writeAndFlush(message, original);

            assertTrue(original.isDone());
            assertFalse(original.isSuccess());
            assertTrue(original.cause()
                instanceof IllegalArgumentException);
            assertEquals(0, message.refCnt());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Đây là mẫu **handler chủ ý chặn write**: phải fail promise và release message reference-counted. Test không phụ thuộc việc giả lập socket trả về lỗi; lỗi do policy handler phát ra.

Nếu handler chọn **thành công mà không ghi bytes** (ví dụ một write được cố ý hấp thụ theo giao thức đặc biệt), nó phải định nghĩa rõ semantics và có thể hoàn tất promise thành công khi operation được coi là thực sự hoàn thành. Đây **không** phải hành vi của observer thông thường; không tự nhận rằng bỏ message là write thành công.

### 11.3. Test `write` chưa `flush`

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WriteFlushTest {
    @Test
    void promiseCompletesAfterFlush() {
        EmbeddedChannel ch = new EmbeddedChannel();
        ChannelPromise promise = ch.newPromise();

        try {
            ch.write(Unpooled.copiedBuffer(
                "PONG", StandardCharsets.UTF_8), promise);

            // Trong EmbeddedChannel không có handler tự flush.
            assertFalse(promise.isDone());

            ch.flush();

            assertTrue(promise.isSuccess());

            ByteBuf message = ch.readOutbound();
            try {
                assertNotNull(message);
                assertEquals("PONG",
                    message.toString(StandardCharsets.UTF_8));
            } finally {
                if (message != null) {
                    message.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Đây là kiểm thử về **write/flush separation trong EmbeddedChannel**. Không suy ra một flush tương ứng đúng một syscall, một TCP segment hay peer ACK. Các transport thật còn có thể giữ dữ liệu ở outbound queue nếu peer đọc chậm.

### 11.4. Test toàn pipeline của server

Vì server mục 10 có hàm `installPipeline`, ta có thể dùng cùng cấu hình trong test:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PromisePropagationServerTest {
    @Test
    void pingResponseCompletesTheSameWriteOperation() {
        PromisePropagationServer.Counters metrics =
            new PromisePropagationServer.Counters();

        EmbeddedChannel ch = new EmbeddedChannel();
        PromisePropagationServer.installPipeline(
            ch.pipeline(), metrics);

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "PING\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("PONG\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            assertEquals(1, metrics.writes.sum());
            assertEquals(1, metrics.succeeded.sum());
            assertEquals(0, metrics.failed.sum());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Nếu observer quên `ctx.write(msg,promise)`, test có thể thấy `writes=1` nhưng không có response hoặc promise bị bỏ treo. Nếu observer gọi `promise.setSuccess()` trước khi forward, test success thông thường có thể chưa bắt được lỗi; cần bổ sung case transport/policy failure hoặc instrumentation kiểm tra completion timing.

### 11.5. Vì sao vẫn cần test với socket thật?

`EmbeddedChannel` không kiểm chứng:

- Write một phần khi kernel send buffer đầy;
- Transport NIO/epoll/kqueue và chi phí syscall;
- TCP backpressure do peer đọc chậm;
- TLS handshake, mã hóa và record buffering;
- Khả năng lỗi I/O theo thời điểm đóng connection;
- Độ trễ listener và throughput ở mức tải thực tế.

Với server production, nên làm integration test lắng nghe cổng tạm, client gửi nhiều dòng, đóng khi đang ghi, gửi chậm và đọc response chậm; sau đó kiểm tra promise failure policy, metrics và tài nguyên.

## 12. Promise và `ByteBuf`: quyền sở hữu khi chuyển tiếp

`ByteBuf` thường triển khai `ReferenceCounted`. Chính việc **forward hay chặn** write quyết định ai phải release message, không phải chỉ việc promise đã done hay chưa.

| Trường hợp | Quy tắc ownership |
| --- | --- |
| Handler observer gọi `ctx.write(msg,promise)` | Chuyển quyền sở hữu `msg` sang handler tiếp theo; không release sau khi forward |
| Handler chủ động drop/reject `msg` | Release nếu còn sở hữu reference-counted message; fail original promise |
| Handler biến đổi `ByteBuf` thành buffer mới | Quản lý riêng input và output; chuyển đúng ownership khi write/forward |
| Handler giữ `msg` để ghi sau | Nó phải duy trì ownership cho tới khi bàn giao hoặc cleanup |
| Encoder base class tiêu thụ `ByteBuf` | Tuân thủ hợp đồng auto-release của codec, không double-release |
| Test gọi `readOutbound()` lấy `ByteBuf` | Test sở hữu buffer trả về và phải release |
| Write future báo success | Không cho phép tự release thêm message mà Netty đã sở hữu |

### Ví dụ sai: forward rồi release

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, promise);
    ReferenceCountUtil.release(msg); // SAI: đã bàn giao msg.
}
```

Nếu handler sau còn đọc buffer, có thể gặp `IllegalReferenceCountException` hoặc dữ liệu bị hỏng.

### Ví dụ sai: fail mà không release

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    promise.tryFailure(new IllegalStateException("rejected"));
    // SAI: msg reference-counted vẫn thuộc handler.
}
```

Một failure listener của bên gọi **không tự giải phóng** tài nguyên mà handler đã nuốt. Cần release hoặc chuyển ownership có chủ đích.

### Nếu task outbound được trì hoãn?

Giả sử một handler cần gom/delay message rồi mới chuyển xuống transport. Sau khi chặn `write`, **handler đang chịu trách nhiệm giữ `msg` và `promise`** cho đến lúc:

- Forward thật sự (`ctx.write(msg,promise)` và có flush thích hợp), hoặc
- Fail/cancel và release message khi không còn cần, hoặc
- Channel đóng và cleanup toàn bộ pending writes còn thuộc handler.

Một lỗi rất thường gặp là trì hoãn `ctx.write(msg,promise)` đến **sau** lời gọi `flush()` từ ứng dụng. Nếu handler chỉ forward `write` muộn mà không có cơ chế flush bổ sung, message có thể nằm chờ và promise không complete. Phải quản lý chính xác quan hệ **buffering, write và flush**.

## 13. Threading và listener: tuyệt đối không chặn EventLoop

Netty thường chạy xử lý I/O và callback liên quan Channel trên `EventLoop`. Nếu gắn listener vào write future, **đừng thực hiện JDBC blocking, `Thread.sleep`, `Future.get` hoặc `sync` trong listener**.

Mẫu bất đồng bộ:

```java
ChannelFuture result = ctx.writeAndFlush(response);
result.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        metrics.recordWriteSuccess(); // Thao tác nhỏ.
    } else {
        metrics.recordWriteFailure(future.cause());
        future.channel().close();
    }
});
```

`metrics` là service metric cần được định nghĩa. Không ghi log payload lớn, không dump toàn bộ stack trace trên EventLoop ở tốc độ cao.

### Khác nhau giữa `ChannelPromise` và `CompletableFuture`

Java `CompletableFuture<T>` thường đại diện cho **kết quả nghiệp vụ bất đồng bộ**. `ChannelPromise` đại diện cho **kết quả thao tác I/O với Channel**. Hai việc không cùng nghĩa:

```text
CompletableFuture<Response> businessFuture:
    "Đã tính xong response chưa?"

ChannelFuture writeFuture:
    "Thao tác ghi response ra Channel đã hoàn tất chưa?"

Application ACK:
    "Peer đã nhận/xử lý message theo hợp đồng chưa?"
```

Ví dụ phối hợp (cần định nghĩa các dependency và hạn mức queue):

```java
businessFuture.whenComplete((response, failure) -> {
    try {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }

            if (failure != null) {
                ctx.close();
                return;
            }

            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        });
    } catch (RejectedExecutionException shutdown) {
        // Executor của handler/Channel đã dừng;
        // dọn tài nguyên mà callback còn sở hữu.
    }
});
```

`businessFuture`, `response` và import `RejectedExecutionException` ở đây là thành phần của ví dụ tích hợp, không phải server tự chạy. Nếu handler dùng custom `EventExecutorGroup`, `ctx.executor()` có thể khác `channel.eventLoop()`. Hãy gửi cập nhật state về đúng executor sở hữu nó.

### `sync()` và `await()` dùng ở đâu?

Phù hợp trong `main` hoặc test thread khi cần khởi động server:

```java
Channel server = bootstrap.bind(9000).sync().channel();
server.closeFuture().sync();
```

Không phù hợp bên trong `channelRead0`, outbound `write` hoặc write listener:

```java
// SAI trên EventLoop: có thể deadlock / BlockingOperationException.
ctx.writeAndFlush(response).sync();
```

**Mục tiêu của Future/Promise là không giữ EventLoop chờ I/O**; thay chờ đồng bộ bằng listener hoặc bước continuation.

## 14. Cancellation, timeout và vòng đời Channel

Một request có thể có ba timeout khác nhau:

1. **Business deadline:** nghiệp vụ tính kết quả quá lâu;
2. **Write deadline:** thao tác ghi vào Channel không hoàn thành trong thời gian cho phép;
3. **Application ACK deadline:** peer không trả xác nhận nghiệp vụ đúng hạn.

Không nên dùng `ChannelPromise` để trộn ba deadline làm một. Ví dụ một write future success **không tự hủy application ACK timeout**, trừ khi giao thức đã xác định như vậy.

### Khi Channel bị đóng

Nếu Channel đóng trước khi xử lý hết pending writes, các promise tương ứng có thể thất bại theo cơ chế Channel/transport. Nếu **handler tùy chỉnh đang giữ message trong queue riêng mà chưa chuyển cho Netty**, handler đó phải chịu trách nhiệm fail/cancel promise và release message khi `channelInactive`/`handlerRemoved` hoặc cơ chế cleanup phù hợp xảy ra.

### Hủy future không phải thu hồi tất cả bytes

Ngay cả khi một future cho phép cancel, hủy theo API **không bảo đảm** thu hồi bytes đã được transport ghi vào kernel hoặc ngăn peer nhìn thấy dữ liệu. Không coi `cancel` như thao tác transactional rollback.

### Theo dõi timeout

Netty có những handler như `WriteTimeoutHandler` cho một số chính sách timeout write. Khi dùng phải hiểu vị trí trong pipeline, semantics của write future và cách xử lý khi timeout; không dùng nó như bằng chứng peer đã nhận/đọc message.

Với request/response cần deadline nghiệp vụ, nên có request ID, timeout task, cleanup và kiểm tra trạng thái trước khi gửi response trễ. Không block EventLoop bằng sleep để “đợi response”.

## 15. `voidPromise()`, progressive promise và những lựa chọn nâng cao

### `voidPromise()`

Một số API Netty cung cấp `ctx.voidPromise()` hoặc `channel.voidPromise()` để giảm overhead khi **cố ý không cần quan sát completion thông thường**. Nhưng:

- Không thể dùng nó như promise có listener thông thường để theo dõi success/failure.
- Khi tự viết outbound observer, kiểm tra `promise.isVoid()` trước khi `addListener`, nếu không handler có thể ném lỗi khi gặp write dùng void promise.
- Không nên dùng ở thao tác quan trọng cần biết write đã thất bại hay chưa.
- Không dùng `voidPromise` với cơ chế tổng hợp nhiều kết quả đòi hỏi listener.
- Nếu handler downstream yêu cầu promise có khả năng theo dõi completion, phải dùng loại thích hợp.
- Việc sử dụng void promise phụ thuộc ngữ cảnh/khả năng xử lý lỗi và cần được cân nhắc kỹ, không chọn để chữa lỗi “quá nhiều callback”.

Bắt đầu bằng `ctx.newPromise()` hoặc `ctx.writeAndFlush(msg)` và listener rõ ràng dễ kiểm soát hơn. Chỉ tối ưu void promise sau khi đã đo overhead và có chính sách quan sát lỗi khác.

### `ChannelProgressivePromise`

Netty cũng có khái niệm promise tiến độ cho một số thao tác dài như truyền nội dung lớn. Nó cho phép báo **tiến độ** và trạng thái hoàn tất theo hợp đồng của API phù hợp. Tiến độ đó vẫn không đồng nghĩa peer đã đọc dữ liệu.

Đối với message nhỏ thông thường, `ChannelPromise` là đủ; không nên mang progressive API vào mọi handler.

### `PromiseCombiner`

`PromiseCombiner` hữu ích khi một outbound write logic tạo nhiều write con. Hãy giữ một **promise gốc đại diện kết quả tổng**, gắn các promise con đúng executor rồi finish combiner với promise gốc. Không chia một promise đơn cho nhiều operation độc lập và không tự báo success sớm.

## 16. TLS, codec và transport không thay đổi hợp đồng Promise

Khi pipeline có `SslHandler`:

```text
Business Response
    → Protocol encoder
    → Frame encoder
    → SslHandler (TLS encryption)
    → Transport / socket

ChannelPromise vẫn theo dõi thao tác write logic qua pipeline.
```

Một future write success **không** chứng minh TLS handshake của kết nối khác đã hoàn thành đúng hoặc peer đã giải mã/xử lý message. Handshake có future/event riêng, ví dụ `SslHandler.handshakeFuture()`; application acknowledgment lại là bước khác.

Codec outbound cũng có thể biến một object thành `ByteBuf` hoặc nhiều phần, trong khi promise vẫn đại diện cho operation do bên gọi yêu cầu. Đừng tự gắn completion semantics vào từng mảnh TCP/TLS record.

### TCP và UDP

- **TCP:** Byte stream, transport có thể partial write, buffer và retry theo readiness; success không phải ACK tầng ứng dụng.
- **UDP:** Datagram có ranh giới, write promise của Netty thông báo kết quả thao tác gửi theo transport; **không bảo đảm datagram được peer nhận**, không có cơ chế retransmission/ordering của TCP.
- **Native epoll/kqueue hoặc NIO:** Lời gọi cụ thể tới kernel có thể khác nhau; hợp đồng `ctx.write(msg,promise)` và việc listener quan sát trạng thái vẫn là phần API Netty bạn cần dựa vào.

Nếu một ứng dụng yêu cầu “gửi cho client xong thì database commit”, việc dựa **chỉ** vào ChannelFuture success là không đủ để xác nhận client xử lý thành công. Cần thiết kế giao thức xác nhận, tính idempotent và transaction boundary phù hợp.

## 17. Promise, backpressure và số lượng write pending

Bản thân promise **không ngăn ứng dụng tạo vô hạn write**. Nếu producer gửi nhanh hơn peer đọc, outbound buffer Netty và các queue riêng có thể tích tụ message/promise chưa hoàn tất.

Các cơ chế liên quan:

- `ChannelOption.WRITE_BUFFER_WATER_MARK`: ngưỡng high/low cho pending outbound bytes ở Netty.
- `Channel.isWritable()`: tín hiệu khả năng ghi; không phải lời hứa mọi write sẽ hoàn tất tức thì.
- `channelWritabilityChanged(...)`: sự kiện thay đổi khả năng ghi.
- Listener của từng write future: biết kết quả hoàn tất/thất bại của operation đó.
- Application in-flight limit: giới hạn số request và tổng bytes đang chờ của producer.

```mermaid
flowchart LR
    P["Producer tạo responses"] --> Q["Application queue / in-flight"]
    Q --> N["Netty outbound buffer + promises"]
    N --> K["Kernel send buffer"]
    K --> C["Slow client"]
    N -. "isWritable / watermarks" .-> P
    N -. "Future listeners" .-> Q
```

Một mô hình điều tiết có thể giữ permit cho số response đang gửi, trả permit khi future hoàn tất, nhưng phải xử lý cả **success, failure, cancellation và đóng Channel**. Nếu hoàn tất một promise mà peer vẫn chưa xử lý nghiệp vụ, permit đó chỉ áp dụng cho **giới hạn write**, không phải số request chưa được ACK ở tầng ứng dụng.

Ví dụ ý tưởng:

```java
ChannelFuture f = ctx.writeAndFlush(response);
f.addListener((ChannelFutureListener) result -> {
    try {
        if (!result.isSuccess()) {
            recordFailure(result.cause());
        }
    } finally {
        pendingWrites.decrementAndGet();
        maybeResumeProducer();
    }
});
```

`pendingWrites` và `maybeResumeProducer()` do ứng dụng định nghĩa; phải **tăng counter/giữ permit trước khi khởi phát write**, phối hợp với thread owner phù hợp và tránh resume producer vô hạn trong EventLoop callback. Nếu write được từ chối trước khi delegate, không được để permit bị mất.

## 18. Chẩn đoán lỗi Promise không hoàn thành

| Triệu chứng | Khả năng thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Future mãi `isDone()==false` | Handler nuốt `write`; thiếu flush; queue riêng không resume | Kiểm tra `ctx.write(msg,promise)`, `flush` và pending task |
| Listener báo success quá sớm | Handler gọi `setSuccess()` trước transport | Bỏ manual completion ở observer |
| Listener của caller không chạy dù bytes được gửi | Handler forward bằng `ctx.newPromise()` và bỏ promise gốc | Forward cùng promise |
| `IllegalStateException` double complete | Một promise được set hai lần hoặc dùng cho hai sub-writes | Mỗi operation con có promise riêng; combine kết quả |
| ByteBuf leak khi reject | Fail promise nhưng không release msg | Release message khi tiêu thụ/drop |
| `IllegalReferenceCountException` | Forward rồi release; encoder double-release | Audit ownership ở mỗi handler |
| Gửi bytes nhưng client không nhận đúng format | Encoder/outbound order sai, thiếu framing | Vẽ chiều TAIL→HEAD, kiểm thử wire format |
| Promise fail khi Channel đóng | Pending writes không thể hoàn tất | Xử lý close/cleanup và listener fail |
| CPU cao với nhiều pending listener | Callback nặng hoặc quá nhiều write nhỏ | Giới hạn in-flight, batch hợp lý, listener nhẹ |
| TLS handshake xong nhưng response không hợp lệ | Pipeline TLS/codec order sai | Kiểm tra `SslHandler` và từng frame |
| `isWritable()==false` lâu | Slow consumer/kernel send buffer đầy | Backpressure, giới hạn queue và đo TCP |
| EmbeddedChannel PASS nhưng real TCP lỗi | Chưa test partial writes, TLS, network failures | Integration test socket thật |

### Quy trình debug có thứ tự

1. Xác định **bên tạo** promise: ai gọi `ctx.newPromise()` / `writeAndFlush`?
2. Vẽ **outbound chain từ vị trí gọi** về HEAD. Handler nào nhận `write`?
3. Kiểm tra từng override `write(ctx,msg,promise)`: forward hay tiêu thụ? Nếu forward, có giữ **cùng** promise không?
4. Kiểm tra encoder: có đổi message, release input, tạo output và chuyển quyền sở hữu đúng không?
5. Kiểm tra `flush`: application đã flush chưa? Có handler nào nuốt `flush` không?
6. Kiểm tra vòng đời Channel: active/writable, close, handler removed, queue riêng?
7. Kiểm tra terminal state: `isDone`, `isSuccess`, `cause` (khi done), listener có được gắn?
8. Dùng `EmbeddedChannel` test success/failure/identity trước khi thử socket thật.
9. Với tải lớn, đo pending writes, queue time, latency, direct memory và slow consumers.
10. Kiểm tra protocol ACK nếu yêu cầu biết peer **xử lý** dữ liệu, không dùng write future thay thế.

## 19. Sai lầm thường gặp

1. **“Handler outbound nào cũng tạo promise mới.”** Sai: pass-through phải giữ promise từ bên gọi.
2. **“`ctx.write` return nghĩa là write thành công.”** Sai: trạng thái được quan sát qua future/promise.
3. **“Observer có thể `promise.setSuccess()` để khỏi phải chờ.”** Sai: làm sai kết quả và completion timing.
4. **“Cứ gọi `ctx.write(msg)` là đủ khi đã được truyền `promise`.”** Sai: nếu bỏ promise gốc, caller có thể không bao giờ nhận kết quả.
5. **“Nuốt write mà không release/complete không sao.”** Sai: vừa leak vừa treo future.
6. **“`write` tự flush.”** Sai: `write` và `flush` là hai thao tác riêng; `writeAndFlush` kết hợp cả hai.
7. **“Outbound observer nên gọi `writeAndFlush` trong `write`.”** Sai: thay đổi batching/latency semantics.
8. **“Gọi `ctx.write(msg,promise)` rồi release msg.”** Sai: quyền sở hữu đã chuyển.
9. **“Dùng cùng promise cho hai write con vẫn báo khi cả hai xong.”** Sai: cần aggregate completion.
10. **“Write future success chứng minh client đã đọc.”** Sai: cần protocol/application ACK.
11. **“Listener an toàn để gọi JDBC hoặc `sync`.”** Sai: có thể chạy trên EventLoop, gây blocking.
12. **“Promise failure tự dọn mọi ByteBuf bị handler nuốt.”** Sai: bên sở hữu buffer phải release đúng cách.
13. **“Khi dùng TLS, write success đồng nghĩa TLS peer đã xác thực.”** Sai: handshake/certificate có trạng thái khác.
14. **“`voidPromise` dùng được mọi chỗ để tối ưu.”** Sai: không phù hợp nơi cần listener/error observation.
15. **“EmbeddedChannel chứng minh network delivery.”** Sai: đó là pipeline/transport mô phỏng trong bộ nhớ.

## 20. Bài tập thực hành

### Bài A — Sửa handler sai

Cho mã:

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    inspect(msg);
    ctx.write(msg, ctx.newPromise());
    promise.setSuccess();
}
```

Hãy sửa thành observer trong suốt, giải thích vì sao hai dòng cuối sai và viết `EmbeddedChannel` test chứng minh identity của promise không thay đổi.

### Bài B — Thêm giới hạn outbound frame

Thiết kế `OutboundSizeGuard` đứng sau encoder trên đường outbound, giới hạn payload 16 KiB. Với message hợp lệ, forward cùng promise. Với message vượt hạn mức, release và fail promise. Test cả hai trường hợp; đặc biệt kiểm tra `refCnt()==0` của buffer bị từ chối.

### Bài C — Thử `write`/`flush`

Tạo hai `ByteBuf` A và B, gọi `write(A,pA)`, `write(B,pB)` trước `flush()`. Trong `EmbeddedChannel`, xác nhận không có kết quả hoàn tất trước khi flush theo cấu hình test và cả hai promise hoàn tất khi flush thành công. Không suy số TCP packet từ test này.

### Bài D — Một response, hai write con

Thử xây encoder phát header và body bằng hai write khác nhau. Giải thích vì sao không truyền cùng `originalPromise` cho cả hai. Dùng promise con và `PromiseCombiner` hoặc đóng gói một frame buffer để giữ hợp đồng “hoàn tất khi toàn bộ logical response đã được xử lý”. Bổ sung test giả lập một write con lỗi.

### Bài E — Promise và business ACK

Thiết kế giao thức request ID, server gửi `RESPONSE <id>` và client trả `ACK <id>`. So sánh thời điểm:

- Business service hoàn thành;
- Channel write future success;
- Client ACK đến;
- Client thực sự commit hành động (nếu hợp đồng yêu cầu).

Cho một tình huống client disconnect sau khi write future success nhưng trước ACK. Xác định trạng thái request và chính sách retry/idempotency.

### Bài F — Outbound slow consumer

Gửi nhiều response lớn tới client đọc chậm. Đo `isWritable()`, pending writes, thời gian listener hoàn thành và direct memory. Thiết kế giới hạn producer/in-flight; kiểm tra tài nguyên được dọn khi client đóng và các promise fail.

### Câu hỏi tự đánh giá

1. `ChannelFuture` và `ChannelPromise` khác nhau về khả năng nào?
2. Vì sao `ChannelOutboundHandler.write` cần tham số `ChannelPromise`?
3. Handler chỉ quan sát phải gọi gì để chuyển tiếp write và kết quả?
4. Vì sao `promise.setSuccess()` trước `ctx.write(...)` là lỗi?
5. `ctx.write` và `ctx.writeAndFlush` khác nhau thế nào?
6. Nếu handler drop một `ByteBuf` outbound, nó cần xử lý những gì?
7. Khi nào dùng `tryFailure` thay vì `setFailure`?
8. Outbound từ `ctx.writeAndFlush` bắt đầu ở đâu trong pipeline?
9. Một logical write tạo hai write con nên hoàn tất promise tổng như thế nào?
10. Listener của write future có bảo đảm chạy trên một thread worker riêng không?
11. `sync()` bên trong EventLoop callback có thể gây vấn đề gì?
12. `Channel.isWritable()` và promise completion khác nhau ra sao?
13. Vì sao write future success không thay cho application ACK?
14. Khi nào `voidPromise()` không phù hợp?
15. Trong `EmbeddedChannel`, làm sao test outbound handler giữ đúng identity promise?

## 21. Ghi nhớ

**`ChannelPromise` là đối tượng hoàn tất của một thao tác outbound write logic.** Handler outbound chỉ quan sát phải **forward cùng `msg` và cùng `promise`** bằng `ctx.write(msg,promise)`, đồng thời chuyển tiếp `flush` khi cần. Đừng tự set success/failure nếu đã bàn giao write; nếu **chủ động từ chối** message, phải fail promise và giải phóng những dữ liệu reference-counted mình còn sở hữu. Khi một operation sinh nhiều write con, hãy **tổng hợp kết quả** thay vì dùng chung một promise sai mục đích. Dùng listener thay vì chặn EventLoop; phân biệt write success với peer ACK; bảo vệ hệ thống bằng giới hạn ByteBuf, in-flight requests, backpressure, timeout và các test `EmbeddedChannel` kết hợp kiểm thử TCP/TLS thật.

