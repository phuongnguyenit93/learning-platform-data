# Double release, use-after-release và IllegalReferenceCountException

> **Chương: Quản lý tham chiếu**  
> Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, người học xây client/server TCP/UDP bất đồng bộ với `EventLoop`, `ChannelPipeline`, codec, `ByteBuf`, TLS và backpressure. Bài này tập trung vào ba lỗi quản lý tham chiếu: **double release**, **use-after-release** và **`IllegalReferenceCountException`**. Mục tiêu là xác định ranh giới quyền sở hữu, chẩn đoán nguyên nhân thực, quản lý các đường lỗi và kiểm thử bằng `EmbeddedChannel` thay vì chỉ “thêm retain/release cho hết exception”.

## 1. Bối cảnh: một biến Java không bảo đảm ByteBuf vẫn hợp lệ

`ByteBuf` biểu diễn vùng chứa byte có thể được Netty cấp phát trên heap hoặc vùng nhớ direct/pooled. Khác với một object Java đơn giản, phần tài nguyên mà `ByteBuf` quản lý có vòng đời **reference counting**.

Một biến vẫn có thể giữ reference Java tới wrapper `ByteBuf` trong khi reference count đã về 0. Khi đó, Netty có thể đã trả vùng nhớ nền cho allocator và tái sử dụng cho công việc khác. Vì thế, không được kết luận “biến còn tồn tại nên chắc chắn đọc được”.

~~~java
ByteBuf response = ctx.alloc().buffer(4);
response.writeInt(42);

ctx.writeAndFlush(response); // Chuyển ownership sang outbound pipeline.

// SAI: caller không còn quyền dùng response.
response.setInt(0, 123);
response.release();
~~~

Nếu outbound pipeline đã release, các dòng sau có thể gây `IllegalReferenceCountException`. Nếu refCnt chưa về 0, thao tác vẫn **vi phạm hợp đồng ownership** và có thể sửa buffer đúng lúc Netty đang sử dụng.

**Nguyên tắc chính:** *Chỉ truy cập `ByteBuf` khi đang nắm một quyền tham chiếu hợp lệ và chưa chuyển quyền đó cho thành phần khác.*

### 1.1. Ba khái niệm phải tách bạch

| Khái niệm | Ý nghĩa | Hiểu lầm phổ biến |
|---|---|---|
| Java reference | Biến, field, queue hoặc lambda còn trỏ đến wrapper | “Có biến nghĩa là vẫn được dùng” |
| Reference count | Số quyền tham chiếu đang giữ tài nguyên | “`refCnt()>0` nghĩa là mọi người có biến đều được dùng” |
| Logical ownership | Ai được phép dùng, ai phải bàn giao hoặc release | “Có thể release ở nhiều nơi cho chắc” |

`refCnt() > 0` **không trả lại quyền** cho owner đã bàn giao buffer. Ví dụ sau `ctx.fireChannelRead(msg)`, message có thể vẫn đang sống do downstream giữ một quyền, nhưng handler upstream không được tự release hay chỉnh nội dung.

### 1.2. Ba dạng lỗi liên quan nhưng khác nhau

| Dạng lỗi | Điều đã xảy ra | Hậu quả |
|---|---|---|
| **Double release / over-release** | Cố giảm quá số quyền tham chiếu sở hữu | Exception, tài nguyên giải phóng quá sớm |
| **Use-after-release / use-after-handoff** | Sử dụng buffer khi không còn quyền, hoặc sau khi tài nguyên kết thúc | Exception, dữ liệu sai, race/corruption |
| **Memory leak** | Giữ quyền tham chiếu mà không release | Direct/heap memory tăng, GC không khắc phục kịp |

Leak là **release thiếu**; double release là **release thừa**. Cả hai có thể cùng xuất hiện ở một hệ thống nhưng không nên sửa giống nhau.

## 2. Vòng đời refCnt và nguyên tắc một quyền

`ByteBuf` thường triển khai `io.netty.util.ReferenceCounted` với:

- `refCnt()`: số tham chiếu của tài nguyên;
- `retain()`/`retain(int)`: tăng số quyền;
- `release()`/`release(int)`: trả quyền, giảm số tham chiếu;
- `touch()`/`touch(hint)`: bổ sung dấu vết cho leak detection khi cấu hình phù hợp.

Ví dụ với buffer được cấp phát thông thường:

~~~java
ByteBuf b = Unpooled.buffer(8);

System.out.println(b.refCnt()); // Thường là 1.
b.retain();                      // 1 -> 2

boolean first = b.release();     // 2 -> 1, trả về false.
boolean finalOne = b.release();  // 1 -> 0, trả về true.

// Không truy cập hoặc retain b sau thời điểm final release.
~~~

Giá trị trả về `false` của `release()` không nghĩa là release không thành công. Nó có nghĩa tài nguyên **vẫn còn quyền tham chiếu khác**. `true` chỉ cho biết lần giảm vừa rồi đưa refCnt về 0.

### 2.1. Timeline quyền sở hữu

~~~text
Owner A tạo buffer
       refCnt = 1
          |
          +-- retain thêm một quyền để giao cho B
          v
       refCnt = 2
          |
          +-- A release quyền của A
          v
       refCnt = 1  (B hợp lệ; A KHÔNG còn quyền)
          |
          +-- B release quyền của B
          v
       refCnt = 0  (không ai được dùng tài nguyên)
~~~

**Chú ý:** tại refCnt=1 sau khi A release, A không được đọc hay ghi qua reference cũ. Còn một quyền thuộc B, không phải quyền “dùng chung tự do”.

### 2.2. Mô hình kiểm toán

Có thể hình dung:

\[
\text{Quyền đang tồn tại} = \text{quyền ban đầu} + \text{retain} - \text{release}
\]

Nhưng ownership không chỉ là phép cộng: mỗi quyền còn có **người chịu trách nhiệm**. Khi chuyển quyền thành công, owner cũ không tiếp tục dùng; owner mới phải release khi hoàn tất hoặc chuyển tiếp tiếp.

### 2.3. Các phương thức không thay thế release

`clear()` đặt lại `readerIndex`/`writerIndex`, `discardReadBytes()` thay đổi vị trí dữ liệu, `capacity()` liên quan dung lượng. Chúng **không** thay `release()`. Gán `buf=null` cũng không thay hợp đồng reference counting, vì vùng nhớ direct/pooled có thể cần release trước khi GC thu hồi object wrapper.

