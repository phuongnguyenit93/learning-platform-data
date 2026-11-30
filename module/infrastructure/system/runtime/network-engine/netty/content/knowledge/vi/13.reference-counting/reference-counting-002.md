# refCnt, retain và release

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ, hiểu `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP; đồng thời thực hành `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Chương **Quản lý tham chiếu** giải quyết một phần quan trọng của tính đúng trong hệ thống I/O hiệu năng cao: **ai sở hữu buffer và lúc nào buffer không còn được dùng nữa?**

Ba thao tác cốt lõi của Netty là:

- **`refCnt()`:** quan sát số tham chiếu hiện tại theo hợp đồng `ReferenceCounted`.
- **`retain()`:** ghi nhận thêm quyền sở hữu hợp lệ đối với nội dung để buffer có thể tiếp tục tồn tại khi một bên khác release.
- **`release()`:** trả lại một quyền sở hữu; khi reference count về 0, vùng lưu trữ liên quan có thể được tái sử dụng/giải phóng và không còn được truy cập qua reference đã hết hiệu lực.

Nếu giữ buffer quá lâu, bộ nhớ heap/direct/pooled có thể tích tụ. Nếu release quá sớm, ứng dụng có thể nhận `IllegalReferenceCountException` hoặc truy cập dữ liệu không còn thuộc quyền sở hữu. Nếu quên release sau khi hoàn tất, leak có thể không lộ ngay trong unit test nhỏ, nhưng biểu hiện khi có nhiều kết nối và tải kéo dài.

> **Tư duy trọng tâm:** `refCnt` là cơ chế quản lý vòng đời, **không phải khóa đồng bộ**, **không phải số lượng handler đang đọc**, và **không thay thế định nghĩa quyền sở hữu** của từng message. Mỗi lần tạo thêm quyền sở hữu bằng retain cần có một đường release tương ứng, trừ khi quyền sở hữu được chuyển giao cho một thành phần khác theo hợp đồng rõ ràng.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích mục đích của `ReferenceCounted`, `ByteBuf.refCnt()`, `retain()` và `release()` trong Netty.
2. Phân biệt **sở hữu độc quyền**, **chia sẻ có retain** và **chuyển quyền sở hữu** trong pipeline.
3. Biết khác biệt giữa `slice()/duplicate()` và `retainedSlice()/retainedDuplicate()` cùng với `copy()`.
4. Áp dụng đúng vòng đời của inbound message trong `SimpleChannelInboundHandler`, `ChannelInboundHandlerAdapter` và `ByteToMessageDecoder`.
5. Chuyển `ByteBuf` sang outbound pipeline hoặc worker pool mà không double release/use-after-release.
6. Giải thích tại sao reference count đúng **không tự làm ByteBuf thread-safe**, và vì sao async task cần giới hạn queue/backpressure.
7. Xử lý `ByteBufHolder`, `DatagramPacket` và lưu ý TLS, TCP fragmentation trong quản lý buffer.
8. Dùng `EmbeddedChannel`, leak detector, test lỗi/hủy/timeout để kiểm tra ownership.
9. Xây dựng ví dụ TCP Echo với `retainedDuplicate()`, xử lý lỗi và dọn tài nguyên có kiểm soát.

## 2. Vì sao Netty cần reference counting?

Java có garbage collector, nhưng điều đó không có nghĩa mọi tài nguyên bộ nhớ I/O được quản lý hiệu quả chỉ bằng việc chờ GC. Netty có thể dùng **direct memory**, **pooled allocator**, buffer dùng chung backing storage và nhiều lớp codec để giảm việc cấp phát/copy trong đường dữ liệu nóng.

Những đối tượng như `ByteBuf` có thể thực hiện `io.netty.util.ReferenceCounted`, để ứng dụng và pipeline **trả lại quyền sử dụng** khi không còn cần dữ liệu:

```mermaid
flowchart LR
    A["Allocator / decoder tạo ByteBuf<br/>refCnt ban đầu thường = 1"] --> B["Một chủ sở hữu"]
    B --> C{"Giữ lại hoặc bàn giao?"}
    C -->|"retain()"| D["Thêm một quyền sở hữu"]
    C -->|"transfer"| E["Thành phần nhận có trách nhiệm"]
    D --> F["Mỗi owner release phần của mình"]
    E --> F
    F --> G{"refCnt tới 0?"}
    G -->|"Chưa"| H["Nội dung vẫn có owner hợp lệ"]
    G -->|"Rồi"| I["Deallocate/recycle theo implementation"]
```

Với một `ByteBuf` được cấp phát thông thường, `refCnt` ban đầu thường là **1**. Khi gọi `retain()`, counter tăng; khi gọi `release()`, counter giảm. Lúc giá trị đạt 0, buffer không còn hợp lệ để truy cập và allocator có thể thu hồi/tái sử dụng backing memory.

### Reference count không nói có bao nhiêu Java reference

Giả sử:

```java
ByteBuf a = Unpooled.buffer(16);
ByteBuf b = a; // Chỉ có thêm một biến Java trỏ cùng object.
```

Hai biến `a` và `b` không có nghĩa `refCnt()==2`. Chỉ gán tham chiếu Java **không gọi retain**; reference count vẫn được quản lý theo API `ReferenceCounted` và hợp đồng ownership.

Tương tự, Java GC vẫn có thể thấy object wrapper, nhưng Netty cần biết **khi nào nội dung có thể thu hồi**. Một reference Java tồn tại không tạo quyền truy cập hợp lệ nếu `refCnt` đã xuống 0.

## 3. Hợp đồng `ReferenceCounted`

Các API chính:

| API | Ý nghĩa | Điều không có nghĩa |
|---|---|---|
| `refCnt()` | Giá trị số tham chiếu của object theo implementation | Không phải số thread đang dùng hoặc số Java variable |
| `retain()` | Giữ thêm một reference hợp lệ | Không copy nội dung, không khóa buffer |
| `retain(int increment)` | Giữ thêm nhiều reference theo số dương | Không có nghĩa nhiều thread có thể sửa chung tự do |
| `release()` | Trả một reference | Không nhất thiết giải phóng backing storage ngay nếu còn references khác |
| `release(int decrement)` | Trả nhiều reference theo số dương | Không phải cách “dọn cho chắc” nếu không biết mình sở hữu bao nhiêu |
| `touch()` / `touch(hint)` | Cung cấp dấu vết sử dụng cho công cụ phát hiện leak khi được hỗ trợ | Không tăng/giảm reference count |
| `ReferenceCountUtil.release(obj)` | Giải phóng nếu object hỗ trợ `ReferenceCounted` | Không tự xác định ai thực sự sở hữu object |
| `ReferenceCountUtil.retain(obj)` | Retain nếu object hỗ trợ `ReferenceCounted` | Không tự nhân bản dữ liệu |

Đối với `ByteBuf`, sau khi counter xuống 0, nhiều phép đọc/ghi sẽ phát sinh `IllegalReferenceCountException`. Không dựa vào việc một implementation tình cờ cho phép đọc vùng bộ nhớ đã recycle: đó là lỗi ownership, có thể làm lộ dữ liệu của message khác.

### Thứ tự thường gặp của reference count

```text
Cấp phát buffer:       refCnt=1
retain():              refCnt=2
release():             refCnt=1    (chưa deallocate)
release():             refCnt=0    (quyền sở hữu cuối cùng chấm dứt)
readByte() sau đó:     không hợp lệ
```

Các con số là minh họa với root buffer thông thường. Với **derived buffer** như retained slice, mô hình nội bộ có thể dùng shared hoặc độc lập reference-count wrapper; **không suy luận vòng đời của view chỉ từ việc in một counter trên parent**. Điều cần giữ là quyền sở hữu hợp lệ của mỗi object/view đã bàn giao.

