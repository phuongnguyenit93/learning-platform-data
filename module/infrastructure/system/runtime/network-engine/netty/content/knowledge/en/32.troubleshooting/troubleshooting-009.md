# IllegalReferenceCountException và quyền sở hữu buffer sai

Trong Netty, `ByteBuf` thường được quản lý bằng reference counting. Mỗi buffer bắt đầu với một số tham chiếu dương; khi số tham chiếu giảm về 0, Netty giải phóng tài nguyên nền và buffer không còn được phép truy cập. `IllegalReferenceCountException` xuất hiện khi mã ứng dụng sử dụng buffer sau thời điểm đó, tăng tham chiếu trên buffer đã giải phóng, hoặc giảm số tham chiếu nhiều hơn số quyền sở hữu đang có.

Lỗi này thường nằm ở ranh giới giữa các handler trong `ChannelPipeline`, giữa xử lý đồng bộ và bất đồng bộ, hoặc trong nhánh lỗi của một thao tác encode/decode. Để sửa đúng, cần xác định handler nào đang sở hữu từng tham chiếu và thời điểm quyền sở hữu được chuyển giao. Đây là kỹ năng quan trọng khi xây dựng client/server bất đồng bộ với Netty, nơi dữ liệu đi qua nhiều handler trước khi được xử lý hoặc ghi ra transport.

## 1. Nhận diện lỗi qua thông báo và vị trí phát sinh

Một số dạng thông báo thường gặp:

| Dấu hiệu | Nguyên nhân có khả năng cao |
|---|---|
| `refCnt: 0, decrement: 1` | Gọi `release()` trên buffer đã được giải phóng. |
| `refCnt: 0, increment: 1` | Gọi `retain()` sau khi tham chiếu cuối cùng đã được giải phóng. |
| `refCnt: 1, decrement: 2` | Giảm nhiều tham chiếu hơn số tham chiếu hiện có, thường do giải phóng trùng hoặc dùng `release(int)` sai. |
| Lỗi tại `readByte()`, `getBytes()`, `writeBytes()` hoặc thao tác truy cập khác | Buffer đã hết vòng đời trước khi đoạn mã truy cập chạy. |
| Lỗi chỉ xuất hiện dưới tải hoặc khi đóng kết nối | Có thể tồn tại nhánh cạnh tranh giữa callback, tác vụ nền, timeout hoặc đóng channel. |

Thông báo cụ thể phụ thuộc thao tác và phiên bản Netty. Hãy đọc stack trace để tìm **lệnh đầu tiên trong mã ứng dụng** gây lỗi, sau đó lần ngược đường đi của message qua pipeline. Dòng ném lỗi thường chỉ là nơi phát hiện quyền sở hữu sai; handler làm mất cân bằng tham chiếu có thể nằm trước đó.

Phân biệt hai nhóm sự cố:

- **Giải phóng quá sớm hoặc quá nhiều**: một handler release message rồi vẫn chuyển tiếp nó; hai nhánh cùng nghĩ mình sở hữu cùng một tham chiếu; hoặc một callback giải phóng lần nữa sau khi handler khác đã làm việc đó.
- **Giải phóng quá muộn hoặc bị bỏ sót**: handler giữ buffer trong hàng đợi, field hoặc callback nhưng không giữ thêm tham chiếu; message bị loại bỏ mà không release; hoặc tác vụ nền kết thúc mà quên giải phóng buffer đã retain.

## 2. Mô hình quyền sở hữu của ByteBuf

Reference counting cần được hiểu như một sổ theo dõi quyền sở hữu. Khi một đoạn mã nhận được một tham chiếu, đoạn mã đó phải thực hiện đúng một trong các lựa chọn: chuyển quyền sở hữu cho thành phần tiếp theo, giải phóng tham chiếu khi hoàn tất, hoặc tạo thêm một tham chiếu bằng `retain()` rồi chịu trách nhiệm giải phóng phần tham chiếu mới.

### 2.1. Ý nghĩa của retain và release

Giả sử một buffer mới được cấp phát:

```java
ByteBuf buffer = ctx.alloc().buffer();
```

