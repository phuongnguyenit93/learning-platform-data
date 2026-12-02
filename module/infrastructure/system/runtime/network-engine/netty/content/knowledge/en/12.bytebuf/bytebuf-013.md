# Không truy cập ByteBuf sau khi quyền sở hữu đã kết thúc

> **Chương: ByteBuf**  
> **Ngữ cảnh:** Module `RUNTIME_NETWORK_ENGINE_NETTY` hướng dẫn xây dựng TCP/UDP client/server bất đồng bộ bằng Netty, sử dụng `EventLoop`, `ChannelPipeline`, codec, reference counting, backpressure và TLS. Bài này tập trung vào **vòng đời quyền sở hữu `ByteBuf`**: khi nào được đọc/ghi buffer, khi nào phải bàn giao, khi nào phải `release()`, và vì sao không được truy cập sau khi đã hết quyền sở hữu — ngay cả lúc `refCnt()` chưa về 0.

## 1. Bài toán: buffer còn là biến Java không có nghĩa còn thuộc về bạn

Giả sử một handler tạo một `ByteBuf` để trả lời client:

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes(new byte[] {1, 2, 3});
ctx.writeAndFlush(response);

// Sai: response đã được bàn giao cho outbound pipeline.
int first = response.getUnsignedByte(0);
~~~

Ở dòng cuối, biến `response` vẫn tồn tại và Java vẫn cho phép gọi method. Nhưng **quyền sở hữu logic đã chuyển cho Netty** tại `writeAndFlush(response)`. Netty có thể đã gửi và release buffer, hoặc một handler khác đang đọc/biến đổi nó. Vì vậy, thao tác cuối có thể gặp `IllegalReferenceCountException`, đọc dữ liệu đã đổi hoặc tạo ra một race khó tái hiện.

Một lỗi tương tự xảy ra ở inbound:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    backgroundPool.execute(() -> parse(msg)); // Sai.
}
~~~

Nếu handler kế thừa `SimpleChannelInboundHandler<ByteBuf>` với chế độ mặc định `autoRelease=true`, Netty sẽ release message sau khi `channelRead0` trả về. Task trong pool có thể chạy **sau** thời điểm này và truy cập một `ByteBuf` đã hết vòng đời.

**Nguyên tắc của bài:**

> Chỉ được truy cập `ByteBuf` khi **đang sở hữu một quyền tham chiếu hợp lệ**, hiểu rõ ai có quyền thay đổi nội dung/chỉ số và cam kết trả lại quyền đó đúng lúc. Sau khi đã bàn giao hoặc release quyền cuối cùng của mình, tuyệt đối không sử dụng buffer qua tham chiếu cũ.

Điều này áp dụng ngay cả khi môi trường kiểm thử “tình cờ vẫn đọc được” do reference count chưa về 0 hoặc bộ nhớ pooled chưa bị tái sử dụng.

## 2. Phân biệt hai khái niệm: reference count và ownership

`ByteBuf` của Netty triển khai `ReferenceCounted`. Một số phương thức cơ bản:

- `refCnt()`: quan sát số tham chiếu đang giữ tài nguyên;
- `retain()` / `retain(int)`: tăng số tham chiếu;
- `release()` / `release(int)`: giảm số tham chiếu, khi về 0 thì tài nguyên đủ điều kiện được giải phóng hoặc đưa về pool;
- `touch(...)`: bổ sung gợi ý truy vết sử dụng trong cơ chế leak detection khi phù hợp.

Nhưng **reference count là công cụ thực thi vòng đời**, còn **ownership là quy tắc ai được dùng và ai phải dọn**. Hai khái niệm liên quan nhưng không trùng nhau.

### 2.1. Bốn trạng thái thường gặp

| Tình huống | Bạn còn được sử dụng buffer? | Bạn còn trách nhiệm `release`? |
|---|---|---|
| Bạn mới tạo `ByteBuf` và chưa bàn giao | Có, nếu còn reference hợp lệ | Có, nếu không chuyển ownership |
| Bạn truyền buffer cho downstream qua `ctx.fireChannelRead(msg)` | Không dùng tham chiếu cũ sau khi bàn giao | Downstream/framework chịu trách nhiệm theo hợp đồng |
| Bạn gửi buffer qua `ctx.writeAndFlush(buf)` | Không dùng tham chiếu đã bàn giao | Outbound pipeline/transport chịu trách nhiệm với quyền đã nhận |
| Bạn tạo `retainedDuplicate()` để giữ một quyền riêng | Có thể dùng **view riêng**, nếu không vi phạm đồng thời/chia sẻ dữ liệu | Có: phải release view đã retain đúng một lần |
| Bạn gọi `release()` cho quyền duy nhất mình giữ | Không | Không release tiếp |
| `refCnt() > 0` nhưng quyền của bạn đã bàn giao | **Không** | Không tự release thay chủ sở hữu mới |

**Quy tắc:** `refCnt() > 0` chỉ nói có tham chiếu nào đó đang giữ tài nguyên. Nó **không cấp lại quyền sở hữu** cho người đã bàn giao buffer. Ngoài ra, nếu `refCnt() == 0`, không cố dùng buffer hay lấy thêm thông tin; quá muộn để `retain()` cứu tài nguyên.

### 2.2. Reference count ban đầu

Nhiều `ByteBuf` do allocator cấp phát bắt đầu với `refCnt() == 1`:

~~~java
ByteBuf buf = Unpooled.buffer(8);
try {
    System.out.println(buf.refCnt()); // Thường là 1.
    buf.writeInt(42);
} finally {
    buf.release();
}
// Không tiếp tục gọi buf.readInt(), buf.capacity() hoặc buf.retain().
~~~

Dòng sau `finally` không được dùng, kể cả khi người lập trình “chỉ muốn đọc debug”. Với tài nguyên pooled/native, vùng nhớ có thể đã được tái sử dụng; với các buffer khác, Netty có thể phát hiện `refCnt=0` và ném exception. **Không dựa vào kiểu lỗi cụ thể như một cơ chế bảo vệ bảo mật**; hợp đồng ownership phải đúng ngay từ thiết kế.

### 2.3. Ownership không phải quyền sở hữu bộ nhớ Java theo GC

Một object `ByteBuf` vẫn có thể nằm trong heap, còn được tham chiếu bởi closure hoặc trong collection, trong khi vùng nhớ nền đã được giải phóng. Netty dùng reference counting để kiểm soát tài nguyên trước khi GC có thể thu hồi object wrapper.

Vì vậy:

~~~text
Có biến Java trỏ đến ByteBuf  ≠  còn quyền dùng ByteBuf
refCnt() > 0                 ≠  chính code hiện tại còn ownership
Không thấy exception         ≠  code đúng
clear() hoặc reset index     ≠  release() tài nguyên
Channel đã đóng              ≠  mọi queue do ứng dụng giữ đều được dọn
~~~

## 3. Mô hình bàn giao một quyền: tạo → sử dụng → chuyển giao hoặc release

Cách suy nghĩ thực dụng là coi mỗi quyền sở hữu `ByteBuf` như một vật có thể **chuyển giao một lần**. Mọi nhánh điều khiển phải đưa quyền ấy đến một trong hai đích:

1. **Bàn giao hợp lệ** cho handler tiếp theo, outbound pipeline, một tác vụ khác hoặc một component có hợp đồng nhận ownership;
2. **Release** nếu component hiện tại kết thúc việc sử dụng mà không bàn giao.