## 4. Demo nhỏ: refCnt tăng giảm như thế nào?

Đoạn mã Java độc lập cho Netty 4.1.x:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class RefCntWalkthrough {
    private RefCntWalkthrough() {}

    public static void main(String[] args) {
        ByteBuf buffer = Unpooled.buffer(8);

        System.out.println("new: " + buffer.refCnt());   // 1
        buffer.writeInt(123456);

        buffer.retain();
        System.out.println("retain: " + buffer.refCnt()); // 2

        boolean deallocatedFirst = buffer.release();
        System.out.println("release #1: " +
            deallocatedFirst + ", refCnt=" + buffer.refCnt());

        // Một reference vẫn còn, nên được phép đọc.
        System.out.println("int=" + buffer.getInt(0));

        boolean deallocatedLast = buffer.release();
        System.out.println("release #2: " +
            deallocatedLast + ", refCnt=" + buffer.refCnt());

        // Không đọc/ghi buffer nữa sau khi quyền sở hữu cuối cùng hết.
    }
}
```

Kết quả dự kiến với buffer này:

```text
new: 1
retain: 2
release #1: false, refCnt=1
int=123456
release #2: true, refCnt=0
```

Đây là ví dụ minh họa khi **cùng một luồng kiểm soát cả hai quyền sở hữu**. Trong hệ thống thực, chỉ tạo thêm reference khi có **một lý do và một owner cụ thể**, thay vì gọi `retain()` tùy tiện để né lỗi.

### Giá trị boolean của release

`release()` trả về `true` khi thao tác đó làm reference count đạt 0 và object được deallocate theo hợp đồng; trả `false` nếu vẫn còn reference hợp lệ. Không dùng boolean này như tín hiệu “message đã gửi thành công” hay “peer đã đọc”.

Lỗi thường gặp:

```java
ByteBuf b = Unpooled.buffer(8);
b.release();
b.release(); // SAI: thêm release khi refCnt đã là 0.
```

Lần release thứ hai có thể ném `IllegalReferenceCountException`. **Không giải quyết bằng `while (b.refCnt() > 0) b.release()` trong code ứng dụng**, vì có thể đang lấy mất quyền sở hữu hợp lệ của thành phần khác.

## 5. Ownership: phân biệt tạo, mượn, giữ và chuyển giao

Mỗi message nên có hợp đồng về ownership:

| Tình huống | Ai sở hữu ở bước này? | Ai release? |
|---|---|---|
| `allocator.buffer()` trả ByteBuf mới | Caller tạo buffer | Caller, **trừ khi** chuyển quyền sở hữu |
| Handler nhận inbound và **tiêu thụ** mà không forward | Handler | Handler tự release hoặc auto-release phù hợp |
| Handler gọi `ctx.fireChannelRead(msg)` | Quyền sở hữu chuyển cho downstream | Thành phần downstream tiêu thụ hoặc forward tiếp |
| Handler cần giữ bản dùng sau callback | Handler tạo ownership mới bằng `retain` hoặc `copy` | Handler/async task release bản đang giữ |
| Gọi `writeAndFlush(msg)` thành công ở mức bàn giao pipeline | Outbound pipeline/transport | Thành phần xử lý outbound theo contract |
| Ứng dụng giữ ByteBuf trong queue chưa write | Chính ứng dụng | Ứng dụng release khi gửi không thành công, hủy, timeout hoặc close |
| Decoder phát `out.add(retainedSlice)` | Downstream nhận một reference hợp lệ | Handler tiêu thụ sau cùng |
| `EmbeddedChannel.readOutbound()` trả ByteBuf | Test nhận message | Test release sau khi assert |

Điểm quan trọng là **chuyển quyền sở hữu** và **chia sẻ có retain** khác nhau.

**Transfer:** bên A giao đối tượng cho bên B, từ đó A không tiếp tục dùng/release đối tượng đã bàn giao. Không nhất thiết tăng refCnt khi transfer.

**Share:** A vẫn cần dùng trong khi B cũng cần dùng. A phải bảo đảm có reference/lifetime độc lập cho B, ví dụ `retain()`/`retainedDuplicate()` hoặc `copy()`, rồi mỗi owner xử lý reference của mình.

### Ví dụ hai owner

```text
Handler nhận inbound ByteBuf
    |
    +-- Giữ để phân tích thêm (owner A)
    |
    +-- retain() -> giao cho outbound (owner B)
        |
        +-- outbound hoàn tất -> release phần B

Khi owner A hoàn tất -> release phần A
```

Nếu handler là `SimpleChannelInboundHandler<ByteBuf>` với auto-release, chính framework sẽ thực hiện release phần inbound sau `channelRead0`. Vì vậy, khi handler muốn echo input mà không copy, cần tạo **reference được giữ lại** cho outbound trước khi callback kết thúc.

## 6. `retain()` là giữ vòng đời, không phải tạo bản sao

`retain()` cho phép **thêm quyền sở hữu dữ liệu hiện có**. Không có bảo đảm rằng backing storage được nhân bản.

```java
ByteBuf data = Unpooled.copiedBuffer(
    "hello", java.nio.charset.StandardCharsets.UTF_8
);

data.retain();    // Hai reference hợp lệ đối với nội dung.
try {
    // Đọc dữ liệu thông qua reference đang còn hiệu lực.
    System.out.println(data.toString(
        java.nio.charset.StandardCharsets.UTF_8
    ));
} finally {
    data.release(); // Trả reference giữ thêm.
    data.release(); // Trả reference ban đầu.
}
```

Cách viết này chỉ nhằm mô tả hai quyền sở hữu được quản lý **trong cùng một method**. Trong code thực tế, không phải mọi nhánh đều có hai lần release tại một nơi. Khi một reference được chuyển cho thành phần khác, **chính owner mới** sẽ chịu trách nhiệm giải phóng nó.

### Vì sao retain không giải quyết thread safety?

Hai thread có thể giữ hai reference hợp lệ đến cùng dữ liệu, nhưng cùng gọi `readByte()` trên **chính một object ByteBuf** vẫn có thể cùng sửa `readerIndex`. Ngay cả `duplicate()` với indices riêng vẫn có thể chia sẻ nội dung: nếu một thread ghi byte và thread kia đọc cùng vùng, reference counting không tạo synchronization cần thiết.

Thực hành tốt:

- Dùng snapshot `byte[]`/`copy()` nếu cần nội dung độc lập, ổn định giữa các thread.
- Nếu dùng shared backing buffer vì hiệu năng, quy định rõ **không có ghi đồng thời**, executor sở hữu index và thời điểm release.
- Khi async task cần đọc sau callback, giữ reference trước khi callback kết thúc rồi release trong `finally`.
- Giới hạn queue/tác vụ; reference đúng có thể khiến dữ liệu sống **quá lâu** nếu owner không bao giờ hoàn tất.

## 7. `release()` và các sai lầm giải phóng

`release()` là thao tác **trả quyền sở hữu**, không phải "xóa ngay các bytes". Với pooled allocator, vùng nhớ có thể được trả về pool; điều đó không có nghĩa được zero-fill hoặc làm sạch mật mã.

Các lỗi phổ biến:

1. **Double release:** hai handler cùng coi mình là owner và đều release một reference.
2. **Use-after-release:** tiếp tục `getBytes`/`readByte` sau khi refCnt đã về 0.
3. **Missing release:** nhận ByteBuf, tiêu thụ nó nhưng không forward và không release.
4. **Retain without paired release:** gọi retain trước khi offload nhưng bỏ qua release khi task bị cancel, reject hoặc ném exception.
5. **Release too early:** tạo slice không retained, chuyển cho asynchronous handler, rồi parent bị release trước khi bên nhận đọc.
6. **Release wrong object:** một `ByteBufHolder` đã release còn bị release thêm `content()` mà không có extra ownership.
7. **"Cleanup bằng refCnt":** thấy refCnt lớn rồi gọi release nhiều lần để về 0, vô tình phá lifetime của owner khác.

**Không dùng `ReferenceCountUtil.safeRelease(obj)` làm cách che mọi exception ownership.** Hàm đó hữu ích ở một số đường dọn tài nguyên bảo vệ hệ thống và có thể log lỗi, nhưng nếu abuse để bỏ qua double release, bug vẫn tồn tại. Phải tìm ra nguồn tạo ownership và cặp trả nó.

### Vì sao cần finally?

Vì bất kỳ đoạn xử lý nào cũng có thể lỗi:

```java
ByteBuf own = allocator.buffer();
try {
    encodePayload(own);
    processLocally(own);
} finally {
    own.release();
}
```

`allocator`, `encodePayload` và `processLocally` là các thành phần minh họa. Mẫu này đúng nếu **ownership vẫn thuộc method này** trong cả hai lời gọi. Nếu `processLocally` đã chuyển buffer cho outbound pipeline, `finally` không được release lại cùng quyền sở hữu; phải thay đổi thiết kế ownership, ví dụ tạo buffer khác hoặc dùng cờ transfer rõ ràng.

## 8. `SimpleChannelInboundHandler` và tự động release

Một trong những đặc điểm quan trọng nhất của Netty là `SimpleChannelInboundHandler<I>`. Với message có kiểu phù hợp, handler thường được tạo với **`autoRelease=true`** (mặc định).

Ví dụ:

```java
public final class ConsumeHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                ByteBuf message) {
        int size = message.readableBytes();
        System.out.println("consumed " + size + " bytes");
        // KHÔNG gọi message.release() tại đây.
    }
}
```

Khi `channelRead0` trả về, `SimpleChannelInboundHandler` sẽ release inbound message mà nó đã xử lý theo cơ chế auto-release. Vì vậy **không release thủ công thêm lần nữa** nếu chỉ tiêu thụ trong callback.

### Lỗi 1: release thêm

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf message) {
    process(message);
    message.release(); // SAI với autoRelease=true mặc định.
}
```