## 3. Double release: các nguyên nhân điển hình

Double release là cố release một quyền đã release trước đó, hoặc hai component cùng tin rằng họ sở hữu **một quyền duy nhất**.

### 3.1. Lỗi tối giản

~~~java
ByteBuf b = Unpooled.buffer(4);

b.release(); // 1 -> 0
b.release(); // Sai: refCnt không còn quyền để giảm.
~~~

Trong các Netty reference-counted buffers phổ biến, dòng thứ hai ném `IllegalReferenceCountException`. Mục tiêu học là tránh dòng thứ hai, không phải bắt exception rồi tiếp tục.

### 3.2. Release trong finally sau khi write

~~~java
ByteBuf out = ctx.alloc().buffer();
try {
    out.writeInt(123);
    ctx.writeAndFlush(out); // Đã bàn giao cho Netty.
} finally {
    out.release();          // Sai: có thể double release.
}
~~~

`finally` không phân biệt code đã chuyển ownership hay chưa. Sau `writeAndFlush`, outbound pipeline nhận quyền xử lý message, gồm việc release theo contract. Caller không được “dọn thêm cho chắc”.

Đúng hơn: builder giữ buffer trong lúc xây; khi chưa bàn giao mà xây lỗi thì builder release; khi đã bàn giao thì không release ở caller. Nếu API có thể ném đồng bộ sau khi đã nhận ownership, phải dựa vào contract API cụ thể, không đoán quyền sở hữu từ việc có exception.

### 3.3. Release thủ công trong SimpleChannelInboundHandler

~~~java
final class WrongHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {

        parse(msg);
        msg.release(); // Sai với autoRelease mặc định.
    }
}
~~~

`SimpleChannelInboundHandler` với `autoRelease=true` tự release message phù hợp sau `channelRead0`. Nếu code release thêm ở trong callback, lớp cha sẽ release lần nữa sau khi callback trả về.

Đúng nếu xử lý tại chỗ:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    parse(msg);
    // Lớp cơ sở auto-release.
}
~~~

Nếu thực sự dùng constructor `super(false)` để tắt auto-release, bạn phải tự release hoặc bàn giao message ở **tất cả đường**. Đây là thay đổi ownership, không đơn thuần sửa một dòng để hết lỗi.

### 3.4. Forward rồi release

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // Sai: đã chuyển quyền downstream.
}
~~~

Handler phía sau có thể release ngay trong cùng call stack. Không được bọc `fireChannelRead` bằng `finally { release(msg); }`.

Chọn một trong hai đường:

~~~java
// Chuyển ownership.
ctx.fireChannelRead(msg);
// Không truy cập msg sau đó.
~~~

~~~java
// Tiêu thụ tại đây, không forward.
try {
    consume(msg);
} finally {
    ReferenceCountUtil.release(msg);
}
~~~

## 4. Use-after-release và use-after-handoff

Use-after-release là truy cập `ByteBuf` khi tài nguyên không còn reference count hợp lệ. Use-after-handoff là truy cập **sau khi đã chuyển ownership**, kể cả khi refCnt còn dương.

Hai lỗi này có thể biểu hiện giống nhau nhưng use-after-handoff đôi khi không ném exception ngay.

### 4.1. Sai: offload ByteBuf từ callback có auto-release

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    workerPool.execute(() -> {
        int command = msg.readInt(); // Có thể chạy sau auto-release.
        executeCommand(command);
    });
}
~~~

Diễn tiến:

~~~text
EventLoop: channelRead0(msg)
          -> workerPool.execute(task)
          -> callback kết thúc
          -> SimpleChannelInboundHandler auto-release msg
Worker:   -> task bắt đầu, cố readInt() từ msg hết lifetime
~~~

Không có cách nào “chờ worker chạy nhanh hơn” để sửa vững chắc. Thiết kế phải đảm bảo lifetime hoặc sử dụng snapshot độc lập.

### 4.2. Cách A: copy dữ liệu trước khi offload

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    int n = msg.readableBytes();
    if (n > MAX_FRAME_BYTES) {
        ctx.close();
        return;
    }

    byte[] snapshot = new byte[n];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        workerPool.execute(() -> process(snapshot));
    } catch (RejectedExecutionException overloaded) {
        ctx.close();
    }

    // msg tiếp tục được auto-release bởi handler.
}
~~~

`workerPool`, `MAX_FRAME_BYTES` và `process` là thành phần ứng dụng. `snapshot` độc lập với ByteBuf. Nếu array có thể bị nhiều thread sửa, vẫn cần quy tắc owner hoặc dữ liệu bất biến; nhưng lỗi use-after-release của ByteBuf đã được loại bỏ.

### 4.3. Cách B: retain một quyền riêng cho task

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ByteBuf ownedByTask = msg.retainedDuplicate();

    try {
        workerPool.execute(() -> {
            try {
                parseReadonly(ownedByTask);
            } finally {
                ownedByTask.release();
            }
        });
        // Sau execute thành công, handler không dùng ownedByTask nữa.
    } catch (RejectedExecutionException rejected) {
        ownedByTask.release(); // Task chưa được nhận.
        ctx.close();
    }
}
~~~

Cách này chỉ đúng khi pool có hợp đồng ownership phù hợp. Nếu task bị lấy khỏi queue trước khi chạy (ví dụ `shutdownNow()`), `finally` trong task sẽ **không được thực thi**; cần một cơ chế release cho task chưa chạy.

`retainedDuplicate()` tăng refCnt và tạo view có cursor riêng, **không copy bytes** và không làm nội dung thread-safe. Worker phải tránh đọc khi một owner khác mutate cùng dữ liệu nền.

### 4.4. Sai: giữ ByteBuf trong field hoặc closure

~~~java
final class StaleBufferHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    ByteBuf last;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        last = msg; // Không retain/copy.
    }

    void later() {
        inspect(last); // Có thể đã release.
    }
}
~~~

Lưu `msg` vào field, map, list, callback hoặc lambda không tăng `refCnt()`. Nếu cần lưu, dùng quyền sở hữu rõ ràng và giải phóng khi thay thế, khi Channel inactive, khi task hủy hoặc timeout.

## 5. IllegalReferenceCountException: dấu hiệu và chẩn đoán