~~~mermaid
flowchart TD
    A["Nhận quyền sở hữu ByteBuf"] --> B{"Cần dùng tại đây?"}
    B -->|Có| C["Đọc/parse/biến đổi trong lifetime hợp lệ"]
    B -->|Không| D["Chuyển tiếp hoặc loại bỏ"]
    C --> E{"Kết quả đi đâu?"}
    E -->|Bàn giao| F["fireChannelRead / writeAndFlush / queue nhận ownership"]
    E -->|Không bàn giao| G["release đúng quyền của mình"]
    D -->|Forward| F
    D -->|Drop| G
    F --> H["Không truy cập tham chiếu đã bàn giao"]
    G --> I["Không truy cập sau release"]
~~~

Nếu cần vừa bàn giao vừa tiếp tục dùng dữ liệu, phải **tạo quyền độc lập trước khi bàn giao** bằng một retained view hoặc copy dữ liệu; không cố lén dùng cùng reference sau khi bàn giao.

### 3.1. Bảng quyết định nhanh

| Bạn muốn làm gì? | Cách làm đúng |
|---|---|
| Parse ngay trong callback và bỏ message | Dùng trong callback; để auto-release hoặc release thủ công tùy handler |
| Chuyển nguyên message cho handler inbound tiếp theo | `ctx.fireChannelRead(msg)` và không release sau đó |
| Bỏ message trong `ChannelInboundHandlerAdapter` | `ReferenceCountUtil.release(msg)` |
| Gửi một `ByteBuf` outbound | `ctx.writeAndFlush(buf)`; không truy cập hoặc release buffer đã bàn giao |
| Gửi inbound `ByteBuf` ra outbound từ `SimpleChannelInboundHandler` | `msg.retain()` hoặc tạo retained view/copy trước khi write vì auto-release sẽ chạy |
| Đưa buffer sang worker thread | Chuyển ownership rõ ràng hoặc tạo retained view/copy; worker release trong `finally` |
| Chỉ cần số byte để báo metric sau write | Đọc `readableBytes()` **trước** write, lưu vào `int/long`, không giữ ByteBuf |
| Giữ slice sau khi parent có thể release | `retainedSlice` / `readRetainedSlice` hoặc `copy` và release đúng thời điểm |

**Ranh giới:** viết code đúng phải biết contract của API bạn dùng. Các handler `SimpleChannelInboundHandler`, `ChannelInboundHandlerAdapter` và `ByteToMessageDecoder` có cơ chế quản lý message khác nhau; không thể áp dụng một `release()` ở mọi nơi.

## 4. SimpleChannelInboundHandler: auto-release ở cuối callback

`SimpleChannelInboundHandler<I>` thường được dùng khi handler **tiêu thụ** một kiểu message nhất định. Mặc định `autoRelease=true`: sau khi callback `channelRead0` xử lý xong message phù hợp, Netty thực hiện release message đó.

### 4.1. Đúng: xử lý đồng bộ trong callback

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ReadOnlyHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {

        int length = msg.readableBytes();
        if (length < 4) {
            ctx.close();
            return; // auto-release vẫn diễn ra.
        }

        int command = msg.getInt(msg.readerIndex());

        // Chỉ giữ bản sao dữ liệu cần thiết ở dạng primitive.
        onCommand(command, length);
    }

    private void onCommand(int command, int length) {
        // Không giữ tham chiếu msg.
    }
}
~~~

Không cần `msg.release()` thủ công ở cuối `channelRead0` vì handler tự release theo mặc định. Nếu thêm `msg.release()`, sau khi callback kết thúc framework có thể release **lần hai**, dẫn đến `IllegalReferenceCountException` hoặc lỗi ownership.

### 4.2. Sai: lưu tham chiếu vào field rồi dùng sau callback

~~~java
public final class BrokenHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private ByteBuf lastMessage;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {

        lastMessage = msg; // Sai nếu không retain/copy và dọn lifetime.
    }

    public int inspectLater() {
        return lastMessage.readableBytes(); // Có thể dùng sau release.
    }
}
~~~

Đặt `ByteBuf` vào field, `Map`, queue, callback, lambda hoặc `CompletableFuture` **không tự tăng reference count**. Việc biến vẫn còn tham chiếu không thay đổi contract auto-release.

### 4.3. Đúng: sao chép payload sang byte[] khi cần dùng ngoài callback

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    int size = msg.readableBytes();

    if (size > 4096) {
        ctx.close();
        return;
    }

    byte[] safeCopy = new byte[size];
    msg.getBytes(msg.readerIndex(), safeCopy);

    // Chỉ safeCopy được mang sang phía xử lý tiếp theo.
    submitBusinessTask(safeCopy);
}
~~~

`getBytes(index, destination)` không thay đổi `readerIndex` của buffer. `safeCopy` là mảng Java độc lập với bộ nhớ `ByteBuf`; dù handler auto-release `msg`, tác vụ sau vẫn dùng mảng được. Lưu ý array bản thân có thể bị sửa bởi thread khác; với tác vụ đa luồng, giao nó cho đúng một owner hoặc dùng đối tượng dữ liệu bất biến.

**Đổi lấy sự đơn giản là một lần copy.** Với payload nhỏ/nhạy cảm và worker pool xử lý lâu, copy thường là lựa chọn ít rủi ro hơn việc giữ pooled/direct `ByteBuf` trong queue.

### 4.4. Nếu tắt autoRelease thì sao?

`SimpleChannelInboundHandler` có constructor cho phép chọn `autoRelease=false`. Khi đó bạn phải **tự chịu trách nhiệm release** message phù hợp ở mọi đường, hoặc chuyển ownership một cách chính xác. Đừng tắt auto-release chỉ để “tránh lỗi”, vì nó biến mỗi nhánh lỗi/early return thành khả năng leak.

Một pattern khi thật sự sở hữu input:

~~~java
public final class ManualReleaseHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    public ManualReleaseHandler() {
        super(false);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        try {
            int length = msg.readableBytes();
            handleLength(length);
        } finally {
            msg.release();
        }
    }

    private void handleLength(int length) {
        // Không giữ msg.
    }
}
~~~

Chỉ dùng khi bạn hiểu constructor/contract của phiên bản Netty, và bảo đảm `msg` không được chuyển tiếp trong nhánh đã release. Trong trường hợp thông thường, giữ mặc định auto-release đơn giản hơn.

## 5. ChannelInboundHandlerAdapter: tự quản lý release khi tiêu thụ

`ChannelInboundHandlerAdapter` không tự release tất cả message trong `channelRead` như `SimpleChannelInboundHandler`. Bạn có ba lựa chọn, và phải chọn **chính xác một** trên mỗi nhánh.

### 5.1. Tiêu thụ và release

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class DropInvalidMessageHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            validateAndCount(msg);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }

    private void validateAndCount(Object msg) {
        // Tự xử lý, không chuyển msg sang handler khác.
    }
}
~~~

`ReferenceCountUtil.release(msg)` release nếu message implements `ReferenceCounted`; với loại message thông thường không reference-counted, tiện ích xử lý phù hợp mà không cần cast cứng sang `ByteBuf`.

### 5.2. Chuyển tiếp và không release

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg); // Ownership chuyển cho pipeline phía sau.
    // Không gọi ReferenceCountUtil.release(msg) ở đây.
}
~~~

Ở đây handler đang **forward**, không tiêu thụ. Không được thêm một `finally { release(msg); }` quanh lời gọi `fireChannelRead(msg)` theo kiểu release vô điều kiện: bạn có thể giải phóng buffer đã trao cho downstream.

### 5.3. Lỗi nửa đường: phân biệt trước và sau khi bàn giao