Ban đầu, `buffer.refCnt()` thường bằng 1. Gọi `retain()` làm số tham chiếu tăng thêm một:

```java
buffer.retain(); // refCnt: 1 -> 2
```

Mỗi lần retain thành công tạo thêm một nghĩa vụ release tương ứng. Khi một tham chiếu được giải phóng:

```java
buffer.release(); // refCnt: 2 -> 1
buffer.release(); // refCnt: 1 -> 0, tài nguyên được giải phóng
```

Khi ref count về 0, không được tiếp tục đọc, ghi, retain hoặc release buffer đó. `release()` trả về `true` khi lần gọi đó đưa số tham chiếu về 0; giá trị này hữu ích trong chẩn đoán nhưng không thay thế việc quản lý quyền sở hữu rõ ràng.

`retain()` không sao chép dữ liệu. Nó chỉ tăng số tham chiếu của cùng tài nguyên. Nếu cần một vùng nhớ độc lập, hãy dùng thao tác sao chép như `copy()`. Nếu cần một view có chỉ số đọc/ghi riêng nhưng dùng chung vùng nhớ, có thể dùng `duplicate()`; view này vẫn chia sẻ vòng đời tham chiếu với buffer gốc.

### 2.2. Quyền sở hữu khi đi qua ChannelPipeline

Đối với inbound message, handler nhận message phải quyết định rõ ràng:

| Hành động | Trách nhiệm của handler hiện tại |
|---|---|
| Gọi `ctx.fireChannelRead(msg)` | Chuyển message và quyền sở hữu cho handler tiếp theo; không release message sau khi chuyển. |
| Xử lý xong và loại bỏ message | Release đúng một lần cho tham chiếu handler đang sở hữu. |
| Giữ message để xử lý sau | Retain hoặc tạo retained view trước khi callback hiện tại kết thúc; release tham chiếu đã giữ khi hoàn tất. |
| Tạo message mới để chuyển tiếp | Quản lý buffer mới cho đến khi chuyển nó cho pipeline; sau khi chuyển, pipeline chịu trách nhiệm. |

Một lỗi phổ biến là vừa chuyển tiếp vừa release trong `finally`:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        inspect(msg);
        ctx.fireChannelRead(msg);
    } finally {
        ReferenceCountUtil.release(msg); // Sai: downstream nhận buffer đã release
    }
}
```

Khi đã gọi `fireChannelRead(msg)`, handler hiện tại đã chuyển quyền sở hữu. Cần tách rõ hai nhánh:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) throws Exception {
    if (shouldForward(msg)) {
        try {
            inspect(msg);
        } catch (Exception | Error e) {
            ReferenceCountUtil.release(msg);
            throw e;
        }
        ctx.fireChannelRead(msg); // Chuyển quyền sở hữu
        return;
    }

    try {
        consume(msg);
    } finally {
        ReferenceCountUtil.release(msg); // Handler này tiêu thụ message
    }
}
```

Nếu `inspect()` có thể ném exception trước khi chuyển tiếp, cần quyết định ai chịu trách nhiệm giải phóng trong nhánh lỗi. Có thể đặt phần xử lý trước khi chuyển tiếp trong cấu trúc try/catch/finally có cờ trạng thái, hoặc chia thành các nhánh tiêu thụ và chuyển tiếp riêng. Tránh một `finally` luôn release bất kể message đã được chuyển hay chưa.

Với outbound message, lời gọi `ctx.write(msg)` hoặc `ctx.writeAndFlush(msg)` chuyển quyền sở hữu message cho outbound pipeline. Caller không release message sau khi đã chuyển. Nếu một outbound handler chặn message và không chuyển tiếp, handler đó phải release message hoặc chuyển nó cho một nơi khác có trách nhiệm quản lý.

## 3. Hai kiểu inbound handler và quy tắc giải phóng

### 3.1. SimpleChannelInboundHandler tự động release

`SimpleChannelInboundHandler<T>` mặc định bật `autoRelease`. Sau khi `channelRead0()` kết thúc, Netty tự release message phù hợp với kiểu `T`. Vì vậy, trong callback này có thể đọc và xử lý message trực tiếp, nhưng không được giữ message để dùng sau khi callback kết thúc nếu chưa retain.