Sau khi method trả về, framework còn thực hiện release, dẫn đến double release nếu không còn owner khác.

### Lỗi 2: forward nhưng không retain

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf message) {
    ctx.fireChannelRead(message); // NGUY HIỂM với autoRelease=true.
}
```

Nếu message sẽ được xử lý sau callback bởi một handler khác/executor khác, auto-release có thể làm message mất hiệu lực trước lúc downstream dùng. Cách có chủ đích:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf message) {
    ctx.fireChannelRead(message.retain());
    // autoRelease sẽ trả reference inbound của handler này.
    // Downstream nhận phần ownership vừa retain.
}
```

**Tùy chọn khác:** dùng `ChannelInboundHandlerAdapter` để toàn quyền bàn giao message, hoặc tạo `SimpleChannelInboundHandler` với auto-release được cấu hình khác nếu đó là hợp đồng rõ ràng. Không làm cả hai cơ chế cùng release một ownership.

### Ngoại lệ và auto-release

`SimpleChannelInboundHandler` release message đã chấp nhận thông qua đường xử lý có `finally`, kể cả khi `channelRead0` ném exception trong các trường hợp thông thường. Tuy vậy, nếu trước khi lỗi bạn đã tạo thêm một retained reference và giao cho task/queue, **reference tăng thêm đó vẫn cần cleanup riêng**. Auto-release không giải phóng mọi ownership phát sinh về sau.

## 9. `ChannelInboundHandlerAdapter`: bạn phải tự quản lý message

`ChannelInboundHandlerAdapter` không tự release message mà subclass **tiêu thụ**. Nếu override `channelRead`, có ba lựa chọn rõ ràng:

**A. Chuyển tiếp ownership:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object message) {
    // Chỉ quan sát; không giữ lại.
    ctx.fireChannelRead(message); // Downstream tiếp quản.
}
```

**B. Tiêu thụ và release:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object message) {
    try {
        processMessage(message);
    } finally {
        ReferenceCountUtil.release(message);
    }
}
```

`processMessage` ở đây là hàm xử lý đồng bộ do ứng dụng định nghĩa; không được âm thầm transfer ownership rồi vẫn chạy `finally` release.

**C. Tiêu thụ một phần rồi chuyển sang một owner khác:** thiết kế có điều kiện cụ thể. Nếu message được forward, không release phần đã transfer. Nếu nhánh lỗi làm message không được forward, release quyền sở hữu cũ để không leak.

`ReferenceCountUtil.release(message)` có thể nhận `Object`; với message thực hiện `ReferenceCounted` nó release tương ứng, còn đối tượng thông thường như `String` không cần release. Điều này có ích cho handler nhận nhiều loại message, nhưng **không tự cho biết handler là owner thực sự**.

## 10. Outbound write: chuyển quyền sở hữu cho pipeline

Khi ứng dụng tạo một `ByteBuf` rồi gửi:

```java
ByteBuf request = channel.alloc().buffer();
request.writeBytes("hello".getBytes(
    java.nio.charset.StandardCharsets.UTF_8
));

ChannelFuture write = channel.writeAndFlush(request);
write.addListener((ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("Write failed: " + done.cause());
    }
});

// KHÔNG request.release() sau khi bàn giao vào outbound pipeline.
```

Netty và các outbound handler tiếp nhận message theo hợp đồng pipeline. Khi write thành công hoặc thất bại, transport/handler phù hợp chịu trách nhiệm giải phóng dữ liệu mà họ sở hữu. **Không release buffer thêm lần nữa trong write listener chỉ vì Future thất bại.**

Cẩn thận hai trường hợp:

- Nếu `request` còn nằm trong **queue riêng của ứng dụng** và chưa đưa vào `write`, ứng dụng vẫn sở hữu nó và phải dọn khi timeout/close.
- Nếu một outbound handler **tạo buffer mới** từ buffer nhận vào, phải quyết định rõ ai release input và ai sở hữu output. Handler tự viết không được dựa vào suy đoán rằng Netty sẽ release mọi message trung gian nếu nó đã chặn message trước khi tới transport.

### Write Future không phải ACK từ peer

`writeFuture.isSuccess()` chỉ báo thao tác ghi hoàn tất theo hợp đồng Netty. Nó không có nghĩa TCP peer đã đọc, decoder đã xử lý, TLS đã xác thực hoặc nghiệp vụ đã commit dữ liệu. Nếu ứng dụng cần xác nhận, phải thiết kế response/ACK với request ID, timeout và idempotency.

### Backpressure không thể chữa bằng retain

Khi peer đọc chậm, outbound queue có thể tích tụ. Nếu ứng dụng tiếp tục `retain()` hoặc tạo buffer mới không giới hạn, refCnt có thể luôn hợp lệ nhưng memory vẫn tăng. Phải dùng `channel.isWritable()`, `channelWritabilityChanged(...)`, write-buffer watermark, giới hạn in-flight/bytes và cơ chế giảm tốc producer.

## 11. `slice`, `duplicate`, `copy` và phiên bản retained

Các API tạo view/copy của `ByteBuf` rất dễ nhầm với retain.