Một handler có thể validate rồi forward nếu hợp lệ:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!isValid(msg)) {
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }

    ctx.fireChannelRead(msg); // Chuyển quyền, không dùng msg nữa.
}
~~~

`isValid` là phương thức ứng dụng. Một code phức tạp có thể ném exception **trước** khi forward hoặc tạo async task; cần bảo đảm nhánh chưa bàn giao release đúng. Khi đã forward, **đừng catch rồi release lần nữa** nếu lỗi đến từ downstream và ownership đã chuyển. Có thể dùng một flag mô hình hóa “đã chuyển quyền” nhưng phải đặt tại ranh giới thật, không đoán theo exception type.

### 5.4. Outbound lại có ranh giới ownership riêng

Một inbound handler có thể dùng `ctx.writeAndFlush(...)` để gửi response. **Quyền sở hữu inbound message** và **quyền sở hữu outbound message** là hai việc riêng. Nếu cùng một object `ByteBuf` được chuyển từ inbound sang outbound, phải xem quy tắc auto-release hoặc retain của handler inbound trước khi viết.

## 6. Forward qua pipeline: không chạm vào object sau fireChannelRead

Ví dụ server có hai handler:

~~~text
HEAD → Decoder → Validator → Business → TAIL
~~~

`Validator` nhận `ByteBuf`, kiểm tra hợp lệ rồi `ctx.fireChannelRead(msg)`. Lúc này Business là chủ thể tiếp theo chịu trách nhiệm xử lý hoặc release.

Code sai:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);

    // Sai: downstream có thể đã release message.
    int size = ((ByteBuf) msg).readableBytes();
    metrics.add(size);
}
~~~

Code đúng:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    int size = ((ByteBuf) msg).readableBytes();
    ctx.fireChannelRead(msg);

    // Chỉ dùng số nguyên đã lấy trước bàn giao.
    metrics.add(size);
}
~~~

`metrics` là accumulator của ứng dụng. Đây là ví dụ rõ về vấn đề **ownership**: code đúng không phụ thuộc thông điệp có được release ngay hay không, hoặc downstream xử lý đồng bộ/bất đồng bộ.

Nếu cần một bản copy để audit và muốn xử lý sau, tạo copy hoặc retained view **trước** khi forward, sau đó cleanup quyền của audit.

### 6.1. @Sharable không làm một ByteBuf an toàn dùng chung

Một `@Sharable` handler có thể gắn với nhiều Channel, nhưng bản thân nó **không biến `ByteBuf` thành immutable hoặc thread-safe**. Không lưu inbound buffer của client A vào field shared rồi để callback client B dùng. Trạng thái parser, cursor và reference ownership vẫn phải giới hạn theo Channel/message.

## 7. Outbound: sau writeAndFlush là đã chuyển ownership

Đây là lỗi quan trọng nhất ở phía ghi:

~~~java
ByteBuf response = ctx.alloc().buffer(4);
response.writeInt(123);

ChannelFuture future = ctx.writeAndFlush(response);

// Sai dù future chưa hoàn tất:
response.setInt(0, 456);
response.release();
~~~

**Sau khi gọi `writeAndFlush(response)`, code phải coi `response` đã được bàn giao.** Không sửa nội dung, không thay `readerIndex`/`writerIndex`, không giải phóng thay Netty và không dùng reference cũ làm dữ liệu cho công việc khác.

### 7.1. Đúng: tính metric trước khi bàn giao

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeInt(123);
response.writeBytes(payload);

int bytesSubmitted = response.readableBytes();

ctx.writeAndFlush(response).addListener(done -> {
    if (done.isSuccess()) {
        recordWrite(bytesSubmitted);
    } else {
        recordWriteFailure(done.cause(), bytesSubmitted);
    }
});
~~~

`recordWrite`/`recordWriteFailure` là hàm ứng dụng. Listener dùng giá trị nguyên `bytesSubmitted`, **không truy cập lại `response`**. Future thành công nói thao tác write đã hoàn tất theo hợp đồng Netty, **không phải** remote application đã đọc và xử lý frame.

### 7.2. Đúng: nếu cần giữ bytes sau write, tạo dữ liệu độc lập

~~~java
ByteBuf response = ctx.alloc().buffer(payload.length);
response.writeBytes(payload);

// Tạo dữ liệu độc lập trước khi chuyển quyền.
byte[] auditCopy = new byte[response.readableBytes()];
response.getBytes(response.readerIndex(), auditCopy);

ctx.writeAndFlush(response).addListener(future -> {
    auditResult(future.isSuccess(), auditCopy);
});
~~~

Nếu audit chỉ cần một hash hoặc byte count, lưu **giá trị nhỏ** trước write tốt hơn việc giữ toàn bộ payload. Không log dữ liệu bí mật, token hoặc plaintext TLS vì có thể mở đường rò rỉ thông tin.

### 7.3. Đúng khi cần giữ quyền tham chiếu riêng

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes(payload);

// Retained view có quyền tham chiếu riêng và chỉ số riêng,
// nhưng vẫn chia sẻ dữ liệu nền với response.
ByteBuf retained = response.retainedDuplicate();

try {
    ChannelFuture write = ctx.writeAndFlush(response);

    write.addListener(done -> {
        try {
            // Chỉ đọc retained khi phần dữ liệu nền không bị sửa đồng thời.
            recordWrite(done.isSuccess(), retained.readableBytes());
        } finally {
            retained.release();
        }
    });
} catch (Throwable beforeHandoff) {
    // Nếu lời gọi thất bại đồng bộ trước khi nhận quyền bàn giao,
    // phải xác định contract/ownership thực tế trước khi cleanup.
    // Không tự release mù quáng một message đã được chấp nhận.
    retained.release();
    throw beforeHandoff;
}
~~~

Trong thực tế, khi chỉ cần số byte, nên lưu `int` trước write thay vì giữ retained view trong listener. Ví dụ này nhằm giải thích **một quyền retain riêng**. Đường exception đồng bộ cần được thiết kế đúng theo hợp đồng framework; không suy từ một `Throwable` rằng Netty chắc chắn chưa nhận outbound message.

**Cảnh báo về dữ liệu chia sẻ:** `retainedDuplicate()` không copy bytes. Nếu outbound encoder hoặc thread khác thay đổi vùng nhớ nền trong khi listener đọc, một reference count hợp lệ **không đủ** để bảo đảm kết quả đúng. Muốn dữ liệu độc lập để xử lý đồng thời, dùng `copy()` hoặc trích xuất immutable snapshot.

### 7.4. Không release lần hai khi write fail

Một `ChannelFuture` báo write thất bại không có nghĩa phía caller lấy lại quyền ownership của buffer đã bàn giao. Outbound pipeline/Netty xử lý release message theo hợp đồng. Vì vậy:

~~~java
ByteBuf buf = makeResponse();

ctx.writeAndFlush(buf).addListener(future -> {
    if (!future.isSuccess()) {
        // Sai: buf.release();  // Có thể double release.
        future.channel().close();
    }
});
~~~

Đường đúng là xử lý **kết quả Future**, metrics và lifecycle của Channel, không đụng buffer đã chuyển quyền. Nếu ứng dụng có queue riêng chưa bàn giao, nó phải release những buffer **còn nằm trong queue của mình**.

## 8. SimpleChannelInboundHandler chuyển tiếp ByteBuf ra outbound

Một tình huống tinh tế: một handler kế thừa `SimpleChannelInboundHandler<ByteBuf>` và muốn echo lại đúng bytes vừa nhận.