Ví dụ handler chỉ kiểm tra dữ liệu rồi tiêu thụ message:

```java
final class InspectHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        inspectHeader(msg);
        // Netty tự release msg khi channelRead0 kết thúc.
    }
}
```

Nếu muốn chuyển tiếp chính message đó, cần tăng ref count trước khi chuyển:

```java
final class ForwardingHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        inspectHeader(msg);
        ctx.fireChannelRead(msg.retain());
    }
}
```

Handler hiện tại sẽ tự release tham chiếu của nó khi callback kết thúc; tham chiếu được retain tiếp tục thuộc về handler downstream. Không gọi thêm `msg.release()` trong ví dụ này, vì như vậy sẽ làm mất tham chiếu đã chuyển.

Nếu handler được tạo với `autoRelease = false`, trách nhiệm release quay lại mã ứng dụng. Khi đó phải quản lý message như với `ChannelInboundHandlerAdapter`, và cần ghi rõ quy tắc này trong code review.

### 3.2. ChannelInboundHandlerAdapter yêu cầu quản lý thủ công

`ChannelInboundHandlerAdapter` không tự động release inbound message. Handler phải chuyển tiếp hoặc release:

```java
final class ConsumingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            ctx.fireChannelRead(msg);
            return;
        }

        try {
            consume((ByteBuf) msg);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

`ReferenceCountUtil.release(Object)` hữu ích khi kiểu message có thể là `ByteBuf`, `ByteBufHolder` hoặc một đối tượng reference-counted khác. Nếu message được chuyển tiếp, không gọi release trong nhánh đó.

Không nên thêm release một cách máy móc vào mọi `catch` hoặc `finally`. Hãy xác định handler có đang sở hữu tham chiếu tại thời điểm đó hay không. Nếu upstream đã chuyển quyền sở hữu cho handler hiện tại thì handler cần hoàn tất trách nhiệm của mình; nếu handler đã chuyển message downstream thì downstream chịu trách nhiệm.

## 4. Buffer dẫn xuất: slice, duplicate và copy

Một nguồn lỗi khó phát hiện là nhầm lẫn giữa view và bản sao. Nhiều thao tác tạo một `ByteBuf` mới về mặt đối tượng nhưng không tạo vòng đời tham chiếu độc lập.

| Thao tác | Vùng nhớ | Reference count |
|---|---|---|
| `slice()`, `readSlice()` | Chia sẻ với buffer gốc | Chia sẻ ref count, không tự retain |
| `duplicate()` | Chia sẻ với buffer gốc; chỉ số đọc/ghi riêng | Chia sẻ ref count, không tự retain |
| `retainedSlice()` | Chia sẻ với buffer gốc | Tăng ref count để giữ view |
| `retainedDuplicate()` | Chia sẻ với buffer gốc; chỉ số đọc/ghi riêng | Tăng ref count để giữ view |
| `copy()` | Vùng nhớ độc lập | Có ref count riêng |

Ví dụ sai:

```java
ByteBuf frame = input.readSlice(frameLength);
queue.add(frame); // Chỉ lưu view, không giữ thêm vòng đời
// input có thể được release khi handler kết thúc
```

Nếu view phải sống lâu hơn buffer gốc, dùng retained view:

```java
ByteBuf frame = input.readRetainedSlice(frameLength);
queue.add(frame);