Netty có `io.netty.util.IllegalReferenceCountException` để báo nhiều thao tác reference count không hợp lệ:

- `release()` một tài nguyên đã về `refCnt=0`;
- `retain()` sau khi tài nguyên đã được giải phóng;
- Cố tăng/giảm refCnt vượt phạm vi hợp lệ;
- Một số thao tác đọc/ghi khi implementation kiểm tra buffer không còn accessible.

Ví dụ log minh họa:

~~~text
io.netty.util.IllegalReferenceCountException: refCnt: 0, decrement: 1
    at io.netty.util...
    at app.MyHandler.channelRead0(...)
~~~

Không so khớp chuỗi `"decrement: 1"` để quyết định lỗi được sửa. Format error, stack trace và nơi xuất hiện phụ thuộc Netty version, allocator và call path.

### 5.1. Ý nghĩa của những tín hiệu phổ biến

| Dấu hiệu | Gợi ý | Không được kết luận vội |
|---|---|---|
| `refCnt: 0` khi release | Đã hết quyền trước lần release hiện tại | Chính method đang ném lỗi là nơi release đầu tiên |
| `refCnt: 0` khi retain | Retain quá muộn sau giải phóng | Chỉ thêm retry là đủ |
| Exception trong `channelRead0` | Handler có thể release hoặc dùng sai buffer | Không có handler upstream nào liên quan |
| Exception trong codec | Input/output ownership hoặc view có vấn đề | Codec Netty chắc chắn có bug |
| Exception trong outbound write | Caller hoặc một outbound handler có thể dùng sau handoff | Future failure đồng nghĩa caller lấy lại buffer |
| Chỉ xảy ra dưới tải | Lifetime/race/queue scheduling có thể là yếu tố | Tăng thread tự sửa ownership |

Một stack trace thường cho thấy **nơi phát hiện lỗi**, không nhất thiết là **nơi lỗi ownership bắt đầu**. Ví dụ buffer bị release sai trong decoder rồi business handler mới đọc và ném exception.

### 5.2. Checklist điều tra có thứ tự

1. Xác định buffer/message cụ thể và Channel nào liên quan; không log payload nhạy cảm.
2. Xác định handler hiện tại và loại handler cha: có auto-release không?
3. Tìm `fireChannelRead`, `writeAndFlush`, `out.add`, `retain`, `release` trên đường đi.
4. Với codec, xem ai release input, ai nhận output.
5. Với `ByteBufHolder`, kiểm tra holder và `content()` có dùng chung ref-count lifecycle không.
6. Với `slice`/`duplicate`, kiểm tra có retained trước khi parent release không.
7. Với executor, kiểm tra task rejected, task bị cancel trước khi chạy và shutdown queue.
8. Với write failure, kiểm tra callback có release message đã bàn giao không.
9. Tạo reproduction bằng `EmbeddedChannel` để xác minh refCnt tại ranh giới **còn sở hữu**.
10. Khi cần, chạy integration test socket thật cho TLS, fragmentation, slow reader và reconnect.

Không dùng `refCnt()>0` làm phép kiểm tra xem một handler đã mất quyền có được quyền dùng lại buffer hay không.

### 5.3. Không phải mọi vi phạm đều ném exception

Một số implementation kiểm tra accessibility ở nhiều method; một số đường sử dụng bộ nhớ chia sẻ hoặc pooled memory có thể không bắt lỗi ngay. Code đọc được dữ liệu sau khi đã bàn giao hoặc release **không có nghĩa đó là hợp lệ**.

Reference counting là một phần cơ chế quản lý tài nguyên; ownership là hợp đồng ở tầng thiết kế.

## 6. Những view chia sẻ memory: slice, duplicate và retained

| API | Bytes nền | Có tự tăng refCnt? | Hệ quả |
|---|---|---|---|
| `slice(index,length)` | Chia sẻ | Không | Không có quyền lifetime riêng |
| `readSlice(length)` | Chia sẻ | Không | Source readerIndex tiến lên |
| `duplicate()` | Chia sẻ | Không | Có thể có cursor riêng, refcount chung |
| `retainedSlice(index,length)` | Chia sẻ | Có | Phải release quyền retain |
| `readRetainedSlice(length)` | Chia sẻ | Có | Source reader tiến lên, release retained view |
| `retainedDuplicate()` | Chia sẻ | Có | Chỉ số riêng, bytes nền vẫn shared |
| `copy(...)` | Độc lập | Tạo buffer mới | Buffer copy cũng cần release |

### 6.1. Sai: tưởng parent và non-retained slice có hai quyền

~~~java
ByteBuf parent = Unpooled.buffer(8);
parent.writeInt(123);

ByteBuf view = parent.slice(0, 4);

view.release();   // Đã trả quyền tham chiếu chung.
parent.release(); // Sai: double release.
~~~

`slice()` không tăng refCnt, nên không thể release parent và view như hai quyền tách biệt.

### 6.2. Đúng: tạo retained view cho quyền thứ hai

~~~java
ByteBuf parent = Unpooled.buffer(8);
parent.writeInt(123);

ByteBuf view = parent.retainedSlice(0, 4);

parent.release(); // Owner parent trả quyền; không dùng parent nữa.
try {
    int x = view.readInt();
    if (x != 123) {
        throw new AssertionError("Unexpected value");
    }
} finally {
    view.release(); // Owner view trả quyền.
}
~~~

Trình tự refCnt là 1 → 2 → 1 → 0. Sau khi parent release, chỉ view retained còn quyền; parent không được tiếp tục dùng dữ liệu.

### 6.3. retained không có nghĩa immutable

`retainedSlice`/`retainedDuplicate` giữ tài nguyên sống qua release của quyền khác, nhưng các view vẫn chia sẻ bytes nền. Nếu thread A sửa bytes trong khi thread B đọc, refCnt hợp lệ **không giải quyết data race**. Với dữ liệu bất biến hoặc phân tích lâu, copy/snapshot phù hợp hơn.

## 7. Quản lý inbound: adapter, auto-release và forward

### 7.1. ChannelInboundHandlerAdapter

`ChannelInboundHandlerAdapter` không mặc định giải phóng mọi message mà code nhận. Nếu handler **tiêu thụ hoặc bỏ** message, hãy release:

~~~java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    try {
        validateAndConsume(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

Nếu handler **forward** thì không release:

~~~java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    // Không dùng msg nữa.
}
~~~

Với message invalid:

~~~java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    if (invalid(msg)) {
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }

    ctx.fireChannelRead(msg);
}
~~~

Hãy xác định đường exception trước khi forward để không leak message chưa bàn giao. Một `finally` release vô điều kiện quanh `fireChannelRead` là sai.

### 7.2. SimpleChannelInboundHandler và forward đúng cách

Nếu một `SimpleChannelInboundHandler<ByteBuf>` auto-release mà vẫn muốn forward input:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
    // Lớp cơ sở release quyền inbound sau callback.
    // Downstream sở hữu quyền retain vừa tạo.
}
~~~

Nếu handler chỉ forward, đôi khi chọn `ChannelInboundHandlerAdapter` đơn giản hơn. Đừng trộn hai kiểu ownership mà không ghi rõ ai release.

### 7.3. MessageToMessageDecoder quản lý input

`MessageToMessageDecoder` auto-release input message được xử lý. Ví dụ parse `int`:

~~~java
public final class IntDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {
        if (in.readableBytes() != 4) {
            throw new CorruptedFrameException("Expected 4 bytes");
        }

        out.add(in.readInt());
        // KHÔNG in.release(): lớp cơ sở giải phóng input.
    }
}
~~~

Nếu cần forward chính input qua decoder:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf in,
        List<Object> out) {
    out.add(in.retain()); // Output có quyền riêng sau auto-release input.
}
~~~

`out.add(in)` mà không retain dễ khiến downstream nhận buffer đã release. `out.add(in.retain())` rồi tự `in.release()` là nguy cơ double-release vì lớp cơ sở cũng làm việc đó.

### 7.4. ByteToMessageDecoder và retained frame

`ByteToMessageDecoder` tích lũy mảnh TCP trong cumulation. Khi xuất frame là một view, dùng retained slice phù hợp:

~~~java
// Giả định length đã được xác thực và đủ bytes.
if (in.readableBytes() < length) {
    return;
}

ByteBuf frame = in.readRetainedSlice(length);
out.add(frame); // Bàn giao frame cho downstream; không release frame.
~~~

Decoder không tự giải phóng frame sau `out.add`. Downstream nhận quyền và phải release theo contract. Nếu tạo `readSlice` không retained rồi cumulation bị discard/release, frame có thể dùng tới vùng nhớ đã hết lifetime.

## 8. Outbound: writeAndFlush là ranh giới chuyển quyền

Khi `ctx.writeAndFlush(buf)` trả về Future, caller đã yêu cầu pipeline quản lý outbound buffer. Không:

- Sửa `buf.setByte(...)` hay `writerIndex(...)` sau handoff;
- Đọc dữ liệu hay metadata từ buffer đã bàn giao để làm metric;
- Release buffer trong listener của Future;
- Tự release buffer khi Future báo thất bại;
- Đem reference cũ chuyển tiếp cho một task khác.

Ví dụ sai:

~~~java
ByteBuf out = ctx.alloc().buffer();
out.writeInt(42);

ctx.writeAndFlush(out).addListener(f -> {
    if (!f.isSuccess()) {
        out.release(); // Sai: Netty quản lý quyền đã nhận.
    }
});
~~~

Đúng: chụp metadata trước khi giao:

~~~java
ByteBuf out = ctx.alloc().buffer();
out.writeInt(42);

int bytes = out.readableBytes();

ctx.writeAndFlush(out).addListener(f -> {
    if (f.isSuccess()) {
        recordBytes(bytes);
    } else {
        recordFailure(f.cause(), bytes);
        f.channel().close();
    }
});
~~~

`recordBytes`/`recordFailure` là phương thức ứng dụng; chúng không đụng `out`. Một write Future báo success chỉ là thành công theo hợp đồng ghi Netty, **không phải** ACK nghiệp vụ của remote application.

### 8.1. Outbound handler từ chối message

Nếu custom `ChannelOutboundHandler` cố ý drop message thì **handler đang sở hữu quyền ở nhánh drop**. Nó cần release message và fail Promise:

~~~java
public final class RejectLargeWrites
        extends ChannelOutboundHandlerAdapter {

    private final int maxBytes;

    public RejectLargeWrites(int maxBytes) {
        this.maxBytes = maxBytes;
    }

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > maxBytes) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(
                new IllegalArgumentException("Outbound frame too large")
            );
            return;
        }

        ctx.write(msg, promise);
        // Message đã forward, không release thêm.
    }
}
~~~

Nếu outbound là `ByteBufHolder` hoặc object protocol riêng, phải kiểm tra size theo đúng loại. Không đánh dấu `promise.setSuccess()` sớm khi transport chưa hoàn tất.

### 8.2. MessageToMessageEncoder tự release input

Với `MessageToMessageEncoder<ByteBuf>`, lớp cơ sở quản lý input message. Để forward cùng content:

~~~java
@Override
protected void encode(
        ChannelHandlerContext ctx,
        ByteBuf in,
        List<Object> out) {
    out.add(in.retain()); // Output có quyền sau input auto-release.
}
~~~

Không tự gọi `in.release()` nếu lớp cơ sở đã release. Nếu tạo `ByteBuf copy = in.copy()` và đưa vào `out.add(copy)`, output copy có ownership riêng và không được release ngay sau bàn giao.

### 8.3. TLS không thay đổi contract ownership

`SslHandler` có thể mã hóa/giải mã bằng buffer nội bộ, nhưng một `ByteBuf` do ứng dụng tạo và bàn giao vẫn phải được quản lý đúng. Khi thêm TLS, timing thay đổi làm một bug cũ lộ ra; không kết luận TLS có lỗi chỉ vì stack trace chứa `SslHandler`. Cần điều tra đường retain/forward/release trước.

## 9. Echo inbound ByteBuf: cần retain khi auto-release

Sai:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg);
    // SimpleChannelInboundHandler auto-release msg sau callback,
    // nhưng outbound cũng cần msg.
}
~~~

Đúng khi gửi cùng buffer:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    // Auto-release trả quyền inbound;
    // outbound giữ quyền retain đã bàn giao.
}
~~~

Hoặc dùng retained view có cursor riêng:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf outbound = msg.retainedDuplicate();

    ctx.writeAndFlush(outbound)
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    // Không release outbound sau handoff.
}
~~~