**Sai:**

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ctx.writeAndFlush(msg);
    // Sau callback, SimpleChannelInboundHandler sẽ auto-release msg.
    // Outbound có thể vẫn cần nó: use-after-release/double-release.
}
~~~

**Đúng nếu thật sự muốn gửi cùng dữ liệu:**

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ctx.writeAndFlush(msg.retain())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

    // Một quyền do auto-release trả, một quyền được bàn giao outbound.
    // Không tự release msg lần nữa.
}
~~~

`msg.retain()` tăng reference count để outbound giữ quyền riêng sau khi auto-release trả quyền inbound. Nhưng đây vẫn là **cùng ByteBuf**, có thể chia sẻ chỉ số; code sau write không được tự truy cập tham chiếu đã bàn giao.

Nếu cần bảo toàn vị trí đọc/ghi độc lập khi có hai phía xử lý, cân nhắc:

~~~java
ByteBuf outboundView = msg.retainedDuplicate();
ctx.writeAndFlush(outboundView)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

Không gọi `outboundView.release()` sau write, vì quyền view đó đã bàn giao. Auto-release vẫn thu hồi quyền inbound của `msg`. Để chắc chắn dữ liệu không bị thay đổi bởi phía khác, dùng `copy()` và bàn giao bản copy với ownership riêng.

**Đặc biệt với codec:** nếu inbound `msg` mới là một phần của buffer tích lũy hoặc content của packet, cần đọc hợp đồng loại message. Không giả định cùng ByteBuf được gửi nguyên dạng sẽ phù hợp framing/TLS của outbound pipeline.

## 9. slice, readSlice, duplicate: view không tạo thêm quyền sống

Netty có thể tạo các vùng nhìn chia sẻ bộ nhớ:

| API | Chia sẻ dữ liệu nền? | Chỉ số đọc/ghi trên view | Tự tăng reference count? | Hệ quả ownership |
|---|---|---|---|---|
| `slice(index, length)` | Có | Tương đối với slice | Không | Parent release cuối có thể vô hiệu hóa view |
| `readSlice(length)` | Có | View riêng; source reader tiến lên | Không | Không đưa đi dùng sau source release nếu chưa retain |
| `duplicate()` | Có | Chỉ số view độc lập | Không | Không tạo lifetime mới |
| `retainedSlice(index, length)` | Có | View riêng | Có | Phải release quyền retain |
| `readRetainedSlice(length)` | Có | View riêng; source reader tiến lên | Có | Phải release quyền retain |
| `retainedDuplicate()` | Có | View riêng | Có | Phải release quyền retain |
| `copy()` | Không | Buffer mới độc lập | Không phải retain chung; tạo buffer riêng | Phải release buffer copy khi xong |

### 9.1. Sai: giữ readSlice sau khi message nguồn auto-release

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ByteBuf header = msg.readSlice(4);
    saveForLater(header); // Sai nếu dùng sau callback.
}
~~~

`readSlice(4)` có thể chia sẻ cùng vùng nhớ với `msg` nhưng **không tăng refCnt**. Khi callback kết thúc và auto-release `msg`, vùng nhớ backing của `header` có thể không còn hợp lệ.

### 9.2. Đúng: readRetainedSlice khi cần sống lâu hơn

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    if (msg.readableBytes() < 4) {
        ctx.close();
        return;
    }

    ByteBuf header = msg.readRetainedSlice(4);

    try {
        // Component nhận ownership phải release header khi xong.
        submitOwnedHeader(header);
    } catch (RejectedExecutionException rejected) {
        header.release(); // Chưa bàn giao được → ta phải release.
        ctx.close();
    }
}
~~~

Ở đây `submitOwnedHeader` là API ứng dụng phải định nghĩa rõ contract: **nếu trả về thành công thì đã nhận ownership**, còn nếu từ chối trước khi nhận thì caller chịu cleanup. Nếu API có thể vừa nhận ownership vừa ném exception, cần thiết kế lại giao thức bàn giao — không thể quyết định an toàn bằng một `catch` chung.

### 9.3. retained không phải copy

Giả sử:

~~~java
ByteBuf parent = Unpooled.buffer(8);
parent.writeInt(0x01020304);

ByteBuf child = parent.retainedSlice(0, 4);
~~~

`child` và `parent` cùng nhìn các byte nền. `child` có reference hợp lệ dù parent release **quyền parent**, nhưng nếu một owner khác ghi đè bytes nền thì child cũng nhìn thay đổi ấy.

Chú ý **thread safety**:

- `retain()` đảm bảo lifetime tham chiếu, **không** tự bảo vệ thao tác đọc/ghi `readerIndex`, `writerIndex` hoặc content;
- `retainedDuplicate()` có chỉ số riêng nhưng vẫn chia sẻ bytes nền;
- Không đọc/ghi cùng vùng nhớ mutable từ nhiều thread mà không có quy ước đồng bộ;
- Muốn trao dữ liệu bất biến sang worker xử lý lâu, copy ra `byte[]`, object immutable hoặc `ByteBuf.copy()` với ownership riêng.

## 10. Bàn giao sang worker thread: lifetime và concurrency phải cùng đúng

Khi offload công việc blocking/CPU nặng ra executor, có hai bài toán **độc lập**:

1. **Lifetime:** `ByteBuf` phải tồn tại đủ lâu và được release đúng owner.
2. **Concurrency:** nếu nhiều thread sử dụng, phải tránh sửa đồng thời cùng cursor/content hoặc bảo đảm chuyển hoàn toàn quyền sử dụng sang một worker.

### 10.1. Mẫu A — Copy rồi mới offload

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    int size = msg.readableBytes();

    if (size > MAX_MESSAGE_SIZE) {
        ctx.close();
        return;
    }

    byte[] snapshot = new byte[size];
    msg.getBytes(msg.readerIndex(), snapshot);

    Channel ch = ctx.channel();

    try {
        businessPool.execute(() -> {
            String response = doWork(snapshot);

            try {
                ch.eventLoop().execute(() -> {
                    if (ch.isActive()) {
                        ch.writeAndFlush(response + "\n");
                    }
                });
            } catch (RejectedExecutionException stopping) {
                // Loop đang shutdown; bỏ response, cập nhật metric.
            }
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.close(); // Có thể dùng chính sách từ chối rõ hơn.
    }
}
~~~

`MAX_MESSAGE_SIZE`, `businessPool` và `doWork` là thành phần ứng dụng. Vì worker chỉ giữ `byte[] snapshot`, việc `SimpleChannelInboundHandler` auto-release `msg` không làm worker dùng buffer đã release.

Cần thêm queue có giới hạn, timeout và cách xử lý lỗi `doWork`. Nếu protocol yêu cầu responses đúng thứ tự, việc offload nhiều request cần cơ chế sequence/correlation ID; worker có thể hoàn thành khác thứ tự đọc TCP.

### 10.2. Mẫu B — Retain rồi giao hẳn cho worker

Khi muốn tránh copy (ví dụ frame lớn và worker xử lý nhanh), có thể chuyển một **retained view**:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ByteBuf ownedByWorker = msg.retainedDuplicate();

    try {
        businessPool.execute(() -> {
            try {
                // Worker là owner duy nhất của view này.
                parseReadonly(ownedByWorker);
            } finally {
                ownedByWorker.release();
            }
        });
        // Sau execute thành công, không dùng ownedByWorker ở handler.
    } catch (RejectedExecutionException overloaded) {
        // Worker chưa nhận được task; handler thu hồi view.
        ownedByWorker.release();
        ctx.close();
    }
}
~~~

Điều kiện để mẫu B đúng:

- `businessPool` phải có hợp đồng rõ: `execute` trả thành công nghĩa task đã được nhận và sẽ chạy **hoặc được quản lý hủy với cleanup**. Một số chính sách shutdown như `shutdownNow()` có thể trả task chưa chạy; ứng dụng phải có cách release các buffer trong task bị hủy.
- Worker chỉ đọc hoặc sở hữu view trong khoảng thời gian được phép; không để callback của EventLoop và worker cùng mutate dữ liệu nền.
- `parseReadonly` không giữ lại tham chiếu sau khi task hoàn tất.
- View được release trong `finally` ở cả đường thành công và lỗi.
- Nếu từ chối enqueue, handler release quyền view ngay.
- Buffer input `msg` tiếp tục được auto-release bởi `SimpleChannelInboundHandler` sau callback; worker giữ quyền khác nhờ `retainedDuplicate()`.

### 10.3. Mẫu B cần chú ý khi dùng task cancellation

Một task chưa bắt đầu mà bị xóa khỏi queue (cancel/shutdown) sẽ **không chạy finally** của nó. Vì vậy, với hệ thống nhiều kết nối, nên dùng một task wrapper sở hữu buffer và có cleanup idempotent, hoặc đơn giản chọn copy sang dữ liệu ứng dụng nếu queue/cancellation khó kiểm soát.

Không dùng “đã retain rồi nên chắc chắn không leak” làm lập luận: `retain()` **tạo thêm một nghĩa vụ release**, và nghĩa vụ ấy tồn tại cả khi task không được chạy.

## 11. Ví dụ Java hoàn chỉnh: server sao chép inbound trước khi offload

Ví dụ dùng Netty 4.1.x và Java 11+, lắng nghe `127.0.0.1:9000`, nhận từng dòng TCP tối đa 4096 byte rồi tạo response trong một pool có queue giới hạn. Mỗi dòng được **copy ra `byte[]` ngay trong callback**, do đó worker không giữ `ByteBuf` ngoài vòng đời callback.

Đây là lựa chọn thích hợp để học ownership: có một bản sao riêng và không tồn tại reference-counted buffer xuyên qua ranh giới I/O thread → worker pool.