// Khi lấy frame ra và xử lý xong:
ByteBuf item = queue.remove();
try {
    decode(item);
} finally {
    item.release();
}
```

Với API cần giữ nguyên vị trí đọc/ghi của buffer gốc, có thể dùng `retainedDuplicate()`. Với dữ liệu phải tồn tại độc lập hoặc được ghi đồng thời ở nhiều nơi, dùng `copy()` để tránh chia sẻ nội dung. Retain chỉ bảo vệ vòng đời vùng nhớ; nó không làm cho thao tác đọc/ghi trên cùng dữ liệu trở nên an toàn khi chạy đồng thời.

## 5. Chuyển ByteBuf sang tác vụ bất đồng bộ

Một lỗi thường gặp là đưa buffer vào executor rồi trả về khỏi handler. Khi handler kết thúc, tham chiếu inbound có thể đã được release, trong khi tác vụ nền vẫn đang dùng buffer.

Với `SimpleChannelInboundHandler` mặc định auto-release, có thể tạo một retained view trước khi gửi tác vụ. Ví dụ sau giả định `worker` là một `Executor` được inject và `processAsyncView()` chỉ đọc dữ liệu trong view:

```java
final class AsyncDecodeHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor worker;

    AsyncDecodeHandler(Executor worker) {
        this.worker = worker;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ByteBuf taskView = msg.retainedDuplicate();

        try {
            worker.execute(() -> {
                try {
                    processAsyncView(taskView);
                } finally {
                    taskView.release();
                }
            });
        } catch (RejectedExecutionException e) {
            // Executor từ chối tác vụ nên callback sẽ không nhận trách nhiệm này.
            taskView.release();
            ctx.fireExceptionCaught(e);
        }
        // Khi channelRead0 kết thúc, SimpleChannelInboundHandler release msg.
        // taskView vẫn còn một tham chiếu riêng đã được retain.
    }
}
```

Luồng tham chiếu trong ví dụ:

1. Message vào handler với ref count 1.
2. `retainedDuplicate()` tạo view và tăng ref count lên 2.
3. Khi `channelRead0()` kết thúc, auto-release giảm ref count về 1.
4. Tác vụ nền xử lý xong và release `taskView`, ref count về 0.
5. Nếu executor từ chối tác vụ, nhánh xử lý từ chối phải release `taskView` vì tác vụ sẽ không chạy.

Nếu dùng `ChannelInboundHandlerAdapter`, handler phải release tham chiếu inbound ban đầu sau khi đã tạo retained view. Không release tham chiếu đó trước khi retain thành công. Hãy viết riêng nhánh chuyển giao để tránh release nhầm view hoặc bỏ sót tham chiếu khi executor từ chối.

`retainedDuplicate()` tạo chỉ số đọc/ghi riêng nhưng vẫn chia sẻ byte content. Nếu tác vụ nền có thể chạy đồng thời với mã khác đang ghi vào cùng vùng nhớ, hãy đồng bộ quyền truy cập hoặc tạo `copy()`. Reference counting không biến `ByteBuf` thành cấu trúc dữ liệu an toàn cho nhiều luồng.

## 6. Quyền sở hữu trong outbound handler

Khi tạo buffer để ghi ra channel, caller quản lý buffer trong lúc xây dựng nội dung. Sau khi chuyển buffer vào pipeline bằng `write()` hoặc `writeAndFlush()`, pipeline chịu trách nhiệm release khi ghi xong hoặc khi thao tác thất bại.

```java
ByteBuf encoded = ctx.alloc().buffer();

try {
    encodePayload(payload, encoded);
} catch (Exception e) {
    encoded.release(); // Chưa chuyển quyền sở hữu cho pipeline
    throw e;
}