Một lựa chọn an toàn hơn khi outbound encoder có thể biến đổi dữ liệu là tạo `msg.copy()` rồi bàn giao bản copy. Nhưng copy cũng cần release nếu ứng dụng chưa kịp handoff mà xử lý bị lỗi.

**Framing vẫn quan trọng:** nếu dùng `LineBasedFrameDecoder`, buffer frame có thể đã bỏ delimiter; echo nguyên buffer sẽ không tự thêm `'\n'` cho protocol dòng. Ownership đúng không tự tạo message framing đúng.

## 10. ByteBufHolder, UDP và CompositeByteBuf

### 10.1. DatagramPacket có content tham chiếu

Trong UDP, `DatagramPacket` là một `ByteBufHolder`. Khi handler auto-release packet, `content()` của packet có thể mất reference hợp lệ.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    ByteBuf content = packet.content();

    byte[] data = new byte[content.readableBytes()];
    content.getBytes(content.readerIndex(), data);

    InetSocketAddress sender = packet.sender();
    enqueueImmutableDatagram(sender, data);
    // Không giữ packet/content sau callback.
}
~~~

`enqueueImmutableDatagram` là hàm ứng dụng. Nếu cần chuyển cả packet cho downstream, phải xác định handler có auto-release hay không rồi retain/forward theo contract. Không release `packet` và `packet.content()` như hai quyền độc lập chỉ vì có hai object references.

### 10.2. CompositeByteBuf sở hữu component

Khi ghép nhiều `ByteBuf` bằng `CompositeByteBuf.addComponents(...)` trong một API **nhận ownership**, composite chịu trách nhiệm release các component đã thêm.

~~~java
ByteBuf header = ctx.alloc().buffer(4);
header.writeInt(payload.readableBytes());

ByteBuf body = payload.retainedDuplicate();

CompositeByteBuf composite = ctx.alloc().compositeBuffer(2);
composite.addComponents(true, header, body);

// Ví dụ đường thành công: composite đã nhận header và body.
// KHÔNG header.release() hoặc body.release() tại caller.
ctx.writeAndFlush(composite);
~~~

Đây là code minh họa **đường thành công**. Nếu xảy ra exception khi cấp phát/thêm component, phải biết chính xác component nào đã được chuyển quyền để tránh leak và double release. Không đưa `payload` vào composite như một quyền của caller nếu nó vốn thuộc inbound handler đang auto-release.

## 11. Cancellation, timeout và shutdown: quyền buffer không tự biến mất

Một server Netty thường offload tác vụ và giữ queue riêng. Khi Channel đóng hoặc task bị hủy, những buffer **chưa bàn giao cho framework khác** vẫn có thể nằm trong queue của ứng dụng.

| Sự kiện | Rủi ro | Cách xử lý |
|---|---|---|
| Executor reject task | Retained view chưa được nhận | Caller release quyền còn giữ |
| Task chạy rồi parse ném lỗi | Quên release ở nhánh lỗi | Worker release trong `finally` |
| `shutdownNow()` lấy task chưa chạy | `finally` trong `run()` không chạy | Owner queue/task wrapper cleanup |
| Timeout kết quả nghiệp vụ | Task cũ vẫn chạy và giữ buffer | Cancel policy + release theo owner |
| Channel đã inactive | Callback muộn ghi response của session cũ | Kiểm tra session identity và Channel state |
| Outbound Future fail | Caller tự release buffer đã handoff | Không release; Netty giữ ownership outbound |
| Reconnect tạo Channel mới | Task cũ dùng nhầm session mới | Check request/session identity |
| Server shutdown | Chỉ đóng listener nhưng quên queue/children | Drain, close children, task cleanup và nhóm EventLoop |

### 11.1. Retain không đồng nghĩa được quyền dùng từ nhiều thread

`retain()` bảo vệ lifetime của bộ nhớ, không tạo lock và không làm `ByteBuf` immutable. Hai view có thể có cursor riêng nhưng vẫn chia sẻ bytes nền. Nếu một thread mutate và thread khác đọc, phải áp dụng ownership độc quyền/serialization hoặc copy.

### 11.2. Trả kết quả về EventLoop bằng dữ liệu độc lập

~~~java
Channel channel = ctx.channel();
byte[] snapshot = copyReadableBytes(msg); // Hàm ứng dụng.

workerPool.execute(() -> {
    Result result = doBlockingWork(snapshot);

    try {
        channel.eventLoop().execute(() -> {
            if (!channel.isActive()) {
                return;
            }
            channel.writeAndFlush(encodeResponse(result));
        });
    } catch (RejectedExecutionException shuttingDown) {
        // Cleanup những tài nguyên kết quả còn thuộc worker.
    }
});
~~~

`Result`, `copyReadableBytes`, `doBlockingWork` và `encodeResponse` là thành phần ứng dụng. Cần thêm handling exception, worker queue giới hạn, timeout, thứ tự response, session identity và cleanup khi task bị loại trước khi chạy.

## 12. Ví dụ đầy đủ: TCP echo server tránh double release

Ví dụ Java 11+ với Netty 4.1.x, bind `127.0.0.1:9000`, nhận dòng UTF-8 tối đa 4096 byte và phản hồi `echo: <dòng>\n`.

Chiến lược: `LineBasedFrameDecoder` tạo inbound frame; `SimpleChannelInboundHandler<ByteBuf>` auto-release frame sau callback; handler **sao chép bytes sang outbound buffer mới** rồi bàn giao outbound. Hai buffer có quyền sở hữu riêng.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

public final class ReferenceCountSafeEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_LINE_BYTES = 4096;

    private static final ChannelGroup CHILDREN =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private static final LongAdder REQUESTS = new LongAdder();
    private static final LongAdder WRITE_ERRORS = new LongAdder();

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            CHILDREN.add(ctx.channel());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf inbound) {

            // inbound thuộc callback và được auto-release sau return.
            int length = inbound.readableBytes();

            ByteBuf response = ctx.alloc().buffer(length + 7);
            try {
                response.writeCharSequence(
                    "echo: ", StandardCharsets.US_ASCII);
                response.writeBytes(
                    inbound, inbound.readerIndex(), length);
                response.writeByte('\n');
            } catch (RuntimeException | Error failure) {
                response.release(); // Chưa bàn giao.
                throw failure;
            }

            // Response chuyển ownership cho outbound pipeline.
            // Không dùng response trong listener.
            ctx.writeAndFlush(response)
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       WRITE_ERRORS.increment();
                       future.channel().close();
                   }
               });

            REQUESTS.increment();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: metrics/log có kiểm soát.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("business", new EchoHandler());
                    }
                });

            listener = server.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println("Listening: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            CHILDREN.close().awaitUninterruptibly();

            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            System.out.println(
                "requests=" + REQUESTS.sum()
                + ", writeErrors=" + WRITE_ERRORS.sum()
            );
        }
    }
}
~~~