| API | Có thể chia sẻ backing bytes? | Có thao tác retain ownership mới? | Điểm cần nhớ |
|---|---|---|---|
| `slice(index, length)` | Có | Không tự retain | View có index riêng, lifetime phụ thuộc backing storage |
| `readSlice(length)` | Có | Không tự retain | Source tăng readerIndex; view không tự giữ lifetime |
| `duplicate()` | Có | Không tự retain | Chỉ số của view độc lập, nội dung thường chia sẻ |
| `retainedSlice(index, length)` | Có | Có | Dành cho view cần sống độc lập về lifetime |
| `readRetainedSlice(length)` | Có | Có | Source tăng readerIndex; downstream có reference hợp lệ |
| `retainedDuplicate()` | Có | Có | View của nội dung với ownership được giữ |
| `copy()` | Không (copy dữ liệu vào buffer mới) | Tạo buffer độc lập, thường refCnt ban đầu 1 | Phải release buffer mới |
| `retain()` | Chính dữ liệu hiện có | Có | Không copy, không cho index riêng nếu dùng cùng object |

Một ví dụ an toàn:

```java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDE", java.nio.charset.StandardCharsets.US_ASCII
);

ByteBuf child = parent.retainedSlice(1, 3); // "BCD".
try {
    // Release owner của parent.
    parent.release();

    // child có retained ownership nên có thể đọc tiếp.
    System.out.println(
        child.toString(java.nio.charset.StandardCharsets.US_ASCII)
    );
} finally {
    child.release(); // Trả ownership của retained view.
}
```

Với `slice()` không retained, việc release parent trước khi dùng view có thể khiến view không còn hợp lệ. Với `copy()`, nội dung được copy và có lifetime riêng; phí copy tăng nhưng dễ kiểm soát khi truyền qua nhiều executor.

**Không mặc định parent.refCnt() và child.refCnt() luôn phải bằng một con số nào đó.** Derived buffer có thể dùng cách quản lý reference count và wrapper khác nhau theo API/implementation; thiết kế dựa vào hợp đồng lifetime, không viết logic nghiệp vụ đoán từ counter của từng view.

### Chia sẻ nội dung không có nghĩa thread-safe

`retainedDuplicate()` cho view với indices riêng nhưng **không bảo đảm snapshot bytes độc lập**. Nếu parent và child cùng ghi lên backing storage từ hai thread, dữ liệu có thể bị race. Muốn xử lý snapshot immutable trên worker pool, dùng `copy()`/`byte[]` hoặc quy tắc không có write đồng thời.

## 12. Decoder TCP và ownership của cumulation

TCP là **byte stream**: mỗi lần `channelRead` không tương ứng một message hoàn chỉnh. `ByteToMessageDecoder` giữ lại byte chưa đủ trong **cumulation** rồi gọi `decode(...)` khi thêm bytes đến.

Một decoder length-field minh họa:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class LengthFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER = 4;
    private static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < HEADER) {
            return;
        }

        int n = in.getInt(in.readerIndex());
        if (n < 0 || n > MAX_PAYLOAD) {
            throw new CorruptedFrameException("Invalid length: " + n);
        }

        if (in.readableBytes() - HEADER < n) {
            return;
        }

        in.skipBytes(HEADER);
        // retained view: downstream vẫn dùng được khi decoder
        // tiếp tục xử lý / release cumulation của nó.
        out.add(in.readRetainedSlice(n));
    }
}
```

Điều cần phân biệt:

- `in` là buffer mà decoder quản lý; **không tự release `in`** trong `decode(...)` vì sẽ phá quy trình cumulation của framework.
- `out.add(in.readRetainedSlice(n))` phát một message có ownership hợp lệ cho downstream.
- Downstream tiêu thụ `ByteBuf` phải release hoặc chuyển ownership tiếp; nếu dùng `SimpleChannelInboundHandler<ByteBuf>`, auto-release xử lý phần inbound đã nhận.
- Nếu thay `readRetainedSlice(n)` bằng `readSlice(n)` rồi phát view ra ngoài, lifetime có thể không đủ khi cumulation được giải phóng.
- Nếu protocol length đến từ peer, phải giới hạn length và tránh trường hợp payload vô hạn/overflow, dù reference counting đang đúng.

**Nên dùng `LengthFieldBasedFrameDecoder` dựng sẵn** cho định dạng phù hợp thay vì tự viết decoder chỉ để thử nghiệm. Khi tự viết, phải kiểm thử fragmented header/payload, nhiều frame trong một buffer, frame quá dài và close khi còn byte chưa đủ.

## 13. Async handoff: giữ ByteBuf sau callback

Một tác vụ worker pool có thể cần xử lý payload lâu hơn vòng đời của `channelRead0`. Cách sai:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> {
        // SAI: SimpleChannelInboundHandler có thể đã release msg
        // trước khi worker được chạy.
        inspectPayload(msg);
    });
}
```

Ở đây `workerPool` và `inspectPayload` chỉ là biến/hàm minh họa.

### Cách 1: snapshot byte[] và không còn phụ thuộc reference count của inbound

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        boundedExecutor.execute(() -> {
            // Chỉ dùng snapshot do ứng dụng sở hữu.
            Result result = process(snapshot);

            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    acceptResult(ctx, result);
                }
            });
        });
    } catch (RejectedExecutionException rejected) {
        ctx.close();
    }
}
```

Các loại `Result`, `boundedExecutor`, `process`, `acceptResult` do ứng dụng tự định nghĩa. Snapshot có thể dùng sau khi inbound auto-release. **Nhưng queue snapshot vẫn phải hữu hạn**, và callback completion cần xử lý lỗi, close, timeout và executor shutdown. Trong ứng dụng có state per Channel, chỉ cập nhật state ở một owner executor rõ ràng.

### Cách 2: retainedDuplicate và finally ở worker

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf held = msg.retainedDuplicate();

    try {
        boundedExecutor.execute(() -> {
            try {
                // Worker chỉ đọc, không sửa đồng thời backing bytes.
                inspectPayload(held);
            } finally {
                held.release(); // Mỗi task trả reference của mình.
            }
        });
    } catch (RejectedExecutionException rejected) {
        held.release(); // Task không được nhận; owner cũ dọn phần retain.
        ctx.close();
    }
    // SimpleChannelInboundHandler auto-release msg ban đầu.
}
```

Với cách này:

- `retainedDuplicate()` phải được tạo **trước** khi callback kết thúc.
- Nếu submit bị reject, nhánh catch release retained reference.
- Nếu task được nhận, worker release trong `finally` kể cả khi xử lý lỗi.
- Không được release `held` lần nữa ở EventLoop sau khi đã bàn giao cho worker.
- Không sửa index/backing storage từ EventLoop trong lúc worker đang đọc view.
- Khi shutdown, task đã chờ trong queue nhưng bị bỏ mà **không chạy** sẽ không thực hiện `finally`; cần chính sách hủy/release ở owner queue. Đây là lý do không nên tùy tiện dùng `shutdownNow()` rồi bỏ qua danh sách Runnable chưa thực thi nếu mỗi Runnable nắm một reference.

### Quan hệ giữa refCnt và EventLoop

`retain/release` giải quyết lifetime, **không** giải quyết event-loop blocking. Đừng đợi task xử lý xong bằng `future.sync()` hoặc `CountDownLatch.await()` bên trong `channelRead0`. Hãy để EventLoop tiếp tục I/O và dùng callback/`ctx.executor().execute(...)` cho completion. Queue, memory budget và số in-flight cần giới hạn.

## 14. Ví dụ TCP Echo: retainedDuplicate khi tự động release inbound

Chương trình sau dùng **Netty 4.1.x**, Java NIO transport và chạy một TCP server/client trên IPv4 loopback trong cùng JVM. Nó cho thấy cách server trả lại đúng payload mà không giữ một inbound reference đã được `SimpleChannelInboundHandler` auto-release.