~~~java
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
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class SafeByteBufOwnershipServer {
    private static final int MAX_LINE_BYTES = 4096;

    private static final ThreadPoolExecutor BUSINESS =
        new ThreadPoolExecutor(
            2, 2,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(128),
            new ThreadPoolExecutor.AbortPolicy()
        );

    private static final ChannelGroup CLIENTS =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private static final class SafeInboundHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            CLIENTS.add(ctx.channel());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {

            // ByteBuf này chỉ thuộc callback inbound hiện tại.
            // Sau khi callback trả về, auto-release sẽ chạy.
            int size = msg.readableBytes();
            byte[] snapshot = new byte[size];
            msg.getBytes(msg.readerIndex(), snapshot);

            Channel channel = ctx.channel();

            try {
                BUSINESS.execute(() -> {
                    // Làm việc trên bản copy, tuyệt đối không giữ msg.
                    String request = new String(
                        snapshot, StandardCharsets.UTF_8
                    );
                    String response =
                        request.toUpperCase(Locale.ROOT) + "\n";

                    try {
                        channel.eventLoop().execute(() -> {
                            if (!channel.isActive()) {
                                return; // Client đã rời đi.
                            }

                            channel.writeAndFlush(response)
                                .addListener(
                                    ChannelFutureListener.CLOSE_ON_FAILURE
                                );
                        });
                    } catch (RejectedExecutionException stopping) {
                        // EventLoop không còn nhận task, bỏ response.
                    }
                });
            } catch (RejectedExecutionException overloaded) {
                // Có thể phản hồi busy theo giao thức; demo đóng child.
                channel.close();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable error) {
            // Production: ghi metric/log có kiểm soát.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("inbound",
                                new SafeInboundHandler());
                    }
                });

            listener = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel();

            System.out.println("Listening: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            CLIENTS.close().awaitUninterruptibly();

            BUSINESS.shutdown();
            // Demo: chờ pool tại thread main; production cần deadline.
            if (!BUSINESS.awaitTermination(5, TimeUnit.SECONDS)) {
                BUSINESS.shutdownNow();
            }

            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 11.1. Vì sao ví dụ không gây use-after-release?

1. `LineBasedFrameDecoder` tạo ra `ByteBuf` cho dòng đã đủ frame; inbound handler nhận nó.
2. `SimpleChannelInboundHandler<ByteBuf>` **auto-release** inbound message khi callback kết thúc.
3. Trước thời điểm đó, code dùng `msg.getBytes(...)` để tạo một `byte[] snapshot` độc lập.
4. Worker pool chỉ xử lý `snapshot`, không giữ `msg`.
5. Response từ worker là `String`; callback trên EventLoop gọi `channel.writeAndFlush(response)` rồi không dùng String để thay đổi message.
6. `StringEncoder` biến String thành outbound `ByteBuf` và Netty quản lý ownership theo đường write.

Do đó, worker không phụ thuộc reference count của inbound buffer. Ví dụ này tránh vấn đề owner của buffer nhưng **chưa** bảo đảm thứ tự response khi nhiều task hoàn tất khác nhau hoặc bảo đảm database transaction idempotent.

### 11.2. Cleanup, timeout và các giới hạn

- Pool có queue tối đa 128 task chờ. Khi đầy, `RejectedExecutionException` dẫn tới đóng child (chính sách demo).
- Khi client đóng, response đến muộn bị bỏ qua nhờ `channel.isActive()`. Với một Channel có thể chứa nhiều **session nghiệp vụ**, cần thêm session/request identity, không chỉ isActive.
- Khi shutdown, ví dụ đóng các child trước rồi dừng pool và EventLoopGroups. Một production server cần **drain có deadline** và chính sách task chưa chạy.
- `shutdownNow()` chỉ yêu cầu dừng/loại bỏ task chưa thực thi; ví dụ có snapshot Java array nên không mang buffer ref-counted bị rò nếu task chưa chạy. Nếu task giữ retained `ByteBuf`, phải chủ động release task bị hủy.
- Lệnh `awaitTermination` chạy trong `main`, không nằm trong I/O EventLoop; không dùng chờ blocking từ handler.
- Có thể cần thêm TLS, xác thực, backpressure, timeout, quota bộ nhớ và metrics; bài này tập trung vào ownership.

### 11.3. Vì sao không tạo ByteBuf để worker trả về rồi giữ nó?

Nếu worker tạo một `ByteBuf` và gọi `channel.writeAndFlush(buf)`, quyền sở hữu của buffer chuyển sang outbound pipeline ngay lúc write. Mã worker **không được sửa, đọc hay release** buffer ấy sau bàn giao. Ví dụ dùng String cho response để người học tập trung vào use-after-release ở inbound.

## 12. DatagramPacket, ByteBufHolder và các buffer “ẩn trong message”

Trong UDP, handler thường nhận `DatagramPacket` chứ không nhận trực tiếp `ByteBuf`. `DatagramPacket` là một `ByteBufHolder`, chứa `content()` cũng tham gia reference counting.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {

    ByteBuf content = packet.content();
    byte[] bytes = new byte[content.readableBytes()];
    content.getBytes(content.readerIndex(), bytes);

    InetSocketAddress sender = packet.sender();
    queueImmutableDatagram(sender, bytes);
}
~~~

Đoạn này giả định handler kế thừa `SimpleChannelInboundHandler<DatagramPacket>` với auto-release mặc định; cần import `DatagramPacket` và `InetSocketAddress`. Không đưa `packet` hay `packet.content()` thẳng vào queue rồi dùng sau callback, vì auto-release của holder có thể giải phóng nội dung.

### 12.1. Giữ DatagramPacket khi cần forwarding

Nếu cần chuyển cả packet cho handler khác:

- Ở `ChannelInboundHandlerAdapter`, gọi `ctx.fireChannelRead(packet)` và không release sau khi forward.
- Ở `SimpleChannelInboundHandler<DatagramPacket>`, khi chuyển chính packet ra chỗ dùng ngoài callback, cần ownership riêng (ví dụ `retain()`/`retainedDuplicate()` nếu API phù hợp), và bên nhận phải release.
- Khi phản hồi UDP, tạo một `DatagramPacket` outbound mới với nội dung do ứng dụng sở hữu rồi bàn giao cho `writeAndFlush`; không release buffer outbound ngay sau write.

`ByteBufHolder` có thể còn xuất hiện trong message HTTP/WebSocket hoặc codec tự định nghĩa. **Đừng bỏ qua reference counting chỉ vì message không có kiểu tĩnh là `ByteBuf`.**

### 12.2. TCP decoder và TLS cũng có ownership

`ByteToMessageDecoder` thường tự quản lý cumulation và input fragment. Khi decoder tạo frame bằng `readRetainedSlice(...)` rồi `out.add(frame)`, quyền của frame được bàn giao cho downstream; decoder không tự release frame đã xuất.

`SslHandler` quản lý các buffer phục vụ mã hóa/giải mã và handshake theo hợp đồng của handler; ứng dụng không được can thiệp reference count vào những buffer nội bộ đó. Khi dùng custom TLS/codec handler, hiểu chính xác object nào do bạn tạo và object nào framework quản lý.

## 13. Các nhánh exception, cancel và shutdown thường gây leak

Những lỗi memory không chỉ xảy ra ở đường xử lý bình thường:

| Tình huống | Sai lầm | Hợp đồng cleanup đúng |
|---|---|---|
| Worker queue từ chối nhận retained buffer | Bỏ qua lỗi enqueue | Caller release quyền chưa bàn giao |
| Worker chạy nhưng `parse` ném exception | Không có `finally` | Worker release quyền của nó trong `finally` |
| Worker task bị hủy trước khi chạy | Tin rằng `finally` của task sẽ chạy | Owner quản lý task canceled phải release |
| Channel đóng trước khi Future hoàn tất | Callback vẫn đọc `ByteBuf` đã write | Lưu metadata/retain riêng trước bàn giao; không dùng reference cũ |
| Outbound handler drop message | Không release và không fail promise | `ReferenceCountUtil.release(msg)` + `promise.tryFailure(...)` |
| Outbound handler forward message | Release trong `finally` | Không release quyền đã chuyển qua `ctx.write` |
| Decoder sinh frame bằng retained slice | Vừa `out.add(frame)` vừa `frame.release()` | Downstream nhận quyền và release sau |
| Decoder parse lỗi trước khi bàn giao | Quên release buffer tự tạo | Release buffer vẫn còn thuộc decoder |
| Client reconnect | Registry cũ giữ buffer/session | Xóa state theo Channel cụ thể, cleanup một lần |
| Server shutdown | Chỉ đóng listener | Drain/close children, queue, timer, executor và tài nguyên sở hữu |

### 13.1. Không dựa vào try/finally một cách máy móc

Sai:

~~~java
ByteBuf buf = ctx.alloc().buffer();
try {
    prepare(buf);
    ctx.writeAndFlush(buf);
} finally {
    buf.release(); // Có thể double release sau khi đã bàn giao.
}
~~~

Đúng là cần phân biệt hai giai đoạn:

~~~java
ByteBuf buf = ctx.alloc().buffer();
boolean handedOff = false;

try {
    prepare(buf); // Có thể ném lỗi, ownership vẫn của caller.
    ctx.writeAndFlush(buf);
    handedOff = true;
} finally {
    if (!handedOff) {
        // Chỉ release khi code chắc chắn chưa chuyển quyền.
        // Nếu API ném lỗi sau khi đã nhận ownership thì cần
        // dựa vào hợp đồng API, không suy diễn từ exception.
        buf.release();
    }
}
~~~

Đây là mẫu **minh họa chuyển quyền**; ý nghĩa của `handedOff` phụ thuộc việc API gọi có bảo đảm ranh giới nhận ownership rõ ràng. Nếu một API có thể vừa nhận quyền vừa ném đồng bộ, hãy dùng interface wrapper với kết quả accept/reject tường minh hoặc thiết kế lại thay vì release theo phỏng đoán.

### 13.2. Cẩn thận với rejected handler chain

Một custom outbound handler có thể tự từ chối vì quota:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {

    if (tooManyPendingBytes(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalStateException("Outbound quota exceeded")
        );
        return;
    }

    ctx.write(msg, promise);
}
~~~

Trong nhánh reject, handler đang giữ `msg` và phải release. Trong nhánh forward, nó đã chuyển ownership sang handler tiếp theo; không release nữa. Không tự `setSuccess` trước khi transport hoàn tất thao tác ghi.

## 14. Kiểm thử use-after-release và ownership với EmbeddedChannel

`EmbeddedChannel` cho phép chạy handler/pipeline trên môi trường giả lập, kiểm tra release và reference count mà không cần mở TCP socket. Các ví dụ sau dùng JUnit 5 và Netty 4.1.x.

### 14.1. Test 1 — Auto-release sau channelRead0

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
    void simpleInboundHandlerReleasesConsumedBuffer() {
        AtomicInteger observedBytes = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    observedBytes.set(msg.readableBytes());
                    // Không giữ ByteBuf sau callback.
                }
            }
        );

        ByteBuf input =
            Unpooled.wrappedBuffer(new byte[] {1, 2, 3, 4});

        try {
            channel.writeInbound(input);

            assertEquals(4, observedBytes.get());
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test cho biết handler tiêu thụ inbound message và `autoRelease` giải phóng reference. Không có nghĩa ta nên cố đọc `input.readByte()` sau khi test đã kiểm tra `refCnt=0`.

### 14.2. Test 2 — Retained view còn sống khi nguồn trả quyền

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class RetainedViewTest {
    @Test
    void retainedSliceOwnsAnAdditionalReference() {
        ByteBuf original =
            Unpooled.wrappedBuffer(new byte[] {10, 20, 30, 40});

        ByteBuf view = original.retainedSlice(1, 2);

        assertEquals(2, original.refCnt());

        // Trả quyền original; view vẫn giữ một quyền.
        original.release();

        try {
            assertEquals(1, view.refCnt());
            assertEquals(2, view.readableBytes());
            assertEquals(20, view.readUnsignedByte());
            assertEquals(30, view.readUnsignedByte());
        } finally {
            view.release();
        }

        assertEquals(0, view.refCnt());

        // KHÔNG tiếp tục dùng view hay original sau release.
    }
}
~~~

Reference count chung ban đầu là 1, sau retained slice thành 2, sau original release còn 1 và sau view release về 0. Test minh họa **lifetime**, không khuyến khích truy cập original sau khi đã trả quyền của nó.

### 14.3. Test 3 — Handler giữ một quyền riêng sau callback

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class RetainAcrossCallbackTest {
    static final class CapturingHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        ByteBuf retained;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {
            retained = msg.retainedDuplicate();
        }
    }

    @Test
    void separatelyRetainedViewSurvivesAutoRelease() {
        CapturingHandler handler = new CapturingHandler();
        EmbeddedChannel channel = new EmbeddedChannel(handler);

        ByteBuf input =
            Unpooled.wrappedBuffer(new byte[] {7, 8, 9});

        try {
            channel.writeInbound(input);

            // Auto-release trả một quyền, handler giữ quyền còn lại.
            assertEquals(1, handler.retained.refCnt());
            assertEquals(7, handler.retained.readUnsignedByte());
            assertEquals(8, handler.retained.readUnsignedByte());
            assertEquals(9, handler.retained.readUnsignedByte());
        } finally {
            if (handler.retained != null) {
                handler.retained.release();
                handler.retained = null;
            }
            channel.finishAndReleaseAll();
        }

        assertEquals(0, input.refCnt());
    }
}
~~~