### 12.1. Ownership ở từng bước

| Bước | Buffer | Chủ thể chịu trách nhiệm |
|---|---|---|
| Decoder xuất frame | `inbound` | Chuyển cho `EchoHandler` |
| `channelRead0` xử lý frame | `inbound` | Handler dùng trong callback; lớp cơ sở auto-release |
| `ctx.alloc().buffer` | `response` | Handler tạo và đang sở hữu |
| Chuẩn bị response thất bại | `response` | Handler release trong catch trước bàn giao |
| `ctx.writeAndFlush(response)` | `response` | Outbound pipeline nhận quyền |
| Write Future failure | Không còn quyền ở caller | Listener xử lý lỗi/đóng Channel, không release response |
| Callback kết thúc | `inbound` | `SimpleChannelInboundHandler` release theo contract |

Ở ví dụ, outbound không dùng lại inbound buffer, giúp giảm rủi ro về cursor/shared underlying memory. Với frame nhỏ, một lần copy có thể là tradeoff hợp lý; hệ thống throughput cao có thể tối ưu sau khi có test ownership và benchmark.

### 12.2. Giới hạn production

Ví dụ không có TLS, authentication, idle timeout, quota connection, backpressure toàn diện, metrics exporter hay drain theo deadline. Các callback không gọi I/O blocking. Trong production, cần quản lý mọi child Channel, queue nghiệp vụ, buffer thuộc app và xử lý khi Channel đóng trước write completion. Một thao tác write fail **không** phải bằng chứng request chưa được peer nhận.

### 12.3. Probe TCP đơn giản

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class EchoProbe {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            OutputStreamWriter out = new OutputStreamWriter(
                socket.getOutputStream(), StandardCharsets.UTF_8);
            BufferedReader in = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.UTF_8));

            out.write("ping\n");
            out.flush();

            String answer = in.readLine();
            if (!"echo: ping".equals(answer)) {
                throw new AssertionError("Unexpected: " + answer);
            }
        }
    }
}
~~~

Probe cho thấy framing/echo hoạt động trên TCP; nó không thay thế các test ownership/lifecycle bên dưới.

## 13. Kiểm thử double release bằng JUnit và EmbeddedChannel

`EmbeddedChannel` chạy pipeline mà không mở socket thật. Đây là công cụ tốt để kiểm tra auto-release, retain, drop/forward và kết quả `ChannelFuture`.

### 13.1. Test A: double release trực tiếp

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.util.IllegalReferenceCountException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class DoubleReleaseTest {
    @Test
    void secondReleaseIsInvalid() {
        ByteBuf b = Unpooled.buffer(4);

        assertEquals(1, b.refCnt());
        assertTrue(b.release());
        assertEquals(0, b.refCnt());

        assertThrows(
            IllegalReferenceCountException.class,
            () -> b.release()
        );

        // Không dùng b để đọc/ghi dữ liệu sau release.
    }
}
~~~

Đây là test chủ động tạo lỗi trong môi trường kiểm thử, **không** là pattern production. Đừng assert chuỗi message của exception vì có thể thay đổi giữa các phiên bản Netty.

### 13.2. Test B: auto-release không cần thủ công release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

