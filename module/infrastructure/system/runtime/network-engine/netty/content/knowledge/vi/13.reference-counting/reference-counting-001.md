# Reference counting và vòng đời ByteBuf

## 1. Vì sao quản lý tham chiếu quyết định độ ổn định của server Netty?

Hãy hình dung một gateway Netty nhận hàng nghìn bản tin TCP mỗi giây. Handler giải mã `ByteBuf`, kiểm tra gói, tạo phản hồi và chuyển buffer qua nhiều bước xử lý. Nếu một nhánh bỏ quên việc giải phóng buffer, ứng dụng có thể dần tiêu thụ direct memory và gặp sự cố dù heap Java chưa đầy. Ngược lại, nếu handler `release()` quá sớm, bước xử lý sau có thể đọc một buffer không còn hợp lệ và gặp `IllegalReferenceCountException`.

Hai lỗi đó có nguyên nhân đối xứng:

- **Leak:** một đối tượng tham chiếu tới vùng nhớ đã hết nhu cầu sử dụng nhưng reference count không được giảm đúng cách.
- **Premature release / double release:** vùng nhớ bị xem là không còn người sở hữu trong khi vẫn có handler, tác vụ hoặc outbound write cần sử dụng nó.

Trong Netty, việc tạo, chuyển tiếp và giải phóng một `ByteBuf` là một phần của **hợp đồng quyền sở hữu dữ liệu (ownership contract)** giữa `Channel`, `ChannelPipeline`, codec và ứng dụng. Đây không chỉ là “tối ưu bộ nhớ”: nó ảnh hưởng tính đúng đắn, bảo mật và khả năng phục vụ tải dài hạn.

Bài **“Reference counting và vòng đời ByteBuf”**, thuộc chương **Quản lý tham chiếu** của mô-đun `RUNTIME_NETWORK_ENGINE_NETTY`, giải thích reference counting trong Netty 4.x, nguyên tắc `retain()/release()`, khác biệt giữa `slice/copy/duplicate`, cách quản lý ownership trong inbound/outbound pipeline, tác vụ bất đồng bộ, TLS, TCP/UDP và cách viết test `EmbeddedChannel` kiểm tra ref count.

**Quy tắc xuyên suốt:** ở mỗi điểm xử lý, phải biết ai đang sở hữu một reference hợp lệ, ai nhận ownership tiếp theo và ai chịu trách nhiệm release cuối cùng. Không có quy tắc “luôn release trong mọi handler” hoặc “Netty sẽ release hộ tất cả”.

## 2. Reference counting là gì?

`ByteBuf` triển khai interface `io.netty.util.ReferenceCounted`. Đối tượng reference-counted có bộ đếm tham chiếu `refCnt()` để xác định tài nguyên bên dưới vẫn đang được sở hữu và sử dụng hay không.

Thông thường, một `ByteBuf` mới được cấp phát hoặc nhận ownership bắt đầu với **ref count bằng 1**. Các thao tác quan trọng:

| API | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `refCnt()` | Đọc số reference hiện tại | Là ảnh chụp trạng thái, không phải cơ chế khóa nghiệp vụ |
| `retain()` | Tăng ref count thêm 1 | Người retain phải bảo đảm sẽ có một release tương ứng |
| `retain(int increment)` | Tăng nhiều reference | Chỉ dùng khi thật sự có nhiều owner có trách nhiệm release |
| `release()` | Giảm ref count thêm 1 | Trả `true` khi việc giảm khiến count về 0 |
| `release(int decrement)` | Giảm nhiều reference | Sai số lượng có thể làm mất quyền sở hữu |
| `touch(hint)` | Ghi dấu gợi ý để hỗ trợ chẩn đoán leak trên một số implementation | Không làm tăng hoặc giảm ref count |
| `ReferenceCountUtil.release(msg)` | Release nếu đối tượng hỗ trợ reference counting | Hữu ích khi handler nhận `Object` |

Một ví dụ nhỏ:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.buffer(16);
assert buf.refCnt() == 1;

buf.retain();
assert buf.refCnt() == 2;

boolean fullyReleasedFirstTime = buf.release();
assert !fullyReleasedFirstTime;
assert buf.refCnt() == 1;

boolean fullyReleasedSecondTime = buf.release();
assert fullyReleasedSecondTime;
assert buf.refCnt() == 0;

// Không được tiếp tục đọc/ghi nội dung buffer ở đây.
```

**Khi ref count về 0, quyền truy cập vùng nhớ của buffer đã kết thúc.** Một buffer pooled có thể đưa vùng nhớ về pool để tái sử dụng; một buffer khác có thể giải phóng theo cơ chế riêng. Vì vậy không thể suy luận “số 0 nghĩa là vùng nhớ lập tức được trả cho hệ điều hành”, nhưng phải coi buffer đã hết hiệu lực cho ứng dụng.

### 2.1. Tại sao Java GC không đủ?

Java Garbage Collector quản lý vòng đời các đối tượng Java. Netty còn dùng những vùng nhớ trực tiếp (*direct/off-heap*) và cơ chế pooling. Reference counting cho phép Netty biết khi nào một vùng nhớ có thể được giải phóng hoặc tái sử dụng **theo hợp đồng ownership**, không phải đợi GC thu gom object wrapper.

Ngay cả buffer heap cũng có thể là reference-counted. Không nên áp dụng quy tắc “heap buffer để GC lo” khi code đã nhận ownership của một `ByteBuf` Netty.

### 2.2. Ref count không phải “số biến đang trỏ tới buffer”

```java
ByteBuf first = Unpooled.buffer();
ByteBuf second = first;

assert first == second;
assert first.refCnt() == 1;
```

Hai biến Java tham chiếu cùng object **không tự tăng ref count**. Chỉ khi application thực hiện `retain()`, hoặc API tạo retained view theo hợp đồng, bộ đếm mới được giữ thêm.

Đây là nguồn nhầm lẫn khi đặt buffer vào `Map`, `List`, scheduled task hoặc lambda. Việc `queue.add(buf)` chỉ lưu một reference Java, **không phải lời gọi retain**. Nếu owner hiện tại sau đó release, consumer trong queue có thể giữ object đã hết hiệu lực.

## 3. Quy tắc chuyển giao quyền sở hữu

Hãy coi mỗi `ByteBuf` là một tài nguyên có một hay nhiều “vé sở hữu”. Một lần retain hợp lệ tạo thêm một vé; mỗi owner phải hoàn trả vé của mình bằng một lần release. Khi chuyển ownership, người gửi không còn được tự ý release vé vừa giao.

```mermaid
flowchart TD
    N["Allocator tạo ByteBuf<br/>refCnt = 1"]
    A["Handler A nhận ownership"]
    D{"A làm gì với message?"}
    F["Forward message cho B<br/>không release tại A"]
    C["Consume/drop tại A<br/>A release"]
    R["Giữ dùng cùng lúc<br/>retain tạo thêm ownership"]
    B["Handler B xử lý<br/>forward tiếp hoặc release"]
    Z["Không còn owner<br/>refCnt = 0"]
    N --> A --> D
    D -->|transfer| F --> B --> Z
    D -->|consume| C --> Z
    D -->|multiple owners| R --> B