Giao thức: mỗi frame gồm **4-byte length header** (big-endian) và payload UTF-8, độ dài có giới hạn. Server echo payload, client kiểm tra phản hồi. Đoạn mã cần dependency Netty 4.1.x phù hợp trong project Java.

Tạo `ReferenceCountedEchoDemo.java`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ReferenceCountedEchoDemo {
    private ReferenceCountedEchoDemo() {}

    private static void installFraming(SocketChannel ch) {
        ch.pipeline()
            // Inbound: [length:4 bytes][payload] -> payload ByteBuf
            .addLast(new LengthFieldBasedFrameDecoder(
                1024, 0, 4, 0, 4
            ))
            // Outbound: payload ByteBuf -> [length:4 bytes][payload]
            .addLast(new LengthFieldPrepender(4));
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        Channel listener = null;
        Channel client = null;
        CountDownLatch replyReceived = new CountDownLatch(1);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installFraming(ch);
                        ch.pipeline().addLast(new RetainedEchoHandler());
                    }
                });

            // OS chọn một cổng local còn trống.
            listener = server.bind("127.0.0.1", 0).sync().channel();
            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installFraming(ch);
                        ch.pipeline().addLast(
                            new ClientReplyHandler(replyReceived)
                        );
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            ByteBuf payload = client.alloc().buffer();
            payload.writeCharSequence("hello netty", CharsetUtil.UTF_8);

            // Ownership của payload chuyển sang outbound pipeline.
            client.writeAndFlush(payload)
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

            // Chờ trong main của demo, không chờ trong EventLoop.
            if (!replyReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("No echo reply in time");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class RetainedEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf inbound) {
            System.out.printf(
                "Server inbound: readable=%d refCnt=%d%n",
                inbound.readableBytes(), inbound.refCnt()
            );

            // Handler sẽ auto-release inbound khi callback kết thúc.
            // Echo cần reference riêng đi qua outbound pipeline.
            ByteBuf outbound = inbound.retainedDuplicate();

            ctx.writeAndFlush(outbound)
                .addListener((ChannelFutureListener) written -> {
                    if (!written.isSuccess()) {
                        System.err.println(
                            "Echo write failed: " + written.cause()
                        );
                        written.channel().close();
                    }
                });

            // Không outbound.release() hay inbound.release() ở đây.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Server child error: " + error);
            ctx.close();
        }
    }

    private static final class ClientReplyHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        private final CountDownLatch received;

        ClientReplyHandler(CountDownLatch received) {
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf reply) {
            System.out.println(
                "Client got: " + reply.toString(CharsetUtil.UTF_8)
            );
            received.countDown();
            // reply được auto-release sau callback.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Client error: " + error);
            ctx.close();
        }
    }
}
```

Đầu ra minh họa:

```text
Server inbound: readable=11 refCnt=1
Client got: hello netty
```

Con số `refCnt=1` trong log chỉ là **ví dụ thường gặp** với inbound message mới; không nên dùng assertion cố định đó cho mọi derived buffer/allocator. Điều quan trọng là:

1. Inbound ByteBuf được decoder phát xuống handler với ownership hợp lệ.
2. `SimpleChannelInboundHandler<ByteBuf>` sẽ auto-release inbound khi `channelRead0` kết thúc.
3. `inbound.retainedDuplicate()` tạo quyền sở hữu giữ lại cho outbound echo.
4. `ctx.writeAndFlush(outbound)` bàn giao quyền sở hữu outbound cho pipeline.
5. `LengthFieldPrepender` mã hóa frame outbound, không thay đổi yêu cầu dọn quyền sở hữu của một message đã bàn giao.
6. Client chỉ xử lý dữ liệu **trong callback**, không giữ `reply` sau khi auto-release.
7. `sync()`/`CountDownLatch.await(...)` chỉ dùng ở thread `main` phục vụ demo, không chặn EventLoop.
8. Trong sản phẩm cần xử lý thêm TLS, timeout, authentication, quota và chính sách client chậm/backpressure.

**Không sửa bài demo** bằng cách gọi thêm `release()` trong write listener khi lỗi. Nếu muốn có bản sao độc lập về nội dung thay vì view chia sẻ, dùng `inbound.copy()` và chuyển bản copy đó cho outbound, với ownership rõ ràng.

## 15. Test đơn giản: release tới 0 và không dùng sau release

Một phép kiểm tra căn bản mà không cần socket:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class RefCntBasicsCheck {
    private RefCntBasicsCheck() {}

    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(4);
        buf.writeInt(42);

        if (buf.refCnt() != 1) {
            throw new AssertionError("Expected initial refCnt=1");
        }

        buf.retain();
        if (buf.refCnt() != 2) {
            throw new AssertionError("Expected refCnt=2");
        }

        boolean first = buf.release();
        if (first || buf.refCnt() != 1 || buf.getInt(0) != 42) {
            throw new AssertionError("First release was incorrect");
        }

        boolean second = buf.release();
        if (!second || buf.refCnt() != 0) {
            throw new AssertionError("Final release was incorrect");
        }

        // Không thử dùng buf để ghi request nữa.
    }
}
```

Test này không gọi `release()` lần ba vì hành vi đúng **không đòi hỏi tạo exception có chủ đích**; nếu muốn kiểm tra lỗi double release trong test chuyên dụng, bắt `IllegalReferenceCountException` rõ ràng và không tiếp tục dùng buffer. Đừng mang bài test tạo lỗi vào đường request sản phẩm.

## 16. EmbeddedChannel: kiểm tra autoRelease

`EmbeddedChannel` giúp chạy pipeline trong bộ nhớ và kiểm tra refCnt/handler behavior. Ví dụ dưới đây dùng handler tiêu thụ inbound ByteBuf mà không forward:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;

import java.util.concurrent.atomic.AtomicInteger;

public final class AutoReleaseEmbeddedCheck {
    private AutoReleaseEmbeddedCheck() {}

    public static void main(String[] args) {
        AtomicInteger processed = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(ChannelHandlerContext ctx,
                                            ByteBuf msg) {
                    if ("PING".equals(msg.toString(CharsetUtil.UTF_8))) {
                        processed.incrementAndGet();
                    }
                    // Mặc định framework auto-release msg.
                }
            }
        );

        ByteBuf inbound = Unpooled.copiedBuffer(
            "PING", CharsetUtil.UTF_8
        );

        try {
            // Chuyển ownership cho EmbeddedChannel/pipeline.
            channel.writeInbound(inbound);
            channel.runPendingTasks();

            if (processed.get() != 1 || inbound.refCnt() != 0) {
                throw new AssertionError(
                    "Expected one processed inbound and final release"
                );
            }
        } finally {
            channel.finishAndReleaseAll();
            // Không inbound.release(): ownership đã bàn giao.
        }
    }
}
```

Với root buffer mới tạo không retain thêm, sau khi `SimpleChannelInboundHandler` tiêu thụ, `refCnt` trở về 0. Đây là **unit test cho pipeline và ownership**, không chứng minh TCP accept/transport thực tế hoặc direct-memory leak không bao giờ xảy ra.

### Test khi handler forward có retained ownership

Một biến thể tốt: `SimpleChannelInboundHandler<ByteBuf>` tạo `retainedDuplicate()` rồi `ctx.writeAndFlush(...)`. Lấy outbound từ `EmbeddedChannel.readOutbound()`, kiểm tra nội dung, **release outbound trong `finally`**. Chính test lúc này là owner của outbound message đọc ra.

Nếu không gọi `readOutbound()`, `EmbeddedChannel.finishAndReleaseAll()` có thể dọn inbound/outbound queue còn tồn. Điều đó không thay thế trách nhiệm release message **đã được lấy ra** và được test giữ.

## 17. Async tasks, cancellation và rò bộ nhớ ẩn

Một tình huống thực tế:

```text
EventLoop nhận ByteBuf
  -> retain() vì worker cần xử lý
  -> enqueue worker task
  -> client disconnect
  -> application hủy request
  -> task vẫn nằm trong queue hoặc bị loại bỏ
  -> ai release reference đã retain?