final class AutoReleaseTest {
    @Test
    void handlerAutoReleasesInput() {
        AtomicInteger size = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    size.set(msg.readableBytes());
                }
            }
        );

        ByteBuf inbound = Unpooled.wrappedBuffer(
            new byte[] {1, 2, 3}
        );

        try {
            channel.writeInbound(inbound);

            assertEquals(3, size.get());
            assertEquals(0, inbound.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Handler tiêu thụ message không forward, vì vậy lớp cơ sở release input. Test chỉ quan sát `refCnt()` để xác minh, không cố đọc dữ liệu sau release.

### 13.3. Test C: retained slice còn sống sau parent release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class RetainedSliceTest {
    @Test
    void retainedViewKeepsOwnReference() {
        ByteBuf parent = Unpooled.wrappedBuffer(
            new byte[] {10, 20, 30, 40}
        );

        ByteBuf view = parent.retainedSlice(1, 2);

        assertEquals(2, view.refCnt());
        parent.release();

        try {
            assertEquals(1, view.refCnt());
            assertEquals(20, view.readUnsignedByte());
            assertEquals(30, view.readUnsignedByte());
        } finally {
            view.release();
        }

        assertEquals(0, view.refCnt());
    }
}
~~~

Owner parent đã trả quyền nhưng owner view còn quyền đọc. Không có nghĩa parent được quyền tiếp tục dùng reference cũ.

### 13.4. Test D: outbound drop release và fail promise

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class OutboundDropTest {
    @Test
    void rejectedWriteReleasesAndReportsCause() {
        IllegalStateException rejection =
            new IllegalStateException("quota");

        ChannelOutboundHandlerAdapter drop =
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(
                        ChannelHandlerContext ctx,
                        Object msg,
                        ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(rejection);
                }
            };

        EmbeddedChannel channel = new EmbeddedChannel(drop);
        ByteBuf message = Unpooled.wrappedBuffer(
            new byte[] {7, 8, 9}
        );

        try {
            ChannelFuture f = channel.writeAndFlush(message);
            channel.runPendingTasks();

            assertTrue(f.isDone());
            assertFalse(f.isSuccess());
            assertSame(rejection, f.cause());
            assertEquals(0, message.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Handler cố ý bỏ message nên release và fail promise. Caller chỉ quan sát Future; không release lại `message`.

### 13.5. Test E: decoder forward đúng ownership

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.MessageToMessageDecoder;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

final class DecoderForwardTest {
    private static final class ForwardingDecoder
            extends MessageToMessageDecoder<ByteBuf> {

        @Override
        protected void decode(
                ChannelHandlerContext ctx,
                ByteBuf in,
                List<Object> out) {
            out.add(in.retain());
        }
    }

    @Test
    void forwardedMessageHasAValidReference() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ForwardingDecoder());

        ByteBuf input = Unpooled.wrappedBuffer(
            new byte[] {4, 5, 6}
        );

        try {
            assertTrue(channel.writeInbound(input));

            ByteBuf received = channel.readInbound();

            try {
                assertNotNull(received);
                assertEquals(3, received.readableBytes());
                assertEquals(4, received.readUnsignedByte());
            } finally {
                if (received != null) {
                    received.release();
                }
            }

            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Decoder auto-release quyền input; `in.retain()` cấp quyền để output còn hợp lệ. Khi `readInbound()` trả message, test nhận ownership và release sau khi đọc.

### 13.6. Những đường kiểm thử nên bổ sung

- Custom handler auto-release nhưng gọi release thủ công: test phải nhận diện lỗi, không cố phụ thuộc đúng chuỗi stack trace.
- Forward từ `SimpleChannelInboundHandler` với `msg.retain()`: downstream nhận buffer sống.
- Bỏ message trong outbound handler: Future fail và refCnt về 0.
- Dùng `retainedDuplicate()` qua worker rồi release trong mọi đường.
- Executor reject task: caller release quyền chưa bàn giao.
- Task bị hủy trước khi chạy: queue/task owner cleanup.
- Channel đóng khi pending task: không sử dụng session đã đóng.
- Thêm TLS/codec: phân biệt lỗi ownership với handshake/framing.

`EmbeddedChannel` không kiểm thử kernel TCP, transport native, TLS end-to-end hay race giữa nhiều I/O EventLoop; phần đó cần integration test phù hợp.

## 14. Leak detector và giới hạn của công cụ

Netty có `ResourceLeakDetector` giúp tìm tình huống cấp phát nhưng không release. Trong dev/CI có thể tăng mức kiểm tra:

~~~java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(
    ResourceLeakDetector.Level.ADVANCED
);
~~~

Mức `PARANOID` có chi phí cao hơn, nên chỉ bật khi cần và đo tác động. Cấu hình sớm trước workload để các buffer mới được theo dõi theo mức mong muốn.

**Giới hạn:** leak detector chủ yếu tìm **thiếu release**, không chứng minh toàn bộ chương trình không có double-release/use-after-handoff. Một buffer có refCnt dương nhờ owner khác nhưng caller cũ vẫn đọc sai sẽ không nhất thiết bị leak detector báo.

`touch(hint)` có thể hỗ trợ điều tra khi dùng ở nơi vẫn nắm quyền:

~~~java
msg.touch("validated-before-forward");
ctx.fireChannelRead(msg);
~~~

Không gọi `touch` sau khi đã bàn giao chỉ để kiểm tra buffer “còn sống hay không”.

### 14.1. Đừng dùng safeRelease để che bug

`ReferenceCountUtil.safeRelease(...)` có tình huống phù hợp cho cleanup phòng thủ, nhưng không thay thế ownership rõ. Nếu code phải dùng safeRelease ở mọi nơi để tránh exception, rất có thể các branch đang release quá mức hoặc nhiều nơi cùng nghĩ mình là owner.

### 14.2. Không log payload nhạy cảm để tìm lỗi memory

Nên log loại handler, kiểu event, trạng thái transfer và exception class/cause chain, không log token, khóa TLS hoặc data cá nhân. Logging đồng bộ số lượng lớn trên `EventLoop` cũng có thể làm trễ callback và khiến race nhạy thời điểm xuất hiện nhiều hơn.

## 15. Phân biệt lỗi quản lý tham chiếu với lỗi khác

| Triệu chứng | Khả năng | Hướng điều tra |
|---|---|---|
| `IllegalReferenceCountException` khi release | Double/over-release | Auto-release? Đã forward/write? |
| `IllegalReferenceCountException` khi retain | Retain sau khi đã hết lifetime | Handoff hoặc callback đã kết thúc? |
| `IllegalReferenceCountException` khi read/write | Use-after-release | Owner cuối là ai, ai release đầu? |
| Direct memory tăng | Leak hoặc pending queue | `retain` có release? Có giới hạn queue? |
| Client đọc chậm, `isWritable=false` | Backpressure | Watermarks, producer pacing, pending bytes |
| Decode frame sai | Framing hoặc buffer lifetime | Ranh giới TCP frame, reader/writer indices |
| TLS handshake fail | Trust/cert/protocol hoặc bytes hỏng | Handshake future, `SslHandler`, pipeline |
| Write Future failure | Channel đóng, transport hoặc encoder | `cause()`, cleanup, ownership outbound |

**Không dùng một catch chung cho `IllegalReferenceCountException` rồi tiếp tục phục vụ dữ liệu từ buffer đã nghi bị giải phóng.** Nếu ownership sai, dữ liệu có thể không còn tin cậy; cần sửa luồng chuyển quyền và đóng channel/abort request phù hợp.

## 16. Quy trình code review theo owner

Với mỗi đường xử lý, hãy vẽ chu trình:

~~~mermaid
flowchart TD
    A["Tạo hoặc nhận một quyền ByteBuf"] --> B{"Có cần dùng nội bộ?"}
    B -->|Có| C["Đọc/xử lý trong lifetime hợp lệ"]
    B -->|Không| D["Quyết định forward/drop"]
    C --> E{"Bàn giao hay kết thúc?"}
    E -->|Forward| F["fireChannelRead / writeAndFlush / owner mới"]
    E -->|Kết thúc| G["release quyền hiện tại"]
    D -->|Forward| F
    D -->|Drop| G
    F --> H["Không dùng reference đã chuyển quyền"]
    G --> I["Không dùng sau release"]
~~~

### 16.1. Bảng câu hỏi rà soát

| Điểm mã | Câu hỏi |
|---|---|
| `ctx.alloc().buffer(...)` | Nếu chuẩn bị message lỗi trước handoff, ai release? |
| `SimpleChannelInboundHandler.channelRead0` | Auto-release có bị trùng với manual release không? |
| `ChannelInboundHandlerAdapter.channelRead` | Message được forward hay consumed/drop? |
| `ctx.fireChannelRead(msg)` | Có code nào đụng msg sau forward? |
| `ByteToMessageDecoder.out.add(...)` | Frame có ownership độc lập không? |
| `MessageToMessageDecoder/Encoder` | Lớp cơ sở auto-release input? |
| `ctx.writeAndFlush(buf)` | Caller hoặc future listener có release/mutate buffer không? |
| `slice/duplicate` | View có retain hay chỉ chia sẻ lifetime? |
| `DatagramPacket.content()` | Holder release có ảnh hưởng content không? |
| `CompositeByteBuf.addComponent` | Ownership của component đã chuyển lúc nào? |
| `pool.execute(task)` | Task reject/cancel/shutdown trước khi chạy cleanup ra sao? |
| `channelInactive` | Queue/timer/retained buffers thuộc ứng dụng còn sót không? |
| `@Sharable` handler | Mutable state/ByteBuf có bị trộn giữa nhiều Channel không? |

### 16.2. Mục tiêu giữ code đơn giản

Trong nhiều trường hợp, **copy dữ liệu nhỏ sang `byte[]`, `String` hoặc object bất biến** trước khi offload dễ đúng hơn giữ pooled/direct ByteBuf xuyên qua nhiều callbacks. Chỉ tối ưu zero-copy sau khi đã có test ownership, workload và đo memory/latency.

## 17. Bài tập thực hành

### Bài tập 1 — Tính refCnt

Một buffer tạo với refCnt=1. Gọi `retain()`, bàn giao một quyền cho worker, owner gốc `release()`, worker `release()`. Ghi refCnt sau từng bước, nêu ai được phép đọc tại mỗi giai đoạn và ai cleanup nếu task bị hủy trước khi chạy.

### Bài tập 2 — Sửa double release

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    try {
        parse(msg);
    } finally {
        msg.release();
    }
}
~~~

Handler kế thừa `SimpleChannelInboundHandler<ByteBuf>` mặc định. Sửa mà không làm mất xử lý nghiệp vụ.

### Bài tập 3 — Sửa use-after-handoff

~~~java
ByteBuf out = ctx.alloc().buffer(4);
out.writeInt(123);
ctx.writeAndFlush(out);
audit(out.getInt(0));
~~~

Vì sao sai ngay cả khi refCnt còn dương? Sửa bằng snapshot primitive hoặc copy trước bàn giao.

### Bài tập 4 — Decoder forward

`MessageToMessageDecoder<ByteBuf>` gọi `out.add(in)`. Phân tích auto-release input và sửa bằng `in.retain()`. Nếu tạo buffer copy mới, ai release input và ai release copy?

### Bài tập 5 — Retained views

So sánh `slice`, `retainedSlice`, `duplicate`, `retainedDuplicate`, `copy` về lifetime, refCnt, cursor, chia sẻ bytes nền và người release. Tạo một test tránh double release parent/slice.

### Bài tập 6 — Outbound drop

Viết `ChannelOutboundHandlerAdapter` từ chối frame vượt quota; ở nhánh reject phải `ReferenceCountUtil.release(msg)` và `promise.tryFailure(...)`; ở nhánh hợp lệ `ctx.write(msg,promise)`, không release thêm.

### Bài tập 7 — Worker pool shutdown

Một task giữ `retainedDuplicate()` bị `shutdownNow()` loại khỏi queue trước khi chạy. Vì sao `finally` trong `run()` không chạy? Thiết kế task wrapper hoặc queue owner bảo đảm release đúng một lần kể cả khi task đang chạy và bị cancel đồng thời.

### Bài tập 8 — UDP DatagramPacket

`SimpleChannelInboundHandler<DatagramPacket>` chuyển `packet.content()` sang analytics pool. Nêu đường auto-release và hai cách sửa: copy payload hoặc retain quyền với cleanup. Phân biệt ownership packet inbound và packet phản hồi outbound.

### Bài tập 9 — Đọc stack trace

Gặp `IllegalReferenceCountException: refCnt: 0, decrement: 1` trong decoder. Liệt kê cách tìm release đầu tiên, kiểm tra auto-release, codec parent class, view không retained, forward và thread handoff, không chỉ bọc bằng `safeRelease`.

### Bài tập 10 — Bộ test

Bổ sung JUnit/`EmbeddedChannel` cho handler auto-release, retained view, output drop, worker reject/cancel, Channel inactive, framing TCP và TLS. Phân biệt kết quả unit test với integration test socket thật.

## 18. Checklist và kết luận

- [ ] Phân biệt Java reference, refCnt và logical ownership.
- [ ] Biết một `retain` tạo nghĩa vụ release; bàn giao làm đổi owner.
- [ ] Không release thủ công input của `SimpleChannelInboundHandler` auto-release.
- [ ] Với `ChannelInboundHandlerAdapter`, chọn forward hoặc release, không cả hai.
- [ ] Với codec tự release input, muốn forward phải tạo quyền riêng.
- [ ] Không release trong `finally` sau khi đã bàn giao outbound buffer.
- [ ] Không dùng buffer trong write Future listener sau handoff.
- [ ] Hiểu `slice`/`duplicate` khác `retainedSlice`/`retainedDuplicate`.
- [ ] Hiểu retained view chia sẻ bytes, không tự tạo thread safety.
- [ ] Quản lý `ByteBufHolder`, `DatagramPacket` và `CompositeByteBuf` theo contract.
- [ ] Có cleanup cho task reject, cancel, timeout, shutdown trước khi chạy.
- [ ] Không dùng `refCnt()>0` để hợp thức hóa access của owner cũ.
- [ ] Có kiểm thử `EmbeddedChannel` cho đường release, forward, drop và promise.
- [ ] Dùng leak detector để hỗ trợ chẩn đoán nhưng không che lỗi bằng `safeRelease`.
- [ ] Không block `EventLoop` và có quota/backpressure khi giữ dữ liệu bất đồng bộ.

**Kết luận:** `IllegalReferenceCountException` cho thấy một thao tác reference counting hoặc truy cập tài nguyên không hợp lệ, nhưng nơi ném exception có thể chỉ là điểm **phát hiện** lỗi. **Double release** là trả một quyền nhiều lần; **use-after-release/use-after-handoff** là tiếp tục dùng một quyền đã kết thúc; **leak** là giữ quyền mà quên trả. Cách sửa bền vững là định nghĩa rõ owner ở mỗi ranh giới handler/codec/worker/outbound, dùng `retain` hay `copy` đúng mục đích, release đúng một lần và kiểm thử các đường lỗi lẫn shutdown.