```

Tình huống cụ thể:

1. **Tạo buffer rồi tự xử lý:** người tạo là owner, release trong `finally` khi hoàn tất.
2. **Chuyển buffer cho handler tiếp theo:** dùng `ctx.fireChannelRead(buf)`; handler hiện tại giao ownership và **không release lần nữa**.
3. **Tiêu thụ buffer và không forward:** handler hiện tại phải release, trừ khi dùng handler có auto-release rõ ràng.
4. **Giữ buffer đồng thời với downstream:** retain thêm một reference trước khi chuyển, sau đó mỗi owner release phần của mình.
5. **Tạo bản sao độc lập bằng `copy()`:** bản sao có lifetime/ownership riêng; cả nguồn và bản sao phải được quản lý.
6. **Gửi qua `writeAndFlush(buf)`:** ownership đi vào outbound pipeline; không release cùng reference ngay sau lời write thông thường.

### Checklist ownership tại một callback

Trước khi viết:

```java
ctx.fireChannelRead(msg);
```

hãy trả lời: “Tôi có đang cố giữ hoặc sửa `msg` ở handler này sau lời gọi không?” Nếu có, cần copy hoặc retain đúng cách, và phải làm rõ quy tắc concurrent access.

Trước khi viết:

```java
ReferenceCountUtil.release(msg);
```

hãy trả lời: “Tôi có thật sự là owner cuối cùng của message này, hay đã chuyển nó cho consumer khác?” Nếu đã chuyển, release ở đây thường là lỗi.

## 4. Trường hợp đơn giản: tạo và release ở cùng phạm vi

Với buffer được cấp phát để xử lý tạm trong một method, mẫu `try/finally` là lựa chọn tốt:

```java
import io.netty.buffer.ByteBuf;

ByteBuf buffer = ctx.alloc().buffer(32, 1024);
try {
    buffer.writeInt(7);
    buffer.writeLong(System.nanoTime());

    int messageType = buffer.getInt(0);
    System.out.println(messageType);

    // Chỉ đọc và xử lý cục bộ: chưa chuyển quyền sở hữu ra ngoài.
} finally {
    buffer.release();
}
```

Nếu có exception trong khi xử lý, `finally` vẫn chạy và release reference mà method đang sở hữu.

**Không sao chép máy móc mẫu này khi đã chuyển ownership:**

```java
ByteBuf outbound = ctx.alloc().buffer();
try {
    outbound.writeInt(123);
    ctx.writeAndFlush(outbound); // Ownership đã chuyển cho Netty.
} finally {
    outbound.release(); // SAI: có thể release quá sớm.
}
```

Để viết đúng, tách giai đoạn chuẩn bị khỏi chuyển giao ownership; khi chuẩn bị thất bại thì release, khi đã giao cho Netty thì không release lần nữa.

```java
ByteBuf outbound = ctx.alloc().buffer(4, 4);
try {
    outbound.writeInt(123);
} catch (RuntimeException | Error failure) {
    outbound.release();
    throw failure;
}

// Chuyển quyền sở hữu cho outbound pipeline.
// Gắn listener để theo dõi lỗi, không double-release.
ctx.writeAndFlush(outbound)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

**Lưu ý:** nếu ứng dụng có một API wrapper riêng có thể từ chối message **trước khi chuyển ownership**, wrapper phải định nghĩa rõ ai release trong nhánh từ chối. Không tùy tiện release buffer cả ở wrapper và ở người gọi. Các API Netty thường có quy ước chuyển ownership khi ghi; hãy tuân thủ hợp đồng của chính API đang dùng.

## 5. Inbound pipeline: forward hay consume?

Với một inbound message reference-counted, handler phải quyết định chuyển tiếp hay giữ lại.

### 5.1. ChannelInboundHandlerAdapter không tự release khi bạn override channelRead

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class PassThroughHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Chỉ quan sát, không giữ msg.
        ctx.fireChannelRead(msg); // Chuyển ownership cho downstream.
    }
}
```

Một biến thể tiêu thụ message:

```java
import io.netty.util.ReferenceCountUtil;

public final class DropHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Đã quyết định không forward: handler là consumer cuối.
        ReferenceCountUtil.release(msg);
    }
}
```

`ReferenceCountUtil.release(msg)` hỗ trợ xử lý khi type là `Object`, có thể chứa `ByteBuf`, `ByteBufHolder` hoặc kiểu message khác. Nó không có nghĩa mọi `Object` đều cần release.

**Lỗi thường gặp:** ghi đè `channelRead`, không `fireChannelRead(msg)` và cũng không release khi bỏ qua `ByteBuf`. Đường inbound không tiếp tục và reference trở thành tài nguyên không có owner để dọn.

### 5.2. Handler quan sát không release buffer đã forward

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    inspectHeader(msg);
    ctx.fireChannelRead(msg);
    // KHÔNG ReferenceCountUtil.release(msg) tại đây.
}
```

Tương tự, không gọi cả `ctx.fireChannelRead(msg)` lẫn `super.channelRead(ctx, msg)` trong `ChannelInboundHandlerAdapter`: triển khai mặc định của lớp cha cũng forward, khiến message có thể bị xử lý **hai lần**. Với reference-counted buffer, downstream có thể release hai lần và gây lỗi.

### 5.3. Một handler từ chối gói và đóng channel

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isRejected(msg)) {
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }
    ctx.fireChannelRead(msg);
}
```

`isRejected` là logic kiểm tra do ứng dụng định nghĩa. Cần đặt chính sách giới hạn frame ở decoder phù hợp; không suy luận frame TCP đã hoàn chỉnh từ một inbound `ByteBuf` bất kỳ.

## 6. SimpleChannelInboundHandler và autoRelease

`SimpleChannelInboundHandler<I>` có hành vi khác `ChannelInboundHandlerAdapter`. Với các message mà nó chấp nhận, cấu hình mặc định `autoRelease=true` khiến handler tự release message sau khi `channelRead0` hoàn tất.

### 6.1. Tiêu thụ và tự release

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class InspectBytesHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        int bytes = msg.readableBytes();
        System.out.println("Received " + bytes + " bytes");
        // Không forward, không release thủ công.
        // SimpleChannelInboundHandler sẽ auto-release khi callback kết thúc.
    }
}
```