```

Nếu không ai chịu trách nhiệm, refCnt vẫn lớn hơn 0 và dữ liệu có thể tồn tại lâu sau disconnect. Vì vậy mỗi tác vụ giữ ByteBuf cần có vòng đời rõ ràng:

| Tình huống | Quyền sở hữu retained buffer |
|---|---|
| Submit thành công, task chạy hết | Task release trong `finally` |
| Submit bị reject | Caller release retained buffer ngay |
| Task ném exception | Task release trong `finally` |
| Task bị cancel trước khi chạy | Chủ sở hữu queue/task phải release qua cơ chế hủy |
| Queue bị clear hoặc `shutdownNow()` loại task chờ | Component quản lý executor phải cleanup những task chưa chạy |
| Channel đóng trước khi task hoàn tất | Task không ghi lại vào Channel cũ; vẫn phải release reference |
| Retry ở Channel mới | Không tự dùng lại ByteBuf đã bàn giao ở attempt trước nếu không có ownership thích hợp |

**Một queue worker có giới hạn** vẫn có thể chứa các reference lớn. Cần quota **theo số task lẫn byte**, deadline/cancellation và giới hạn kết quả chưa gửi. Không dùng `Thread.sleep` hoặc `Future.sync()` trong EventLoop để chờ worker.

### Một lựa chọn an toàn cho cross-thread

Nếu dữ liệu nhỏ, copy sang `byte[]` hoặc DTO immutable rồi chuyển qua executor:

```java
byte[] snapshot = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), snapshot);

workerPool.execute(() -> {
    // Không giữ nguyên ByteBuf inbound.
    process(snapshot);
});
```

`workerPool` và `process` là thành phần do ứng dụng định nghĩa. Cách này không cần retain/release inbound thêm nhưng **vẫn cần quản lý quota byte[]** và lỗi khi pool từ chối task.

## 18. ByteBufHolder và DatagramPacket: không release cả wrapper lẫn content

Một số message Netty là **`ByteBufHolder`**: nó chứa `ByteBuf content()` và thực hiện `ReferenceCounted` để quản lý vòng đời của nội dung. Ví dụ: `DatagramPacket` ở UDP, một số HTTP message như `FullHttpRequest`, `FullHttpResponse`.

Ví dụ handler UDP:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx,
                            DatagramPacket packet) {
    int size = packet.content().readableBytes();
    System.out.println("UDP bytes=" + size);

    // Tạo view giữ reference cho outbound reply.
    ByteBuf echo = packet.content().retainedDuplicate();

    ctx.writeAndFlush(new DatagramPacket(echo, packet.sender()))
        .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

    // SimpleChannelInboundHandler<DatagramPacket> tự release packet.
    // KHÔNG packet.release() hoặc packet.content().release() ở đây.
}
```

Đoạn này nằm trong `SimpleChannelInboundHandler<DatagramPacket>`; cần import `DatagramPacket`, `ByteBuf` và `ChannelFutureListener`. `packet.sender()` là remote endpoint của **gói UDP vừa nhận**, không phải mặc định `channel.remoteAddress()`.

Lưu ý:

- `packet.release()` release ownership của holder/content theo hợp đồng; không gọi thêm `packet.content().release()` nếu không có một retained owner tách biệt.
- Khi outbound đã nhận `new DatagramPacket(echo, recipient)`, ownership của holder và content được chuyển sang pipeline.
- UDP giữ ranh giới datagram nhưng không đảm bảo giao hàng, thứ tự hoặc xác thực peer. Reference counting đúng không giải quyết các bài toán protocol đó.
- Khi dùng `FullHttpRequest`, không giữ riêng `request.content()` sau callback nếu request sẽ bị auto-release; muốn giữ phải copy/retain và tuân thủ ownership.

**Quy tắc với holder:** hãy xác định ownership ở **cấp message đang chuyển qua pipeline**. Thêm release trên nội dung con khi đã release holder mà không có extra reference sẽ tạo double release.

## 19. Reference counting trong pipeline TLS

`SslHandler` xử lý TLS records và chuyển dữ liệu mã hóa/giải mã qua pipeline. Nó có trạng thái và buffer riêng theo connection. Người viết handler nghiệp vụ vẫn phải tuân theo `ByteBuf` ownership **trên những message mà handler nhận và phát**.

Ví dụ kiến trúc:

```text
Inbound:
socket -> SslHandler -> frame decoder -> business handler

Outbound:
business handler -> frame encoder -> SslHandler -> socket
```

- TCP `channelActive` không tự chứng minh TLS handshake thành công; theo dõi `handshakeFuture()`/sự kiện tương ứng.
- `SslHandler` mới nên được tạo cho **mỗi Channel**; không chia sẻ một instance có state TLS giữa các kết nối.
- Nếu business handler giữ plaintext `ByteBuf` cho async task, vẫn phải copy/retain và release đúng, dù `SslHandler` đã giải mã.
- TLS có thêm buffer và overhead; một chương trình không leak ở mức một ByteBuf cũng có thể tiêu thụ nhiều memory nếu pending writes, handshake và application queues không được giới hạn.
- Không dùng `retain()` để cố gắng “giữ” một kết nối TLS sống sau khi Channel đã đóng. Lifetime của bytes và lifetime của Channel/protocol khác nhau.

## 20. Leak detection và cách điều tra

Netty có `ResourceLeakDetector` để giúp tìm các đối tượng `ByteBuf` bị bỏ quên không release. Mức phát hiện leak có thể cấu hình qua property hoặc API tùy phiên bản Netty.

Ví dụ trong quá trình phát triển/test (một phương án cấu hình):

```text
-Dio.netty.leakDetection.level=advanced
```

Hoặc trong mã khởi động kiểm thử:

```java
ResourceLeakDetector.setLevel(
    ResourceLeakDetector.Level.ADVANCED
);
```

`ResourceLeakDetector` cần import `io.netty.util.ResourceLeakDetector`. Mức `PARANOID` có thể tăng khả năng quan sát khi debug tập trung nhưng gây overhead đáng kể; tránh mặc định bật chế độ nặng trong mọi môi trường production mà chưa đánh giá chi phí.

### Leak detector phát hiện gì và không phát hiện gì?

- Nó giúp quan sát **leak nghi do không release**, có thể kèm stack/access records khi sampling và cấu hình phù hợp.
- Nó không chứng minh code không có leak nếu test chạy một lần mà không có cảnh báo; việc phát hiện phụ thuộc lifecycle/GC/sampling.
- Nó không tự chứng minh không có double release hoặc race. Lỗi use-after-release thường lộ qua `IllegalReferenceCountException` hoặc test/chẩn đoán khác.
- Nó không tự tính mọi byte trong queue ứng dụng hoặc bảo đảm tổng memory bounded; buffer vẫn có refCnt > 0 hợp lệ nhưng bị giữ quá lâu có thể làm tăng memory.
- Khi `ByteBuf` được cấp phát từ allocator của Netty, reference counting/lifetime cần được kiểm soát ngay cả khi leak detector không báo.

### Dùng touch để bổ sung dấu vết ownership

`ReferenceCounted.touch(hint)` và `ReferenceCountUtil.touch(msg, hint)` có thể hỗ trợ ghi lại nơi chuyển quyền sở hữu:

```java
ByteBuf retained = inbound.retainedDuplicate();
retained.touch("handoff to async parser");

// ... chuyển ownership tới worker ...
// Worker sau khi xử lý:
retained.release();
```