Trong mã production, không lưu retained buffer vào field handler dùng chung cho nhiều Channel; dùng per-Channel state hoặc một task với ownership/cancel policy rõ ràng. Test chỉ kiểm tra vòng đời view. Nếu buffer giữ trong field nhiều lần, cần release view cũ trước khi thay hoặc thiết kế queue/owner riêng.

### 14.4. Test 4 — Buffer đã bàn giao outbound không thuộc caller

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class OutboundOwnershipTest {
    @Test
    void testOwnsBufferOnlyAfterReadingOutboundQueue() {
        EmbeddedChannel channel = new EmbeddedChannel();

        try {
            ByteBuf source =
                Unpooled.wrappedBuffer(new byte[] {4, 5, 6});

            channel.writeOutbound(source);

            // Không chạm lại source sau khi bàn giao.
            ByteBuf received = channel.readOutbound();

            try {
                // readOutbound bàn giao buffer từ queue về test.
                assertNotNull(received);
                assertEquals(3, received.readableBytes());
                assertEquals(4, received.readUnsignedByte());
            } finally {
                if (received != null) {
                    received.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel` có thể giữ chính object gốc trong outbound queue. Khi `readOutbound()` trả về, test **nhận quyền sở hữu** object ấy; đây là ranh giới mới cho phép đọc rồi release. Việc hai biến có thể trỏ tới cùng object không cho phép đọc ở một thời điểm bất kỳ.

### 14.5. Bài test lỗi không nên biến thành hành vi production

Có thể tạo test kỳ vọng `IllegalReferenceCountException` sau `release()` để minh họa Netty phát hiện reference count sai trên implementation cụ thể. Nhưng **đừng thiết kế code production dựa trên việc exception nhất định luôn xảy ra**: một số thao tác không kiểm tra ref count ở mọi thời điểm, còn pooled memory có thể bị tái sử dụng. Tiêu chí chính cần test là số lần release, ownership và kết quả message trước khi release.

## 15. Phân biệt lỗi use-after-release với những vấn đề khác

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| `IllegalReferenceCountException: refCnt: 0` | Truy cập sau release hoặc release quá nhiều | Tìm chỗ auto-release, forward, writeAndFlush và duplicate |
| `refCnt()` không về 0 khi hết việc | Leak do giữ retained buffer mà quên release | Audit mỗi `retain()/retained*()` và đường cancel/shutdown |
| Thỉnh thoảng dữ liệu payload bị biến đổi | Hai owner mutate chung content hoặc reuse pooled memory | Xem `slice/duplicate`, thread ownership, thời điểm release |
| Worker đọc dữ liệu sai khi server tải cao | Offload `msg` nhưng auto-release sau callback | Copy payload hoặc retain + release trên worker |
| Ghi response khiến client nhận frame hỏng | Sửa ByteBuf sau `writeAndFlush` | Tạo payload bất biến trước bàn giao |
| Đóng Channel rồi memory vẫn tăng | Queue riêng giữ ByteBuf, task/timer chưa dọn | Kiểm tra pending tasks/queues, cleanup owner |
| Handler đôi lúc trả đúng, đôi lúc crash | Race về quyền sử dụng hoặc ref count | Tạo test concurrency, thêm tracing ownership |
| Lỗi xuất hiện sau thêm codec mới | Handler mới tự release input đã forward hoặc quên retain | Kiểm tra hợp đồng `MessageTo*Encoder/Decoder` |
| Chỉ xảy ra với direct/pooled buffer | Lifetime bị rút ngắn hoặc memory reuse lộ lỗi | Dùng leak detection và bài test ownership |
| Auto-release làm refCnt về 0 sớm | Giữ message qua callback mà không tạo quyền riêng | Dùng `retainedDuplicate`, `copy` hoặc snapshot dữ liệu |

### 15.1. Dùng leak detector để phát hiện leak, không phải để thay ownership

Netty có `ResourceLeakDetector`. Trong môi trường phát triển/kiểm thử có thể tăng mức phát hiện leak (ví dụ `ADVANCED` hoặc `PARANOID` tùy mức chi phí chấp nhận). Các mức chi tiết cao tốn CPU và bộ nhớ hơn; không bật mức nặng liên tục trên production mà chưa đo tác động.

Có thể cấu hình bằng API:

~~~java
ResourceLeakDetector.setLevel(
    ResourceLeakDetector.Level.ADVANCED
);
~~~

Cần import `io.netty.util.ResourceLeakDetector`. Thiết lập ở giai đoạn khởi động trước khi workload tạo nhiều buffers. Không cần áp dụng ngay cho mọi môi trường; luôn phối hợp leak detector với unit/integration tests và metrics direct memory.

**Giới hạn:** leak detector giúp tìm vùng nhớ **không được release**, nhưng không bảo đảm phát hiện mọi trường hợp **truy cập sau khi mất ownership** khi refCnt vẫn còn dương. Ownership là quy tắc thiết kế cần được kiểm tra bằng code review và test, không chỉ một thông báo leak.

### 15.2. Không dùng safeRelease để che bug

`ReferenceCountUtil.safeRelease(...)` có thể hữu ích trong một số đường cleanup phòng thủ vì nó xử lý/log những lỗi release, nhưng **không** thay thế việc xác định ai đang giữ quyền. Nếu code cần `safeRelease` ở mọi nơi để “không crash”, khả năng cao hợp đồng ownership chưa rõ.

### 15.3. Quan sát mà không giữ dữ liệu quá lâu

Nên đo:

- Số request/frame đang pending và kích thước queue theo Channel;
- Số ByteBuf hoặc byte thuộc queue do ứng dụng quản lý;
- Số task async được chấp nhận, bị từ chối, bị hủy;
- Error counts: `IllegalReferenceCountException`, decoder errors, write failures;
- Direct memory usage, allocator pressure, pending outbound bytes;
- Thời gian giữ retained buffer và tỉ lệ các đường cleanup.

Không log payload nhạy cảm chỉ để debug ref count. Nếu cần dấu vết ownership, log các **event ownership** (create, retain, handoff, release) với thông tin hạn chế; tránh I/O log blocking ngay trên EventLoop.

## 16. Checklist code review: xác định người chịu trách nhiệm

Một reviewer có thể đi dọc các điểm chuyển quyền:

| Điểm trong code | Câu hỏi cần trả lời |
|---|---|
| `ctx.alloc().buffer(...)` | Ai release nếu method thất bại trước khi write? |
| `channelRead0(ctx,msg)` | Handler có auto-release không? Có giữ `msg` sau callback không? |
| `ctx.fireChannelRead(msg)` | Có code nào còn chạm `msg` sau forward không? |
| `ctx.writeAndFlush(buf)` | Có `buf.release()`, mutate hoặc đọc metadata sau bàn giao không? |
| `msg.retain()` / `retainedDuplicate()` | Quyền mới thuộc ai, release ở đâu kể cả cancel? |
| `slice/readSlice/duplicate` | View có quyền sống riêng không? Parent có thể release trước không? |
| `businessPool.execute(task)` | Bị reject có release không? Task chưa chạy khi shutdown thì sao? |
| `channelInactive` | Queue/timer/retained buffers có cleanup idempotent không? |
| `ByteToMessageDecoder.out.add(frame)` | Decoder còn release frame đã bàn giao không? |
| `DatagramPacket.content()` | Packet bị auto-release nhưng code vẫn giữ content không? |
| Custom outbound handler | Nếu drop thì fail promise và release message chứ? |
| Thao tác nhiều thread | Có owner data rõ và không mutate chung buffer không? |

Từ đó có thể đặt quy ước coding nội bộ:

1. **Ai tạo hoặc nhận quyền phải release, trừ khi chuyển ownership thành công.**
2. **Bàn giao xong thì tham chiếu cũ coi như không còn được sử dụng.**
3. **Muốn giữ lại thì tạo quyền mới trước bàn giao; muốn dữ liệu độc lập thì copy.**
4. **Mọi đường lỗi, timeout, cancel, disconnect và shutdown đều phải có cleanup.**
5. **Không dùng `refCnt()>0` để hợp thức hóa một thao tác đã vi phạm ownership.**

## 17. Bài tập thực hành

### Bài tập 1 — Xác định ai release

Xét các tình huống sau, hãy ghi **owner trước**, **owner sau** và **ai release**:

1. `Unpooled.buffer()` trong một method dùng nội bộ rồi return.
2. `ctx.fireChannelRead(msg)` từ `ChannelInboundHandlerAdapter`.
3. `ctx.writeAndFlush(buf)` sau khi ứng dụng tạo buffer.
4. `msg.retainedDuplicate()` trước khi gửi view sang worker.
5. `SimpleChannelInboundHandler<ByteBuf>` đọc xong trong `channelRead0`.
6. `DatagramPacket` nhận trong handler auto-release.
7. `EmbeddedChannel.readOutbound()` trả buffer cho test.

### Bài tập 2 — Sửa lỗi callback sử dụng buffer đã release

Cho:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    pool.execute(() -> {
        int command = msg.readInt();
        process(command);
    });
}
~~~

Hãy sửa theo hai hướng: (a) đọc/copy primitive trước khi offload, (b) tạo retained view và release trong task. Phải mô tả cách xử lý khi pool từ chối task hoặc hủy task khi shutdown.

### Bài tập 3 — Tìm lỗi double-release

Cho:

~~~java
ByteBuf buf = ctx.alloc().buffer();
try {
    buf.writeBytes(payload);
    ctx.writeAndFlush(buf);
} finally {
    buf.release();
}
~~~

Giải thích vì sao `finally` không luôn đúng. Thiết kế lại theo một ranh giới ownership có thể audit được và viết test quan sát buffer không bị double release.

### Bài tập 4 — RetainedSlice và dữ liệu độc lập

Một parent buffer chứa `[10,20,30,40]`. Lấy `slice(1,2)`, `retainedSlice(1,2)` và `copy(1,2)`. So sánh:

- Thay đổi readerIndex của view;
- Release quyền parent;
- Một owner khác sửa byte thứ hai của parent;
- Nghĩa vụ release của mỗi object.

Giải thích vì sao `retainedSlice` tránh release sớm nhưng không tạo nội dung bất biến.

### Bài tập 5 — Echo inbound ByteBuf

Một `SimpleChannelInboundHandler<ByteBuf>` muốn viết lại chính input về socket. Viết phiên bản đúng dùng `msg.retain()` hoặc `msg.retainedDuplicate()`; mô tả tại sao mã `ctx.writeAndFlush(msg)` thiếu retain có thể sai với auto-release.

### Bài tập 6 — UDP packet holder

Một handler nhận `DatagramPacket` và muốn gửi payload sang analytics pool. Hãy viết cách tạo `byte[] snapshot` cùng địa chỉ sender, không giữ `packet` hay `packet.content()` sau callback. Nêu cách bảo đảm không trả lời datagram từ địa chỉ chưa xác thực.

### Bài tập 7 — Worker task bị cancel trước khi chạy

Thiết kế một task wrapper giữ retained `ByteBuf`. Task được đưa vào queue nhưng bị hủy trong shutdown và không chạy `finally`. Hãy mô tả nơi quản lý ownership để giải phóng tài nguyên **đúng một lần**, có thể bằng trạng thái atomic hoặc bằng API queue có cleanup callback rõ ràng.

### Bài tập 8 — Kiểm thử nhiều đường lỗi

Viết bộ JUnit/`EmbeddedChannel` tests cho:

- Auto-release sau `channelRead0`;
- Retained view sống sau parent release;
- Outbound transfer không bị caller release;
- Outbound handler drop message và fail `ChannelPromise`;
- Worker enqueue rejected release buffer;
- Queue bị hủy vẫn release buffer;
- Channel đóng khi còn pending task không dùng session cũ;
- Leak detection ở chế độ test phù hợp.

**Lưu ý:** `EmbeddedChannel` kiểm thử ownership/pipeline, không thay thế integration test với socket thật, TLS, slow-reader và backpressure trên runtime production.

## 18. Checklist tự đánh giá và kết luận

- [ ] Phân biệt **tham chiếu Java**, **reference count** và **quyền sở hữu logic**.
- [ ] Không truy cập buffer sau `release()` hoặc sau khi bàn giao cho component khác.
- [ ] Không suy “`refCnt()>0` thì ai cũng được dùng”.
- [ ] Biết `SimpleChannelInboundHandler` auto-release message được nhận theo mặc định.
- [ ] Trong `ChannelInboundHandlerAdapter`, chọn **forward hoặc release**, không cả hai.
- [ ] Không sửa, đọc hay release buffer đã gửi qua `writeAndFlush`.
- [ ] Nếu cần dữ liệu sau bàn giao, snapshot trước hoặc tạo quyền sở hữu độc lập.
- [ ] Hiểu `slice`/`duplicate` không tự tăng ref count; `retainedSlice`/`retainedDuplicate` có nghĩa vụ release.
- [ ] Hiểu retain bảo vệ lifetime, **không** bảo đảm thread safety hoặc immutable content.
- [ ] Không đưa `ByteBuf` sang pool/timer/queue mà thiếu hợp đồng owner/cancel/cleanup.
- [ ] Phân biệt `ByteBuf` và `ByteBufHolder` như `DatagramPacket` trong auto-release.
- [ ] Có cleanup khi failure, rejected execution, timeout, cancel, disconnect và shutdown.
- [ ] Dùng `EmbeddedChannel` để kiểm thử transfer/release và test socket thật khi cần.
- [ ] Không dùng leak detector hay `safeRelease` để che bug ownership.
- [ ] Giữ mọi callback ngắn trên `EventLoop` và áp dụng backpressure khi cần.

**Kết luận:** An toàn với `ByteBuf` không chỉ là “nhớ gọi `release()`”, mà là **quản lý ranh giới ownership**. Khi code đã `fireChannelRead`, `writeAndFlush` hoặc giao buffer cho một owner khác, **không tiếp tục truy cập tham chiếu cũ**. Khi cần giữ dữ liệu, tạo một retained view với nghĩa vụ release rõ ràng hoặc một bản copy độc lập. Thiết kế đúng phải bao phủ đường thành công, lỗi, timeout, hủy và shutdown, vì use-after-release và leak thường xuất hiện chính ở những đường hiếm gặp ấy.