Nếu handler còn gọi `msg.release()` trong callback, lớp cơ sở vẫn có thể auto-release thêm, gây double release.

### 6.2. Forward ByteBuf cần retain khi autoRelease vẫn bật

**Sai:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg);
    // Khi channelRead0 kết thúc, lớp cơ sở tự release msg.
    // Downstream có nguy cơ dùng một reference không còn hợp lệ.
}
```

**Đúng:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
    // retain: +1 để downstream sở hữu một reference.
    // autoRelease sau callback: -1 thuộc handler hiện tại.
}
```

Khi downstream là một consumer cuối cùng, nó cần release reference đang sở hữu hoặc dùng một handler khác có autoRelease hợp lệ.

Một cách khác là tạo `SimpleChannelInboundHandler<ByteBuf>(false)` để tắt auto-release, nhưng lúc ấy bạn phải thiết kế toàn bộ nhánh consume/forward/exception với ownership thủ công. Không tắt auto-release chỉ để làm biến mất triệu chứng leak mà không xem xét từng nhánh.

### 6.3. Message không khớp kiểu

`SimpleChannelInboundHandler<String>` thường không gọi `channelRead0` cho một inbound `ByteBuf` không được chấp nhận. Cơ chế lớp cơ sở chuyển tiếp những message không được chấp nhận cho handler phía sau. Chỉ các message được handler chấp nhận mới chịu chính sách auto-release của nó.

Điều này quan trọng trong những pipeline có nhiều message type, ví dụ HTTP headers/content, WebSocket frames hoặc message điều khiển riêng.

## 7. Slice, duplicate, retainedSlice và copy

Một thao tác tạo view không nhất thiết tạo dữ liệu độc lập. Đây là nơi lỗi ownership trở nên khó phát hiện nhất.

| Thao tác | Nội dung byte có chia sẻ? | Tự tăng ref count? | Trách nhiệm |
| --- | --- | --- | --- |
| `slice(index, length)` | Có | Không | Không dùng sau khi nguồn/vùng nhớ chung đã release |
| `duplicate()` | Có | Không | Chỉ số có thể độc lập, lifetime vẫn liên quan nguồn |
| `readSlice(length)` | Có | Không | Tiến readerIndex nguồn; cần nguồn còn hợp lệ |
| `retainedSlice(index, length)` | Có | Có | Phải release reference mà retained view giữ |
| `retainedDuplicate()` | Có | Có | Phải release reference bổ sung |
| `readRetainedSlice(length)` | Có | Có | Tiến readerIndex nguồn và giữ thêm lifetime |
| `copy(index, length)` | Không | Tạo buffer mới với ownership riêng | Release cả nguồn và bản sao theo từng owner |

Các view thường chia sẻ vùng lưu trữ bên dưới; thay đổi byte ở nguồn có thể được phản ánh ở view, dù `readerIndex` và `writerIndex` của một duplicate khác với parent. Reference count giải quyết **lifetime**, không làm dữ liệu trở thành immutable hoặc thread-safe.

### 7.1. Slice thường và retainedSlice

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf root = Unpooled.wrappedBuffer(
    new byte[] {10, 20, 30, 40});

// Retained view sở hữu thêm một reference.
ByteBuf child = root.retainedSlice(1, 2);

assert root.refCnt() == 2;
assert child.getUnsignedByte(0) == 20;

// Có thể release nguồn trước; retained view vẫn có quyền tồn tại.
root.release();
assert child.refCnt() == 1;
assert child.getUnsignedByte(1) == 30;

// Sau khi child release, mọi quyền sở hữu kết thúc.
child.release();
assert child.refCnt() == 0;
```

Với `root.slice(1, 2)` không retained, ref count không tự tăng. Nếu release root và không có reference nào khác, slice mất lifetime hợp lệ. Không coi việc tạo thêm một wrapper Java là một `retain()`.

### 7.2. Copy tạo quyền sở hữu độc lập

```java
ByteBuf source = Unpooled.wrappedBuffer(
    new byte[] {1, 2, 3, 4});
ByteBuf snapshot = source.copy(1, 2);

try {
    source.setByte(1, 99);

    assert source.getUnsignedByte(1) == 99;
    assert snapshot.getUnsignedByte(0) == 2;
} finally {
    source.release();
    snapshot.release();
}
```

`copy()` phải cấp vùng chứa và sao chép dữ liệu, nhưng nó có thể là lựa chọn đúng nếu vùng nhớ nguồn sắp được compact/reuse hoặc downstream giữ một đoạn rất nhỏ trong thời gian dài.

### 7.3. Aliasing và discardReadBytes

Nếu consumer giữ view trên cumulation buffer của decoder, một thao tác dồn dữ liệu như `discardReadBytes()` hoặc thay đổi vùng lưu trữ ở phía nguồn có thể ảnh hưởng đến nội dung mà view thấy. `retain()` giữ lifetime nhưng không bảo đảm **snapshot bất biến**.

Dùng `copy()` nếu cần dữ liệu không bị thay đổi trong khi owner khác tiếp tục xử lý, hoặc chuyển ownership rõ ràng để không còn phía nào sửa shared bytes.

## 8. ByteBufHolder và DatagramPacket cũng cần ownership

Không chỉ `ByteBuf` mới reference-counted. Netty có interface `ByteBufHolder` cho những object chứa `ByteBuf` cùng metadata. Ví dụ:

- `DatagramPacket` trong UDP (sender/recipient + content).
- Một số HTTP content hoặc WebSocket frame.
- Các wrapper protocol khác có `content()` là `ByteBuf`.

Khi handler nhận `DatagramPacket`, ownership thường áp dụng lên **packet và content mà nó quản lý**, không chỉ biến `ByteBuf` tách rời.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.socket.DatagramPacket;
import io.netty.util.ReferenceCountUtil;

public final class UdpFilterHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof DatagramPacket)) {
            ctx.fireChannelRead(msg);
            return;
        }

        DatagramPacket packet = (DatagramPacket) msg;
        if (packet.content().readableBytes() > 1400) {
            // Không forward, giải phóng cả packet theo hợp đồng holder.
            ReferenceCountUtil.release(packet);
            return;
        }

        ctx.fireChannelRead(packet);
    }
}
```

Giới hạn 1400 byte chỉ minh họa một policy payload, **không phải MTU phổ quát**. Khi dùng `SimpleChannelInboundHandler<DatagramPacket>`, mặc định auto-release packet khi callback kết thúc; muốn forward nguyên packet thì phải retain phù hợp hoặc tạo retained duplicate theo API của packet/holder.

### Không release riêng content rồi lại release packet

```java
// Sai nếu packet còn là owner của content:
packet.content().release();
packet.release(); // Có thể double-release cùng vùng chứa.
```