`touch` không thay đổi `refCnt`; đó là hint phục vụ chẩn đoán khi leak tracking được cấu hình. Tránh đưa mật khẩu/token hoặc payload nhạy cảm vào hint/log.

### Một checklist điều tra leak thực tế

1. Tìm đúng thời điểm buffer được **allocate** và xác định owner ban đầu.
2. Lần theo các chỗ `retain`, `retainedSlice`, `retainedDuplicate`, `copy` và nơi đưa vào queue/task.
3. Phân loại mỗi nhánh xử lý: success, failure, timeout, cancel, reconnect, close, rejected task, shutdown.
4. Xác định chỗ **transfer ownership** qua `fireChannelRead`, `out.add`, `writeAndFlush`, `EmbeddedChannel.readInbound/readOutbound`.
5. Đếm mỗi ownership được tạo và điểm release tương ứng; không đếm số Java references.
6. Dùng leak detector, unit test, integration test và metrics memory/direct memory để thu hẹp vấn đề.
7. Kiểm tra không còn task/queue giữ buffer khi Channel đã đóng hoặc component shutdown.
8. Sau khi sửa, kiểm thử tải kéo dài và các tình huống lỗi không chỉ đường thành công.

## 21. RefCnt, pooling và tác động của backpressure

Không phải mọi lỗi memory đều do `release()` bị quên:

```text
Producer -> application queue -> handler -> Netty outbound -> OS socket
               |                  |              |
             retained          encoded         pending
             buffers           buffers         bytes
```

Nếu client đọc chậm, pending outbound có thể tích tụ. Nếu producer vẫn tạo ByteBuf mới và queue của ứng dụng giữ quyền sở hữu các buffer đó, refCnt của từng buffer có thể hoàn toàn đúng mà tổng số buffer vẫn tăng.

Các tín hiệu/giới hạn cần dùng:

- `channel.isWritable()` và `channelWritabilityChanged(...)`: cho biết Netty muốn producer điều tiết outbound.
- `WRITE_BUFFER_WATER_MARK`: ngưỡng low/high cho pending outbound được Netty quản lý; **không phải trần memory cứng**.
- Quota message/byte đang chờ ở **application queue**, **worker queue**, **response reorder buffer**.
- Timeout/idempotent cleanup của pending requests khi connection đứt.
- Thống kê heap/direct memory/allocator và throughput, thay vì chỉ nhìn `refCnt()` của một buffer.

**Đừng nhầm `ByteBuf.isWritable()` với `Channel.isWritable()`.** `ByteBuf.isWritable()` nói buffer hiện tại còn chỗ từ writerIndex đến capacity; `Channel.isWritable()` nói về khả năng tiếp nhận outbound pending của Channel. Tăng `ByteBuf.capacity()` không giúp mạng truyền nhanh hơn khi client chậm.

## 22. Thread safety: refCnt đúng vẫn có thể ghi sai dữ liệu

Ví dụ hai thread giữ một shared `ByteBuf` có reference count hợp lệ, nhưng cùng sửa `writerIndex` hoặc cùng ghi vào backing bytes. Đây là vấn đề **đồng thời**, không phải vòng đời.

```java
ByteBuf shared = /* Một buffer có owner hợp lệ */;

// Không làm như sau nếu thiếu synchronization/ownership:
threadA.execute(() -> shared.writeByte(1));
threadB.execute(() -> shared.writeByte(2));
```

Hai tác vụ có thể race trên writerIndex, nội dung và thứ tự. Giải pháp:

1. Tạo snapshot/copy độc lập cho từng task nếu phù hợp.
2. Chỉ một `EventLoop`/handler executor sở hữu object mutable, thread khác gửi command immutable về owner.
3. Nếu phải chia sẻ, dùng chiến lược đồng bộ và API phù hợp; tránh khóa/chờ kéo dài trên EventLoop.
4. Với retained view, phân biệt **independent indices** với **shared backing bytes**.
5. Khi async completion đến sau `channelInactive`, kiểm tra Channel còn active, generation/request ID và release buffer dù response không được dùng.

**Reference counting chỉ bảo vệ lifetime theo hợp đồng, không bảo vệ thứ tự đọc/ghi hoặc trạng thái nghiệp vụ.**

## 23. Anti-pattern phổ biến

| Anti-pattern | Nguyên nhân/hậu quả | Cách sửa |
|---|---|---|
| `ByteBuf b = a` rồi tưởng refCnt tăng | Gán biến Java không retain | Chỉ retain khi thêm owner thật sự |
| `release()` ngay sau `writeAndFlush(buf)` | Có thể double release/buffer không hợp lệ | Transfer ownership cho outbound |
| `SimpleChannelInboundHandler` tự `release` input | Framework còn auto-release | Để framework release phần inbound |
| `ChannelInboundHandlerAdapter` tiêu thụ mà không release | Rò reference | Release trong `finally` nếu không forward |
| `ctx.fireChannelRead(msg)` từ Simple handler auto-release | Downstream có thể nhận dữ liệu hết hiệu lực | `retain` cho downstream hoặc dùng adapter với transfer |
| Dùng `readSlice` sau khi parent release | View không giữ lifetime | `readRetainedSlice` hoặc `copy` |
| `retainedDuplicate()` rồi không release | Reference mới bị leak | Xác định owner và release |
| `retain()` để “sửa” `IllegalReferenceCountException` nhưng không rõ owner | Che lỗi ownership gốc | Truy nguyên release/transfer |
| Gọi `release` nhiều lần tới khi refCnt=0 | Có thể giải phóng quyền của owner khác | Chỉ release quyền mình sở hữu |
| Dùng `safeRelease` để giấu double release | Bug không được giải quyết | Sửa ownership path |
| Giữ ByteBuf trong executor queue vô hạn | Memory tăng dù mỗi refCnt hợp lệ | Bounded queue và cancel/release |
| `shutdownNow` mà bỏ các task còn giữ ByteBuf | Task không chạy `finally` | Cleanup các task bị loại |
| Copy sang buffer mới rồi quên release copy | Buffer mới có ownership riêng | Release copy khi dùng xong |
| Release cả `DatagramPacket` và `packet.content()` | Có thể double release cùng data | Quản lý ở cấp holder hoặc explicit extra owner |
| Worker và EventLoop cùng sửa ByteBuf | Race dù reference count đúng | Immutable snapshot hoặc ownership confinement |
| Log payload/buffer sau release | Use-after-release; có thể lộ dữ liệu | Log metadata trước release, kiểm soát PII |
| Thử release trong mọi callback lỗi bất kể message có còn owner | Double release/che đường đi | Theo dõi transfer và state terminal |
| Dùng write future success làm bằng chứng peer đã xử lý | Nhầm I/O với ACK nghiệp vụ | Dùng response/request ID riêng |
| Coi `clear()` là giải phóng/xóa nội dung buffer | Reset indices, không release và không zero-fill | Dùng release cho lifetime, scrubbing theo security policy |
| Bỏ qua đọc frame một phần trong TCP | Decoder có thể giữ cumulation lâu hoặc phát output sai | Length cap, idle timeout và ownership đúng |

## 24. Bài tập thực hành

### Bài A — Vẽ đồ thị quyền sở hữu

Một handler nhận `ByteBuf` được auto-release sau callback. Handler muốn vừa lưu payload trong một task bất đồng bộ vừa gửi echo về peer. Hãy mô tả số quyền sở hữu cần thiết và ai release:

- Inbound message của handler.
- Reference được giữ cho worker task hoặc snapshot đã copy.
- Reference được bàn giao cho outbound pipeline.

Giải thích tại sao chỉ một lần `retain()` có thể không đủ nếu **hai owner độc lập** cần dùng sau callback, và khi nào copy giúp tránh data race.