ctx.writeAndFlush(encoded); // Pipeline tiếp nhận quyền sở hữu
```

Không gọi `encoded.release()` ngay sau `writeAndFlush()`. Nếu muốn quan sát kết quả ghi, dùng `ChannelFuture` hoặc `ChannelPromise`; không dùng callback hoàn tất để release lại message đã giao cho pipeline.

Một outbound handler tự chặn message phải xử lý quyền sở hữu rõ ràng:

```java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {

    if (shouldDrop(msg)) {
        ReferenceCountUtil.release(msg);
        promise.setSuccess();
        return;
    }

    ctx.write(msg, promise); // Chuyển quyền sở hữu xuống outbound handler tiếp theo
}
```

Nếu handler thay message bằng một buffer đã encode, nó cần giải phóng message đầu vào mà nó đã nhận quyền sở hữu, rồi chuyển buffer mới xuống pipeline. Nếu chỉ quan sát rồi chuyển tiếp message ban đầu, không release message đó.

## 7. Các mẫu lỗi thường gặp và cách sửa

| Mẫu lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Release trong `finally` sau khi đã gọi `fireChannelRead(msg)` | Downstream nhận một buffer đã bị release | Chỉ release ở nhánh handler tiêu thụ message |
| Gọi `release()` trong `SimpleChannelInboundHandler.channelRead0()` với auto-release bật | Netty sẽ release thêm khi callback kết thúc | Bỏ release thủ công hoặc tắt auto-release và tự quản lý nhất quán |
| Lưu `slice()` vào queue rồi trả về | View không giữ vòng đời buffer gốc | Dùng `retainedSlice()` hoặc `copy()`, rồi release khi lấy khỏi queue |
| Gửi buffer vào executor mà không retain | Callback hiện tại kết thúc trước tác vụ nền | Retain/retained view trước khi gửi; release trong tác vụ hoặc nhánh từ chối |
| Release buffer outbound sau `writeAndFlush()` | Pipeline đang sở hữu cùng tham chiếu | Không release sau khi chuyển quyền sở hữu |
| Outbound handler loại bỏ message mà không release | Không còn thành phần nào chịu trách nhiệm giải phóng | Release message trước khi kết thúc nhánh loại bỏ |
| Hai callback cùng release một tham chiếu | Một tham chiếu bị tiêu thụ hai lần | Phân định owner hoặc retain riêng cho từng nhánh |
| Dùng `if (buf.refCnt() > 0) buf.release()` để né lỗi | Kiểm tra và release không phải thao tác nguyên tử; có thể che giấu lỗi ownership | Sửa sổ sở hữu và cân bằng retain/release tại từng nhánh |

Đặc biệt, không nên xem `ReferenceCountUtil.safeRelease()` là cách sửa tổng quát. Hàm này hữu ích trong cleanup best-effort khi không muốn lỗi release che lấp lỗi ban đầu, nhưng dùng nó để che mọi lần release có thể làm mất dấu vị trí gây mất cân bằng. Khi đang điều tra, ưu tiên release rõ ràng và để lỗi ownership lộ ra.

## 8. Quy trình chẩn đoán có hệ thống

### Bước 1: Xác định thao tác gây lỗi

Đọc stack trace và phân loại lỗi xảy ra khi truy cập dữ liệu, retain hay release. Ghi lại channel, handler, hướng inbound/outbound, loại message và liệu lỗi có xuất hiện khi channel đóng hoặc khi executor đang bận hay không.

### Bước 2: Lập sổ quyền sở hữu theo từng ranh giới

Với mỗi handler, ghi lại:

- Handler nhận tham chiếu từ đâu?
- Handler chuyển tiếp message, tiêu thụ nó hay giữ lại?
- Có gọi `retain()`, `retainedSlice()` hoặc `retainedDuplicate()` không?
- Tham chiếu mới được release ở callback, nhánh lỗi, timeout và khi shutdown nào?
- Nếu executor từ chối hoặc queue bị hủy, ai giải phóng buffer?

Một sơ đồ ngắn thường đủ để tìm lỗi:

```text
Inbound handler B (SimpleChannelInboundHandler)
    |
    | msg vào với refCnt = 1
    v
retainedDuplicate(): refCnt = 2
    |
    | channelRead0 kết thúc, auto-release msg
    v
refCnt = 1 (taskView còn một tham chiếu)
    |
    | tác vụ nền xử lý xong, release taskView
    v