Dùng một hợp đồng ownership nhất quán. Nếu tách retained view của content ra làm owner độc lập, hãy giữ/release đúng reference bổ sung và tránh nhầm lẫn với việc giải phóng holder.

## 9. Decoder và trách nhiệm phát message

Decoder thường chuyển một hoặc nhiều `ByteBuf` inbound thành những frame hay object nghiệp vụ. Vì decoder có thể giữ cumulation từ nhiều lần TCP read, cần nắm rõ ownership của vùng dữ liệu đầu vào và đầu ra.

### 9.1. ByteToMessageDecoder và readRetainedSlice

Ví dụ decoder có length prefix 4 byte:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;

public final class SafeLengthDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {
        if (in.readableBytes() < 4) {
            return;
        }

        in.markReaderIndex();
        int length = in.readInt();

        if (length < 0 || length > MAX_PAYLOAD_BYTES) {
            throw new TooLongFrameException(
                "Invalid length: " + length);
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex();
            return;
        }

        // Decoder quản lý cumulation, output có reference riêng.
        out.add(in.readRetainedSlice(length));
    }
}
```

Vì `ByteToMessageDecoder` quản lý cumulation bên dưới, output sử dụng `readRetainedSlice(length)` để giữ lifetime hợp lệ khi đi xuống downstream. Không dùng `in.readSlice(length)` rồi mặc nhiên cho rằng output sống độc lập sau khi decoder giải phóng hoặc tái sử dụng vùng nhớ.

Trong nhiều giao thức, `LengthFieldBasedFrameDecoder` có sẵn sẽ đơn giản và ít rủi ro hơn decoder tự viết. Dù dùng implementation nào, giới hạn độ dài frame phải được đặt rõ để không tích lũy dữ liệu bất tận từ client.

### 9.2. Decoder có output kiểu String

Nếu codec chuyển `ByteBuf` thành `String`, nó thường có trách nhiệm xử lý ownership của input theo hợp đồng decoder, trong khi `String` là object Java thông thường và **không có `refCnt()`**.

Không release một `String` theo cách release `ByteBuf`, và cũng không release lại input vốn đã được decoder tiêu thụ rồi. Tách rõ input type/output type của mỗi handler.

### 9.3. CompositeByteBuf

`CompositeByteBuf` có thể chứa nhiều component reference-counted. Khi các component được thêm theo API chuyển ownership, composite chịu trách nhiệm quản lý chúng. Khi release composite về 0, những component được nó sở hữu cũng được giải phóng theo hợp đồng.

```java
ByteBuf header = alloc.buffer(4, 4);
ByteBuf body = alloc.buffer(3, 3);

header.writeInt(3);
body.writeBytes(new byte[] {1, 2, 3});

CompositeByteBuf combined = alloc.compositeBuffer(2);
combined.addComponents(true, header, body); // Chuyển ownership.

try {
    System.out.println(combined.readableBytes()); // 7
} finally {
    combined.release(); // Không release riêng header/body lần nữa.
}
```

Đây là **đường thành công** nhằm minh họa ownership. Trong code production, phải xử lý ngoại lệ trong cấp phát hoặc thêm component: những component **chưa được chuyển giao** vẫn cần release ở owner hiện tại, tránh cả leak và double release.

## 10. Outbound write: ai giải phóng ByteBuf gửi đi?

Khi tạo message outbound:

```java
ByteBuf response = ctx.alloc().buffer(4, 4);
response.writeInt(42);
ChannelFuture future = ctx.writeAndFlush(response);
```

Trên đường ghi thông thường của Netty, ứng dụng **chuyển ownership của `response` sang outbound pipeline**. Các thành phần của Netty xử lý việc giải phóng message khi ghi xong hoặc khi thao tác thất bại/bị loại bỏ. Người gọi **không được** tự release cùng một reference ngay sau lời write.

Nếu cần quan sát kết quả:

```java
ctx.writeAndFlush(response).addListener(f -> {
    if (!f.isSuccess()) {
        System.err.println("Write failed: " + f.cause());
        ctx.close();
    }
    // Không response.release() trong listener:
    // outbound pipeline đã nhận ownership.
});
```

**Future của write không phải ACK của peer.** Khi future hoàn tất thành công, điều đó chỉ phản ánh kết quả local write của Netty, không chứng minh ứng dụng phía nhận đã xử lý payload. Hợp đồng giao thức cần message ACK/response nếu phải xác nhận nghiệp vụ.

### 10.1. Không dùng chung một ByteBuf cho hai lần write

```java
ByteBuf message = ctx.alloc().buffer(4, 4);
message.writeInt(123);

ctx.writeAndFlush(message);
ctx.writeAndFlush(message); // SAI: cùng reference đã được chuyển ownership.
```

Nếu thật sự phải gửi cùng byte tới hai channel:

```java
ByteBuf original = ctx.alloc().buffer(4, 4);
original.writeInt(123);

// Tạo hai quyền sở hữu hợp lệ, hai view có chỉ số riêng:
ByteBuf first = original.retainedDuplicate();
ByteBuf second = original.retainedDuplicate();

// Trả reference do caller tạo ban đầu:
original.release();

// Mỗi write nhận một retained reference.
channelA.writeAndFlush(first);
channelB.writeAndFlush(second);
```

**Chú ý:** hai retained duplicates có thể chia sẻ nội dung. Không được sửa vùng byte chung sau khi đã giao cho các channel. Nếu cần dữ liệu độc lập, dùng `copy()`. Hai channel có thể nằm trên hai event loop khác nhau; việc chia sẻ nội dung mutable có thể tạo race dù reference count được tăng đúng.

### 10.2. Write pending khi channel đóng

Nếu channel đóng khi outbound còn pending, các future của những write chưa hoàn tất có thể thất bại và Netty phải xử lý ownership của message pending. Ứng dụng vẫn phải quan sát lỗi để fail request đang đợi hoặc ghi log phù hợp, **không cố release message lần hai chỉ vì write thất bại**.

Ngược lại, nếu message còn nằm trong queue **do ứng dụng tự quản lý** và chưa đưa vào outbound, chính queue/producer phải release các ByteBuf còn lại khi hủy hoặc đóng channel.

## 11. Async handoff: chuyển ByteBuf qua thread khác

Netty khuyến nghị giữ callback event loop ngắn. Nếu việc xử lý payload cần CPU nặng hoặc gọi API blocking, ứng dụng có thể offload sang executor khác. Nhưng chuyển thread **không tự chuyển reference count**; phải xác định ownership tại điểm giao nhiệm vụ.

### 11.1. ChannelInboundHandlerAdapter chuyển ownership vào task

Ví dụ handler nhận `ByteBuf` và không forward xuống pipeline; nó giao buffer cho worker:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class OffloadBytesHandler extends ChannelInboundHandlerAdapter {
    private final Executor workerPool;

    public OffloadBytesHandler(Executor workerPool) {
        this.workerPool = workerPool;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            ctx.fireChannelRead(msg);
            return;
        }

        ByteBuf owned = (ByteBuf) msg;

        try {
            workerPool.execute(() -> {
                String outcome;
                try {
                    // Worker là owner duy nhất của buffer ở bước này.
                    outcome = inspectWithoutSharing(owned);
                } finally {
                    owned.release(); // Release ngay cả khi xử lý lỗi.
                }

                // Chuyển kết quả immutable về executor sở hữu channel.
                try {
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive()) {
                            ctx.writeAndFlush(outcome + "\n");
                        }
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // Kết quả String không giữ ByteBuf; log/metrics nếu cần.
                }
            });
            // Không release owned ở event loop sau khi task được nhận.
        } catch (RejectedExecutionException rejected) {
            // Task không được nhận: ownership vẫn ở handler hiện tại.
            ReferenceCountUtil.release(owned);
            ctx.fireExceptionCaught(rejected);
        }
    }

    private static String inspectWithoutSharing(ByteBuf data) {
        return "BYTES=" + data.readableBytes();
    }
}
```