### Bài B — Tìm double release

Cho code:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    ctx.writeAndFlush(buf);
    buf.release();
}
```

Trong `SimpleChannelInboundHandler<ByteBuf>` mặc định, hãy chỉ ra những chỗ release sai và viết lại bằng `retainedDuplicate()`/`copy()`, hoặc chọn handler adapter có transfer ownership rõ ràng.

### Bài C — Handoff sang executor

Viết hai cách cho phép worker xử lý payload sau callback:

1. `byte[]` snapshot, không giữ inbound reference.
2. `retainedDuplicate()`, worker `release()` trong `finally`.

Kiểm thử pool từ chối task, task ném lỗi, task bị hủy trước khi chạy và Channel đóng. Cách nào cần cleanup đặc biệt khi `shutdownNow` loại Runnable đang chờ?

### Bài D — Fragmented frame

Dùng `EmbeddedChannel` với `LengthFrameDecoder`, lần lượt gửi 2 byte header, 2 byte còn lại, một phần payload, phần còn lại. Chỉ phát output khi frame đã đủ. Kiểm tra refCnt của output rồi release ở test khi lấy ra, không release cumulation do decoder sở hữu.

### Bài E — HTTP/UDP holder

Thực hành với `DatagramPacket` hoặc `FullHttpRequest`. Phân biệt release holder với release content; tạo một retained copy/view để sử dụng sau callback. Giải thích vì sao không được release wrapper và content hai lần khi không có extra ownership.

### Bài F — Debug memory khi client đọc chậm

Tạo một producer có giới hạn phát nhiều message lớn tới client TCP đọc chậm. Theo dõi `channel.isWritable()`, pending outbound, queue depth, allocator memory và refCnt mẫu. Chứng minh memory có thể tăng do **buffer được giữ hợp lệ quá lâu**, không nhất thiết là leak theo nghĩa thiếu release.

### Bài G — Kiểm thử handler echo

Chạy `ReferenceCountedEchoDemo`, sau đó dùng `EmbeddedChannel` với `RetainedEchoHandler` tương đương. Lấy outbound `ByteBuf`, kiểm tra payload rồi release nó trong `finally`. Đảm bảo input được auto-release nhưng outbound vẫn hợp lệ cho đến lúc test xử lý xong.

### Câu hỏi nhanh và đáp án

1. **`refCnt()==2` có nghĩa hai Java threads đang đọc?** Không; nó là counter theo hợp đồng ownership.
2. **`retain()` có copy bytes không?** Không.
3. **`release() == true` có phải peer đã nhận dữ liệu?** Không; nó cho biết object được deallocate sau release cuối.
4. **`SimpleChannelInboundHandler<ByteBuf>` có tự release không?** Mặc định có đối với message nó nhận và xử lý.
5. **`ChannelInboundHandlerAdapter` có tự release message mình tiêu thụ không?** Không; phải transfer hoặc release.
6. **`readSlice()` có tự retain không?** Không; cần `readRetainedSlice` nếu cần ownership sống độc lập.
7. **`retainedDuplicate()` cho snapshot bytes độc lập không?** Không nhất thiết; backing storage có thể chia sẻ.
8. **`copy()` có cần release không?** Có, nếu tạo một `ByteBuf` mới có reference-counted ownership.
9. **Tại sao không release sau `writeAndFlush`?** Quyền sở hữu đã bàn giao cho outbound pipeline.
10. **`refCnt()>0` có đảm bảo không leak?** Không; tài nguyên có thể bị giữ quá lâu hoặc reference không bao giờ được trả.
11. **Nếu task worker bị reject thì ai release retained buffer?** Caller vẫn sở hữu phần retain và phải release.
12. **Nếu task bị hủy trước khi chạy, `finally` trong task có thực thi không?** Không; cần cleanup ở cơ chế hủy/queue.
13. **`ResourceLeakDetector` không báo thì chắc chắn không leak?** Không; còn phụ thuộc cấu hình, sampling, lifecycle và đường test.
14. **RefCnt đúng có làm ByteBuf thread-safe không?** Không.
15. **Release holder rồi release content có đúng không?** Không nếu không có extra reference độc lập.
16. **Retained buffer có thể dùng khi Channel đã đóng?** Chỉ trong giới hạn ownership và lifetime hợp lệ; không được suy rằng có thể ghi tiếp lên Channel đã đóng.
17. **TCP có bảo đảm mỗi `channelRead` là một message hoàn chỉnh?** Không; cần framing decoder.
18. **`touch(hint)` có tăng refCnt không?** Không; nó phục vụ chẩn đoán.
19. **Khi `ByteBuf` được clear, refCnt có về 0 không?** Không, `clear` chỉ reset indices.
20. **Nên làm gì khi không rõ ai release?** Truy dấu allocate/retain/transfer/consume/close và viết ownership contract rõ.

## 25. Checklist review quản lý tham chiếu

Trước khi đưa handler hoặc codec vào production, kiểm tra:

- [ ] Với mỗi buffer cấp phát/copy, có owner ban đầu xác định.
- [ ] Mọi retain đều có chủ sở hữu mới và đường release tương ứng.
- [ ] Handler chọn rõ **consume**, **forward** hay **share**; không pha trộn vô tình.
- [ ] `SimpleChannelInboundHandler` auto-release và manual release không chồng lên nhau.
- [ ] `ChannelInboundHandlerAdapter` tiêu thụ/forward đúng và dọn các nhánh lỗi.
- [ ] Buffer đưa qua outbound pipeline không bị release lại bởi caller.
- [ ] Slice/duplicate sống sau callback chỉ khi có lifetime/retained ownership hợp lệ.
- [ ] ByteBufHolder được release ở đúng cấp, không double release content.
- [ ] Cross-thread không dùng buffer sau release, không sửa backing data/indices đồng thời thiếu kiểm soát.
- [ ] Worker pool có queue hữu hạn, cơ chế reject/cancel/shutdown giải phóng retained buffer.
- [ ] Decoder xử lý partial frame, giới hạn length, không release cumulation do Netty sở hữu.
- [ ] Khi Channel đóng, dọn pending requests, timers, application queues và buffer còn sở hữu.
- [ ] Leak detector bật phù hợp trong test và các trường hợp lỗi; không coi im lặng là bằng chứng không leak.
- [ ] Backpressure điều tiết producer và pending bytes, không dựa chỉ vào refCnt.
- [ ] Có test `EmbeddedChannel` cho thành công, exception, timeout, cancel, close, retain/transfer và ownership của outbound message.

## 26. Tổng kết

**`refCnt()` mô tả reference count, `retain()` tạo thêm một quyền sở hữu, `release()` trả lại quyền sở hữu đó.** Khi số tham chiếu về 0, buffer không còn hợp lệ để sử dụng; khi còn lớn hơn 0, việc truy cập vẫn phải tuân theo **đúng owner, đúng executor và đúng nội dung dữ liệu**.

Trong Netty, cách viết code dễ bảo trì nhất là **tuyên bố hợp đồng ownership ngay tại ranh giới pipeline**: handler tiêu thụ và release; handler forward thì bàn giao ownership; handler cần giữ thêm thì retain/copy; worker task release mọi reference được giao ngay cả khi lỗi hoặc hủy. Kết hợp reference counting với `ChannelFuture`, `ByteToMessageDecoder`, `EmbeddedChannel`, TLS, backpressure và cơ chế tránh blocking `EventLoop` sẽ giúp client/server bất đồng bộ không làm thất thoát bộ nhớ, không đọc dữ liệu đã được tái sử dụng và không gửi message sai do vòng đời buffer bị hiểu nhầm.