refCnt = 0 (tài nguyên được giải phóng)
```

### Bước 3: Kiểm tra tất cả nhánh kết thúc

Đừng chỉ xem luồng chạy thành công. Kiểm tra nhánh decode thất bại, exception, timeout, executor rejection, queue overflow, channel inactive và ứng dụng shutdown. Mỗi nhánh phải có một nơi chịu trách nhiệm giải phóng tham chiếu mà nó đang sở hữu.

### Bước 4: Bật leak detection khi tái hiện

Leak detection giúp tìm buffer bị giữ lại quá lâu hoặc không được release. Có thể bật mức nghiêm ngặt trong môi trường phát triển hoặc một bài kiểm thử tái hiện:

```java
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
```

Hoặc đặt JVM option:

```text
-Dio.netty.leakDetection.level=paranoid
```

Các mức leak detection có chi phí khác nhau. `PARANOID` phù hợp cho kiểm thử có phạm vi hẹp vì chi phí cao; không nên bật mặc định cho tải production lớn nếu chưa đánh giá tác động. Leak detector tập trung phát hiện leak, nên không thay thế việc điều tra double release hoặc use-after-release.

Có thể thêm hint vào những điểm chuyển giao quan trọng:

```java
buf.touch("AsyncDecodeHandler: before worker handoff");
```

Hint giúp leak report dễ liên hệ với đường đi của buffer hơn. Chỉ thêm hint trong lúc chẩn đoán hoặc tại các ranh giới sở hữu quan trọng; không dùng nó thay cho retain/release.

### Bước 5: Kiểm thử pipeline bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm thử handler mà không cần mở socket thật. Ví dụ kiểm tra handler chuyển tiếp buffer từ `SimpleChannelInboundHandler`:

```java
final class ForwardingHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.fireChannelRead(msg.retain());
    }
}

@Test
void forwardingKeepsOneReferenceForDownstream() {
    ByteBuf input = Unpooled.buffer().writeByte(42);
    EmbeddedChannel channel = new EmbeddedChannel(new ForwardingHandler());

    try {
        assertTrue(channel.writeInbound(input));

        ByteBuf received = channel.readInbound();
        assertNotNull(received);
        assertEquals(1, received.refCnt());
        assertEquals(42, received.readUnsignedByte());
        received.release();
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

Trong ví dụ, handler retain trước khi chuyển tiếp; auto-release của `SimpleChannelInboundHandler` giải phóng tham chiếu đầu vào; test nhận tham chiếu còn lại và release sau khi kiểm tra. `finishAndReleaseAll()` dọn các message còn nằm trong hàng đợi inbound/outbound nếu test thất bại giữa chừng.

Nên có thêm test cho các trường hợp: handler tiêu thụ message, handler loại bỏ outbound message, executor từ chối tác vụ, decode ném exception và channel đóng khi queue còn buffer. Kiểm tra số tham chiếu ở những điểm đã biết quyền sở hữu giúp test phát hiện sai lệch sớm; không biến `refCnt()` thành điều kiện điều khiển luồng trong mã production.

## 9. Những nguyên tắc cần giữ trong code review

- Mỗi message phải có một owner rõ ràng tại mọi thời điểm.
- Khi chuyển tiếp inbound hoặc outbound message, chuyển quyền sở hữu đúng một lần và không release sau đó.
- Mỗi lần retain phải có một release tương ứng, kể cả trong nhánh lỗi, timeout, executor rejection và shutdown.
- Hiểu rõ handler nào auto-release. Đặc biệt kiểm tra constructor và tham số `autoRelease` của `SimpleChannelInboundHandler`.
- Phân biệt view chia sẻ ref count với bản sao độc lập. `slice()` và `duplicate()` không tự giữ buffer sống lâu hơn.
- Không giữ buffer qua callback hoặc gửi sang luồng khác nếu chưa có tham chiếu riêng.
- Không dùng `refCnt()` như một khóa hoặc cơ chế chữa lỗi. Giá trị này chỉ là quan sát tại một thời điểm.
- Không giả định retain làm buffer an toàn cho nhiều luồng. Nếu cần quyền truy cập độc lập, cân nhắc copy hoặc đồng bộ hóa.
- Khi sửa một lỗi ownership, thêm test cho cả đường chạy thành công và nhánh lỗi đã gây ra lỗi ban đầu.

Khi một `IllegalReferenceCountException` xuất hiện, hãy lần theo lần chuyển giao gần nhất và tìm nơi tham chiếu bị release hoặc retain sai. Khi sổ quyền sở hữu nhất quán từ lúc nhận message đến lúc tiêu thụ cuối cùng, vòng đời `ByteBuf` sẽ dễ dự đoán hơn và pipeline Netty ổn định hơn dưới tải, khi xử lý bất đồng bộ và khi đóng kết nối.