Điểm quan trọng: `ChannelInboundHandlerAdapter` không auto-release, nên khi handler **không forward**, nó có thể chuyển reference duy nhất sang worker mà không cần `retain()` thêm. Chỉ một bên là owner ở mỗi thời điểm.

Nếu executor từ chối task, nhánh `catch` release buffer do chưa có consumer mới. Nếu task chạy, `finally` trong worker release, kể cả khi xử lý ném exception. Bài này tập trung vào ownership; ứng dụng production còn cần xử lý failure của công việc để fail request hoặc đóng channel đúng chính sách, giới hạn queue và xử lý kết quả đến trễ.

**Ràng buộc thread-safety:** worker không đọc/ghi đồng thời cùng buffer với event loop sau khi ownership đã chuyển; những chỉ số `readerIndex/writerIndex` không phải cơ chế đồng bộ.

### 11.2. Với SimpleChannelInboundHandler phải retain hoặc copy

Nếu thay lớp trên thành `SimpleChannelInboundHandler<ByteBuf>` mặc định, callback `channelRead0` sẽ tự release sau khi kết thúc. Trước khi giao buffer cho worker, cần tạo reference bổ sung:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf retained = msg.retainedDuplicate();

    try {
        workerPool.execute(() -> {
            try {
                process(retained); // Task dùng retained reference.
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        retained.release();
        ctx.fireExceptionCaught(rejected);
    }

    // Lớp SimpleChannelInboundHandler sẽ auto-release msg gốc.
}
```

**Không gọi `msg.release()` thêm trong callback này**, vì đó là nhiệm vụ của auto-release. Không chuyển `msg` trực tiếp sang worker rồi hy vọng nó còn tồn tại khi callback kết thúc.

### 11.3. Queue có quota và hủy request

Ngay cả khi retain/release đúng, nếu producer liên tục thêm nhiều `ByteBuf` vào queue không giới hạn thì bộ nhớ vẫn có thể tăng quá ngân sách. Thiết kế cần:

- Giới hạn số message và tổng byte chưa xử lý.
- Có chính sách khi executor/queue quá tải (từ chối, backpressure hoặc đóng kết nối).
- Release mọi buffer còn trong queue khi operation bị hủy.
- Hoàn tất/fail Promise khi timeout hoặc channel inactive.
- Phân biệt buffer đã được outbound nhận ownership với buffer ứng dụng còn giữ.

**Không dùng tăng ref count để che dấu một queue không có vòng đời.** Retain chỉ hợp lệ nếu bạn biết ai sẽ release và khi nào.

## 12. ByteBuf trong TCP, UDP và TLS

### TCP và codec

TCP là byte stream, không giữ ranh giới từng lần `write`. Decoder có thể giữ dữ liệu dở dang qua nhiều lần đọc. Việc tự retain mọi chunk mà không có giới hạn frame/timeout có thể làm server giữ memory lâu vô hạn.

Nên dùng `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder` hoặc một decoder rõ ràng về cumulation và ownership, đặt `maxFrameLength` phù hợp. Khi decoder phát một `ByteBuf` frame, downstream là owner theo contract pipeline.

### UDP và DatagramPacket

Một `DatagramChannel` có thể nhận nhiều peer qua cùng channel. Handler nhận `DatagramPacket` phải forward/consume/release đúng packet, không dùng `static ByteBuf lastPacket` giữ dữ liệu từ peer trước. Nếu copy nội dung datagram sang object khác, holder ban đầu vẫn cần release nếu không forward.

Một write future thành công của UDP không bảo đảm datagram đã đến peer, tương tự cách reference counting đúng không bảo đảm giao thức đáng tin cậy.

### TLS và SslHandler

`SslHandler` chuyển ciphertext thành dữ liệu ứng dụng và mã hóa outbound. Nó quản lý buffer nội bộ theo hợp đồng của handler. Không release những internal buffer mà application không sở hữu. Khi một business handler nhận `ByteBuf` plaintext ở phía sau TLS pipeline, nó vẫn phải xử lý ownership đúng như mọi inbound buffer khác.

TLS có thể tạo buffer trung gian và thay đổi đường copy; reference counting không biến việc mã hóa thành zero-copy. Đừng dùng một instance `SslHandler` cho nhiều channel chỉ vì muốn “tiết kiệm buffer”.

## 13. Lifecycle: channelInactive, handlerRemoved và shutdown

Một `ByteBuf` có thể được giữ bởi per-channel handler, pending request, scheduled task hoặc queue ứng dụng. Các reference ấy cần được giải phóng khi owner không còn hoạt động.

Ví dụ handler lưu một payload cuối cùng theo channel:

```java
public final class LastPayloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private ByteBuf last; // Instance mới cho mỗi channel.

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        // Copy một bản độc lập cho owner này.
        ByteBuf next = msg.copy();

        ByteBuf previous = last;
        last = next;
        if (previous != null) {
            previous.release();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cleanup();
    }

    private void cleanup() {
        if (last != null) {
            last.release();
            last = null;
        }
    }
}
```

Ở đây:

- Handler được tạo mới cho mỗi child channel; không dùng một instance có state `last` cho tất cả kết nối.
- `msg.copy()` tạo buffer riêng; `SimpleChannelInboundHandler` tự release inbound `msg` sau callback.
- Mỗi khi thay payload, buffer cũ được release.
- `channelInactive` và `handlerRemoved` cùng gọi `cleanup()`; việc kiểm tra và set null giúp tránh double-release khi cleanup chạy nhiều lần.

**Lưu ý bảo mật và tài nguyên:** không nên giữ payload tùy tiện. Cần giới hạn kích thước copy, thời gian sống và dữ liệu nhạy cảm, đồng thời xử lý trạng thái channel đóng sớm. `copy()` làm tăng memory footprint nếu nhiều channel giữ frame lớn.

### Channel.attr không tự giải phóng mọi tài nguyên

Khi đặt session object vào `Channel.attr(...)` rồi xóa attribute, reference Java từ channel được bỏ đi. Nhưng nếu session giữ `ByteBuf` reference-counted, timer, Promise hoặc queue, ứng dụng vẫn phải giải phóng hoặc hủy chúng đúng cách. `attr.set(null)` **không tự gọi `release()` cho ByteBuf nằm sâu bên trong session object**.

### Shared handler và static field

Không giữ `ByteBuf` per-connection vào trường `static` hoặc instance handler `@Sharable` nếu không có owner/isolation rõ ràng. Nó có thể vừa gây cross-client data leakage vừa phá lifetime, vì channel A release vùng dữ liệu mà B còn dùng.

## 14. Leak detector: phát hiện trường hợp quên release

Netty có cơ chế **ResourceLeakDetector** để hỗ trợ phát hiện một số trường hợp `ByteBuf` reference-counted không được giải phóng đúng cách. Trong Netty 4.x, các mức thường gặp:

| Level | Mục đích khái quát | Tác động |
| --- | --- | --- |
| `DISABLED` | Tắt cơ chế theo dõi leak | Không có báo cáo từ leak detector |
| `SIMPLE` | Theo dõi mẫu với ít chi tiết | Chi phí thấp hơn, không bắt toàn bộ |
| `ADVANCED` | Thu thập thêm vị trí truy cập cho các đối tượng được lấy mẫu | Overhead cao hơn |
| `PARANOID` | Theo dõi rất nhiều hoặc toàn bộ đối tượng đủ điều kiện | Overhead lớn, chủ yếu phục vụ chẩn đoán/test |

Ví dụ cấu hình khi khởi động JVM:

```bash
java -Dio.netty.leakDetection.level=advanced -jar app.jar
```

Trong bài test chuyên biệt, có thể cân nhắc chế độ `paranoid` nếu thời gian chạy và memory cho phép. Không bật mức nặng nhất trên production tải cao mà không đo tác động.

Một cảnh báo thường có các thông tin như:

```text
LEAK: ByteBuf.release() was not called before it's garbage-collected
...
Recent access records: ...
```

Mẫu trên minh họa ý nghĩa log; nội dung thực tế thay đổi theo phiên bản/configuration. Leak detector có thể phát hiện một số buffer khi object wrapper được GC mà reference count chưa về 0; nó **không bảo đảm phát hiện mọi leak ngay lập tức**. Nếu một queue/static map vẫn giữ reference Java tới buffer, GC có thể chưa thu gom wrapper để phát tín hiệu.

### 14.1. touch(hint) khi debugging ownership

```java
ReferenceCountUtil.touch(msg, "after-authentication-gate");
ctx.fireChannelRead(msg);
```

Một số pipeline có thể gắn hint theo các giai đoạn chuyển ownership. Khi leak detector ở mức thích hợp, thông tin này giúp xác định nơi một buffer đã đi qua. `touch` không retain/release và không phải giải pháp khắc phục leak.

### 14.2. Cách điều tra leak

1. Xác nhận warning là leak của object/đường đi nào, không quy mọi OOM thành leak ByteBuf.
2. Xác định ai **đã nhận ownership cuối cùng** và nhánh nào không release.
3. Kiểm tra error path, cancellation, timeout, executor rejection, channelInactive và handlerRemoved.
4. Xem các collection giữ ByteBuf lâu: `static Map`, pending request, async queue, scheduled lambda.
5. Kiểm tra `SimpleChannelInboundHandler` có tự release, còn custom handler có forward hay consume.
6. Bổ sung test kiểm tra `refCnt() == 0` sau khi consumer cuối hoàn tất.
7. Theo dõi cả direct memory, heap, pooled allocation, số buffer pending và thời gian giữ dữ liệu.

**Không “sửa” leak chỉ bằng `System.gc()`** hoặc tăng `MaxDirectMemorySize`. Những cách đó có thể thay đổi biểu hiện nhưng không thiết lập lại ownership đúng.

## 15. Kiểm thử reference counting bằng EmbeddedChannel

`EmbeddedChannel` chạy pipeline trong bộ nhớ, hữu ích để kiểm tra việc handler consume/forward/release mà không cần mở TCP socket.

### 15.1. AutoRelease của SimpleChannelInboundHandler

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AutoReleaseTest {
    @Test
    void consumesAndReleasesInboundByteBuf() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertEquals(3, msg.readableBytes());
                    // Không forward, không release thủ công.
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(
            new byte[] {1, 2, 3});
        try {
            // Message đã bị terminal handler consume.
            assertFalse(channel.writeInbound(input));
            assertEquals(0, input.refCnt());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test giữ biến `input` để kiểm tra `refCnt()` nhưng **không đọc nội dung** sau khi ref count về 0. Đây là một trường hợp duy nhất mà kiểm tra trạng thái wrapper đã release có ích trong test.

### 15.2. Retain trước khi forward trong SimpleChannelInboundHandler

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RetainedForwardTest {
    @Test
    void downstreamReceivesValidReference() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.fireChannelRead(msg.retain());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(new byte[]{7, 8});
        try {
            assertTrue(channel.writeInbound(input));

            ByteBuf received = channel.readInbound();
            assertNotNull(received);
            try {
                assertEquals(1, received.refCnt());
                assertEquals(2, received.readableBytes());
                assertEquals(7, received.readUnsignedByte());
            } finally {
                received.release();
            }

            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Dòng `msg.retain()` tăng ref count để downstream có một owner hợp lệ sau khi handler hiện tại auto-release. Nếu bỏ retain, output từ handler có thể đã invalid trước khi test `readInbound()`.

### 15.3. Kiểm thử copy khác retainedSlice

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ViewLifetimeTest {
    @Test
    void retainedSliceKeepsStorageAliveAndCopyIsIndependent() {
        ByteBuf root = Unpooled.wrappedBuffer(
            new byte[]{10, 20, 30, 40});

        ByteBuf view = root.retainedSlice(1, 2);
        ByteBuf copy = root.copy(1, 2);

        try {
            assertEquals(2, root.refCnt());
            root.setByte(1, 99);

            assertEquals(99, view.getUnsignedByte(0));
            assertEquals(20, copy.getUnsignedByte(0));

            root.release(); // retainedSlice vẫn giữ storage.
            assertEquals(1, view.refCnt());
            assertEquals(99, view.getUnsignedByte(0));
        } finally {
            // root đã release một lần ở phần try.
            // Nếu assert thất bại sớm, cleanup phải giải phóng hợp lệ.
            if (root.refCnt() > 1) {
                root.release();
            }
            view.release();
            copy.release();
        }
        assertEquals(0, view.refCnt());
    }
}
```

Lưu ý test dùng `root.refCnt()` để quyết định cleanup reference của root khi exception xảy ra trước lời release. Trong code production, nên ưu tiên cấu trúc sở hữu rõ hơn thay vì đoán quyền sở hữu dựa vào ảnh chụp `refCnt()`; test tập trung vào quan hệ lifetime của view và source.

### 15.4. Test decoder và reference count của frame

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FrameOwnershipTest {
    @Test
    void emitsOneFrameAndConsumerReleasesIt() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)
        );

        try {
            ByteBuf first = Unpooled.buffer();
            first.writeInt(3);
            first.writeByte(10);

            assertFalse(channel.writeInbound(first));

            ByteBuf second = Unpooled.wrappedBuffer(
                new byte[]{20, 30});
            assertTrue(channel.writeInbound(second));

            ByteBuf payload = channel.readInbound();
            assertNotNull(payload);
            try {
                assertEquals(3, payload.readableBytes());
                assertEquals(10, payload.readUnsignedByte());
                assertEquals(20, payload.readUnsignedByte());
                assertEquals(30, payload.readUnsignedByte());
            } finally {
                payload.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Khi đưa buffer vào `EmbeddedChannel.writeInbound(...)`, test chuyển ownership cho pipeline. Nếu decoder tích lũy phần frame chưa đủ, nó chịu trách nhiệm giữ và giải phóng cumulation theo lifecycle. Khi lấy một frame ra từ `readInbound()`, **test trở thành consumer cuối** và phải release.

### 15.5. Những tình huống nên bổ sung

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Handler consume ByteBuf | Ref count về 0 sau khi xử lý |
| Adapter forward | Downstream là owner, upstream không release |
| SimpleHandler forward thiếu retain | Test phát hiện lifetime sai |
| SimpleHandler forward có retain | Downstream đọc hợp lệ và release cuối |
| Lấy `retainedSlice` rồi release parent | View vẫn hợp lệ cho đến khi release |
| Dùng `copy` | Snapshot độc lập và release riêng |
| Gửi ByteBuf outbound | Caller không release sau chuyển ownership |
| Outbound write fail | Future xử lý failure, buffer được dọn theo hợp đồng |
| Một request bị timeout khi giữ ByteBuf | Buffer ứng dụng giữ riêng được release đúng nhánh |
| Executor từ chối task | Không mất owner, buffer được release |
| Channel inactive với timer giữ buffer | Timer bị hủy và buffer được release |
| DatagramPacket bị filter | Holder/content không leak hoặc double-release |
| CompositeByteBuf nhiều component | Release composite dọn đúng các component |
| Frame TCP bị chia/gộp | Decoder tích lũy và phát frame đúng số lần |

`EmbeddedChannel` kiểm thử semantics của handler/codec, **không kiểm tra đầy đủ** TCP socket, TLS handshake thực, memory allocator dưới tải hay số lần phân mảnh mạng. Với production cần kết hợp integration test và giám sát leak/direct memory.

## 16. Reference counting và backpressure

Một pipeline có thể quản lý reference count **đúng hoàn toàn** nhưng vẫn cạn bộ nhớ nếu giữ quá nhiều message cùng lúc. Ví dụ server nhận 10.000 request, mỗi request tạo một retained buffer và xếp vào queue chờ dịch vụ downstream bị chậm.

```mermaid
flowchart LR
    C["Client gửi dữ liệu"]
    N["Channel inbound ByteBuf"]
    Q["Queue ứng dụng<br/>retained buffers"]
    W["Worker pool chậm"]
    R["Release khi hoàn tất"]
    C --> N --> Q --> W --> R
```

Nếu producer nhanh hơn consumer, queue có thể tăng không giới hạn. Dù mỗi buffer cuối cùng đều được release, **thời gian giữ reference** quá dài vẫn gây áp lực bộ nhớ.

Kiểm soát theo nhiều tầng:

- **Frame limit:** dùng decoder có `maxFrameLength`.
- **Per-channel quota:** giới hạn số message và tổng byte đang giữ bởi một kết nối.
- **Application quota:** giới hạn aggregate pending bytes, worker queue, concurrency.
- **Outbound backpressure:** xem `channel.isWritable()` và `WRITE_BUFFER_WATER_MARK`.
- **Inbound read control:** cân nhắc tạm ngừng `AUTO_READ` theo thiết kế để tránh tiếp tục nhận khi downstream quá tải.
- **Timeout/cancellation:** mọi request terminal phải release các reference mà application còn sở hữu.

**`retain()` không phải một phương pháp “chống leak” và `release()` không tự giải quyết overload.** Retain quản lý quyền tồn tại hợp lệ; quota và backpressure quản lý lượng dữ liệu được phép tồn tại.

## 17. Những lỗi phổ biến và cách sửa

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Nhận `ByteBuf` rồi không forward và không release | Leak | Release khi consume, hoặc dùng handler autoRelease phù hợp |
| Adapter forward rồi release | Downstream dùng buffer không hợp lệ | Chuyển ownership đúng một lần, không release ở upstream |
| SimpleHandler forward không retain | Auto-release làm mất lifetime | `msg.retain()` hoặc retained view/copy |
| SimpleHandler tự release dù autoRelease bật | Double release | Để lớp cơ sở release reference của nó |
| Cùng ByteBuf được write hai lần không retain | Hai write tranh một owner | Tạo copy hoặc retainedDuplicate riêng |
| Giữ ByteBuf vào static field hoặc unbounded queue | Memory giữ lâu, cross-connection state | Owner per-connection và quota/cleanup |
| Chỉ release trong success path | Leak khi exception, timeout, reject | Release cho mọi terminal branch |
| Release ByteBuf trong write listener khi outbound đã nhận | Double release | Chỉ quan sát future, không release lần nữa |
| Giữ `slice()` sau khi parent release | Invalid memory lifetime | Dùng `retainedSlice()` hoặc `copy()` |
| Coi `retainedSlice()` là snapshot bất biến | Data aliasing và race | Dùng copy nếu nội dung phải độc lập |
| Release content rồi release holder | Double release | Giữ owner theo ByteBufHolder/DatagramPacket |
| Xóa `Channel.attr` chứa object với ByteBuf | Reference bên trong không được release | Gọi cleanup trên session/resource có owner |
| Quên xử lý executor rejection | Leak ở nhánh task không được nhận | Release khi từ chối, fail request |
| Chỉ tăng direct memory limit khi có leak | Che dấu lỗi, sự cố quay lại | Truy vết ownership bằng test và leak detector |

### Lỗi thường thấy: IllegalReferenceCountException

```text
io.netty.util.IllegalReferenceCountException: refCnt: 0
```

Điều này thường cho thấy code đã truy cập hoặc cố giữ một reference không còn hợp lệ. Cần tìm **lời release xảy ra trước đó** và ownership handoff, không chỉ sửa dòng đang ném exception.

### Lỗi thường thấy: tăng memory dù không có leak warning

Nếu queue vẫn giữ reference Java tới `ByteBuf`, leak detector có thể chưa báo. Hãy theo dõi lượng buffer giữ lại trong queue, số request pending, mức pooled/direct memory và thời gian sống của các task. GC không thể giải phóng một object vẫn đang reachable từ queue hoặc static field.

## 18. Checklist review trước khi deploy

Khi review một handler hoặc decoder Netty, hãy trả lời:

1. Ai tạo buffer này? Ban đầu ref count bao nhiêu?
2. Callback hiện tại **forward**, **consume**, **transform**, **store** hay **send**?
3. Nếu forward, nơi hiện tại có release nhầm không?
4. Nếu consume, ai thực hiện release? Handler hay lớp cơ sở autoRelease?
5. Nếu tạo retained view, có release tương ứng khi consumer kết thúc không?
6. Nếu tạo copy, owner của copy có độc lập và có cleanup chưa?
7. Nếu executor nhận buffer để xử lý async, nhánh executor từ chối task có release không?
8. Khi timeout, channelInactive, handlerRemoved hoặc shutdown, buffer nào còn trong queue?
9. Khi gửi outbound, listener có release nhầm message do Netty đã sở hữu không?
10. Có giới hạn số buffer và tổng byte đang giữ cho mỗi channel không?
11. Có đặt maxFrameLength để tránh cumulation quá lớn không?
12. Có sử dụng `EmbeddedChannel` test cả success/failure/close và kiểm tra refCnt không?
13. Leak detector có được bật ở mức thích hợp cho môi trường test/staging không?
14. Có nhầm GC với reference counting hoặc `Channel.attr.set(null)` với giải phóng ByteBuf không?

### Những quy tắc ngắn gọn

- **Tạo để tự dùng:** release ở owner cuối.
- **Forward:** giao ownership, không release tại upstream.
- **Consume:** release, trừ khi handler autoRelease chịu trách nhiệm.
- **Giữ thêm:** retain hoặc copy; mỗi owner release phần của mình.
- **Gửi outbound:** Netty nhận ownership; caller quan sát future, không release trùng.
- **Hủy/lỗi/đóng:** xử lý cleanup đúng như success path, không để buffer mồ côi.

## 19. Câu hỏi tự kiểm tra

1. `refCnt()` biểu diễn số biến Java tham chiếu tới ByteBuf hay số ownership reference của Netty?
2. Khi `release()` trả `true`, cần hiểu điều gì về lifetime của buffer?
3. Vì sao `ByteBuf` dùng heap memory vẫn phải release đúng hợp đồng?
4. `ChannelInboundHandlerAdapter` và `SimpleChannelInboundHandler<ByteBuf>` khác nhau thế nào về autoRelease?
5. Vì sao forward buffer từ `SimpleChannelInboundHandler` thường cần `retain()`?
6. Gọi `ctx.fireChannelRead(msg)` rồi `ReferenceCountUtil.release(msg)` có nguy hiểm thế nào?
7. Vì sao đặt cùng `ByteBuf` vào hai lời `writeAndFlush` là lỗi nếu không có thêm ownership?
8. `slice()` và `retainedSlice()` khác nhau về lifetime ra sao?
9. Vì sao `copy()` có thể phù hợp hơn `retainedSlice()` khi cần snapshot bất biến?
10. Khi decoder phát frame bằng `readRetainedSlice(n)`, trách nhiệm release chuyển cho ai?
11. Nếu `DatagramPacket` bị loại bỏ trong gate, nên release packet hay chỉ release content?
12. Nếu một worker pool từ chối task xử lý ByteBuf, ai phải release trong nhánh reject?
13. Vì sao `Channel.attr(KEY).set(null)` chưa chắc giải phóng những ByteBuf do session giữ?
14. Có phải `ResourceLeakDetector` luôn phát hiện ngay mọi buffer bị quên release không? Vì sao?
15. Vì sao quản lý reference count đúng chưa đủ bảo vệ server khi queue ứng dụng tăng không giới hạn?
16. Khi cần giữ inbound ByteBuf qua callback của `SimpleChannelInboundHandler`, bạn chọn retain, retainedDuplicate hay copy dựa trên những tiêu chí nào?
17. Một future write thất bại có nghĩa application phải release ByteBuf đã giao cho outbound hay không?
18. Test `EmbeddedChannel` có thể kiểm tra gì về ownership, và phần nào vẫn cần integration/load test?

**Bài tập thực hành:** tạo một pipeline `EmbeddedChannel` gồm handler quan sát, decoder length-prefix và consumer `SimpleChannelInboundHandler<ByteBuf>`. Viết test cho cả ba nhánh: forward, consume và reject; kiểm tra `refCnt()` của buffer sau khi consumer cuối xử lý. Tiếp theo, tạo một retained slice và một copy từ cùng buffer, thay đổi byte nguồn để quan sát aliasing; release các owner đúng số lần. Cuối cùng, thêm một bounded worker queue nhận ByteBuf, mô phỏng nhánh task được nhận, nhánh từ chối, timeout và channel đóng để bảo đảm không leak hoặc double-release.

## 20. Ghi nhớ

**Reference counting là hợp đồng vòng đời và quyền sở hữu của ByteBuf.** Buffer mới thường có `refCnt=1`; `retain()` giữ thêm một reference, `release()` trả lại một reference, và khi count về 0 thì không được tiếp tục truy cập dữ liệu. Trong inbound pipeline, handler phải chọn rõ **forward**, **consume** hoặc **transform**. `ChannelInboundHandlerAdapter` không auto-release, trong khi `SimpleChannelInboundHandler` mặc định auto-release message được chấp nhận; muốn forward cùng reference-counted message từ handler này phải giữ thêm ownership thích hợp. `slice/duplicate` chia sẻ storage mà không tự retain, còn `retainedSlice/retainedDuplicate` giữ thêm lifetime và `copy` tạo dữ liệu độc lập. Khi ghi outbound, Netty quản lý message đã nhận ownership; application không release trùng. Mọi nhánh exception, timeout, executor rejection, channelInactive và shutdown cần cleanup đầy đủ, kết hợp leak detection, giới hạn frame và backpressure để server hoạt động ổn định lâu dài.
