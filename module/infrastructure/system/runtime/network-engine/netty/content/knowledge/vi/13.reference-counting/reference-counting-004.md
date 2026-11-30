# Quyền sở hữu sau khi chuyển tiếp hoặc ghi thông điệp

> **Chương:** Quản lý tham chiếu  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một `ByteBuf` được truyền vào `channelRead(...)` không nhất thiết thuộc về handler đó mãi mãi. Ngay khi handler gọi `ctx.fireChannelRead(msg)`, quyền **xử lý** message được chuyển sang inbound handler tiếp theo; khi gọi `ctx.writeAndFlush(msg)`, message được giao cho outbound pipeline. Từ thời điểm bàn giao, handler gửi **không được tự ý release hoặc tiếp tục sử dụng reference đã giao**. Nếu vẫn cần giữ dữ liệu, handler phải tạo một reference hoặc bản sao riêng **trước khi chuyển giao**.

Đây là nguyên nhân của hai nhóm lỗi khó chẩn đoán trong Netty: **memory leak** do message bị bỏ quên sau khi chặn, và `IllegalReferenceCountException` hoặc dữ liệu sai do release quá sớm hay dùng lại buffer đã giao cho một thao tác bất đồng bộ. Bài này xây dựng một quy ước ownership rõ ràng, từ inbound đến outbound, gồm những trường hợp auto-release, nhiều bên nhận, scheduled task, kết nối đóng và kiểm thử.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `refCnt()`, `retain()`, `release()` và khác biệt giữa reference-counting với Java Garbage Collector.
2. Xác định **chủ sở hữu hiện tại** sau `ctx.fireChannelRead(msg)`, `ctx.write(msg)`, `ctx.writeAndFlush(msg)` và khi outbound handler chặn message.
3. Phân biệt `ChannelInboundHandlerAdapter` với `SimpleChannelInboundHandler<I>` về cơ chế tự release.
4. Chọn đúng `retain()`, `retainedDuplicate()`, `retainedSlice()`, `copy()` khi dùng cùng dữ liệu ở nhiều nơi.
5. Áp dụng ownership cho `ByteBufHolder` như `DatagramPacket` hoặc `HttpContent` và các encoder/decoder.
6. Thiết kế bàn giao sang tác vụ bất đồng bộ, xử lý nhánh reject/cancel/close mà không leak hoặc double-release.
7. Kiểm thử thành công, từ chối ghi và thời điểm giải phóng bằng `EmbeddedChannel`.

## 2. Mô hình ownership: ai đang có nghĩa vụ giải phóng?

`ByteBuf` có thể dùng **heap** hoặc **direct memory**. Reference counting giúp Netty biết khi nào có thể thu hồi vùng nhớ được quản lý; nó không được thay thế bằng việc chờ Garbage Collector thu gom object Java. Một buffer reference-counted mới thường bắt đầu với `refCnt()==1`.

~~~text
Tạo ByteBuf:        refCnt = 1   (một quyền sở hữu)
retain():          refCnt = 2   (thêm một quyền sở hữu)
release():         refCnt = 1   (trả một quyền sở hữu)
release():         refCnt = 0   (vùng nhớ không còn sử dụng hợp lệ)
truy cập sau đó:    KHÔNG HỢP LỆ
~~~

| API | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `buf.refCnt()` | Số reference còn được giữ theo bộ đếm của vùng nhớ. | Dùng khi debug/test; không nên viết business logic phụ thuộc con số thay đổi bởi thread khác. |
| `buf.retain()` | Tăng số reference còn sống; trả lại buffer. | Chỉ gọi khi cần sở hữu thêm một reference, không phải để sửa lỗi leak một cách tùy tiện. |
| `buf.release()` | Trả một reference; trả `true` khi việc release làm bộ đếm về 0. | Không gọi nhiều hơn số reference thực sự sở hữu. |
| `ReferenceCountUtil.retain(msg)` | Thao tác retain khi đối tượng có reference counting; với loại khác áp dụng ngữ nghĩa tiện ích. | Hữu ích khi message type tổng quát `Object`. |
| `ReferenceCountUtil.release(msg)` | Thao tác release có điều kiện đối với message reference-counted. | Thường dùng trong handler nhận nhiều loại message hoặc nhánh từ chối outbound. |
| `ReferenceCountUtil.touch(msg, hint)` | Đánh dấu gợi ý truy vết leak trên đối tượng hỗ trợ. | Không tăng/giảm reference count và không thay thế release. |

**Ownership là hợp đồng**, không phải biến Java: mỗi nơi nhận trách nhiệm xử lý message hoặc phải bàn giao tiếp cho nơi khác, hoặc phải giải phóng reference mình đang giữ. Một `ByteBuf` có `refCnt()==2` nhưng không ai biết **ai phải release hai quyền sở hữu** vẫn có thể leak.

### Ba động tác nền tảng

| Hành động | Kết quả đối với trách nhiệm ownership |
| --- | --- |
| **Consume and release** | Handler dùng xong rồi release reference của chính mình. |
| **Forward / hand off** | Handler giao message đi; bên nhận tiếp theo chịu trách nhiệm xử lý hoặc bàn giao tiếp. **Không release lại reference đã chuyển đi.** |
| **Retain / copy before handoff** | Handler có một reference hoặc bản sao riêng để dùng sau khi đã giao reference khác cho nơi nhận. |

~~~mermaid
flowchart LR
    S["Inbound ByteBuf<br/>1 ownership"] --> H{"Handler xử lý"}
    H -->|Consume| R["Xử lý + release"]
    H -->|Forward| N["ctx.fireChannelRead(msg)<br/>handler sau quản lý"]
    H -->|Outbound| W["ctx.writeAndFlush(msg)<br/>outbound pipeline quản lý"]
    H -->|Cần giữ thêm| T["retain hoặc copy TRƯỚC"]
    T --> N
    T --> W
~~~

**Quan trọng:** sơ đồ thể hiện **chuyển quyền xử lý**, không có nghĩa `fireChannelRead` hoặc `writeAndFlush` sẽ tự tăng bộ đếm. Khi chỉ bàn giao một reference thì `refCnt` thường **không tăng** tại điểm bàn giao.

## 3. Bảng quyết định: sau khi chuyển tiếp hoặc ghi, ai release?

| Tình huống | Mã xử lý | Ai release reference đã chuyển? | Bên gửi còn được dùng cùng reference? |
| --- | --- | --- | --- |
| Inbound handler chỉ quan sát | `ctx.fireChannelRead(msg)` | Downstream handler / đầu cuối pipeline theo contract. | **Không**. |
| Handler tiêu thụ inbound, không forward | `ReferenceCountUtil.release(msg)` | Chính handler hiện tại. | Không, sau release về 0. |
| Handler echo inbound bằng outbound pipeline | `ctx.writeAndFlush(msg)` | Outbound pipeline / transport sau khi nhận ownership. | **Không**. |
| Handler gửi nhiều lần cùng dữ liệu | Tạo retained reference hoặc copy cho **mỗi** lần handoff. | Mỗi consumer trả reference được giao; bên tạo trả reference giữ riêng. | Có, **chỉ** nếu còn reference/instance riêng hợp lệ và không truy cập đồng thời thiếu an toàn. |
| `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release | `ctx.writeAndFlush(msg.retain())` | Handler base trả inbound ref; outbound trả retained ref. | Không dùng lại sau callback nếu không giữ reference riêng. |
| Outbound handler từ chối message, không forward | `ReferenceCountUtil.release(msg); promise.tryFailure(cause);` | Chính outbound handler từ chối. | Không. |
| Outbound handler forward | `ctx.write(msg, promise)` | Outbound handler trước / transport. | Không release hoặc hoàn tất promise tùy tiện. |
| Worker bất đồng bộ cần dùng dữ liệu sau callback | `msg.copy()` hoặc `msg.retain()` trước khi submit. | Worker release **reference riêng** trong mọi nhánh. | Callback chỉ có thể dùng reference mà nó vẫn sở hữu. |
| `EmbeddedChannel.readOutbound()` | Test lấy `ByteBuf` khỏi outbound queue. | **Test** trở thành bên sở hữu và phải release. | Channel không release thay message đã bị lấy ra. |

Chỉ nên nói “Netty sẽ release” khi message đã **được bàn giao đúng cho một thành phần Netty có hợp đồng xử lý phù hợp**. Nếu tự viết handler bỏ dở message thì **Netty không tự đoán** rằng handler đó muốn release.

## 4. Inbound: fireChannelRead chuyển ownership đi đâu?

`ChannelInboundHandlerAdapter.channelRead(...)` mặc định chuyển tiếp message. Khi override, handler phải chọn **forward**, **consume** hoặc **giữ lại bằng một ownership rõ ràng**.

### Mẫu đúng: chỉ đọc metadata rồi forward

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ObserveInbound extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf data = (ByteBuf) msg;
            System.out.println("Readable bytes: " + data.readableBytes());
        }
        ctx.fireChannelRead(msg); // Handoff; không release msg sau đây.
    }
}
~~~

`ctx.fireChannelRead(msg)` đi tiếp qua các **inbound context phía sau**. Nó không hứa rằng message đã được xử lý nghiệp vụ hoặc được giải phóng ngay khi lời gọi trả về: downstream có thể giữ để xử lý sau theo đúng hợp đồng. Điều người forward biết chắc là **mình không còn sở hữu reference đã giao**.

### Mẫu sai: forward rồi release lại

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // SAI: release reference đã giao đi.
}
~~~

Đường xử lý phía sau có thể giữ message để decode, ghi ra socket hoặc xử lý async. Nếu một handler upstream release thêm, downstream có thể gặp `IllegalReferenceCountException`, đọc dữ liệu không còn hợp lệ hoặc double-release. Không “chữa” bằng cách thêm `retain()` bừa bãi; hãy sửa **phạm vi ownership**.

### Mẫu đúng: consume và tự release

~~~java
import io.netty.util.ReferenceCountUtil;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        // Xử lý toàn bộ msg tại đây; KHÔNG forward.
        handleMessage(msg); // Hàm do ứng dụng cung cấp.
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

Nếu handler không xử lý được mọi kiểu message, hãy forward kiểu chưa nhận thay vì âm thầm release. Nếu handler tạo **message mới** gửi downstream, phải xác định rõ ownership của message cũ và message mới độc lập.

## 5. SimpleChannelInboundHandler: auto-release thay đổi phép tính

`SimpleChannelInboundHandler<I>` giúp xử lý inbound message của một kiểu. Theo mặc định nó **auto-release** message đã được chấp nhận sau khi `channelRead0(...)` kết thúc. Đó là điểm khác biệt quan trọng với `ChannelInboundHandlerAdapter`.

### Echo sai: gửi msg mà không retain

~~~java
final class WrongEcho extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.writeAndFlush(msg); // SAI theo ownership của auto-release.
        // Cuối callback, base class còn auto-release msg.
    }
}
~~~

Một reference được giao cho outbound rồi bị auto-release thêm ở cuối callback; khi outbound chưa hoàn tất việc dùng message, buffer có thể hết reference hoặc bị release lặp. Đừng suy rằng `writeAndFlush` luôn đồng bộ đã gửi xong trước khi `channelRead0` trả về.

### Echo đúng: dành một reference cho outbound

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class RetainingEcho extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

| Thời điểm | `refCnt` điển hình | Ai đang có trách nhiệm? |
| --- | --- | --- |
| Trước `channelRead0` | 1 | Inbound handler. |
| Sau `msg.retain()` | 2 | Inbound ownership + outbound ownership mới. |
| Sau `ctx.writeAndFlush(...)` | 2 (có thể thay đổi khi I/O xử lý) | Reference outbound đã được giao cho pipeline. |
| Sau auto-release ở cuối callback | 1 (nếu outbound chưa release) | Outbound pipeline. |
| Sau khi outbound hoàn tất giải phóng | 0 | Không còn ai được truy cập buffer. |

Bảng là **diễn tiến khái niệm**: outbound có thể hoàn tất hoặc thất bại rất nhanh, nên không phụ thuộc vào đúng giá trị `refCnt` tại mỗi dòng khi chạy đồng thời. Bất biến là **mỗi quyền sở hữu được release đúng một lần**.

### Nếu muốn tự quản lý release

Có constructor `SimpleChannelInboundHandler(boolean autoRelease)` hoặc dạng phù hợp với matcher để tắt auto-release. Khi `autoRelease=false`, người viết handler **tự chịu trách nhiệm** forward hoặc release message được chấp nhận. Đừng tắt cơ chế chỉ để né lỗi; nhiều handler giữ mặc định và `retain()` khi handoff là cách dễ hiểu hơn.

## 6. Outbound: write và flush chuyển ownership thế nào?

`ctx.write(msg)` là yêu cầu ghi bất đồng bộ; `flush` điều khiển đẩy các write pending qua outbound pipeline. `ctx.writeAndFlush(msg)` kết hợp cả hai. **Việc bàn giao ownership xảy ra khi đưa message vào đường ghi**, không phải khi future báo success.

~~~java
// Trong handler có msg thuộc quyền sở hữu hiện tại:
ChannelFuture write = ctx.writeAndFlush(msg);
// Từ đây không release msg, không tiếp tục mutate/read nếu không giữ
// reference hoặc bản sao riêng hợp lệ từ trước.
write.addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("Write failure: " + future.cause());
    }
});
~~~

`ChannelFuture` mô tả trạng thái **thao tác ghi được Netty quản lý**, không chứng minh peer đã đọc, giải mã hoặc commit request. **Write failure cũng không tự trả quyền sở hữu message về cho code gọi**; đừng release lần nữa trong listener khi reference đã được giao cho Netty.

### Sai: tự release ngay sau write

~~~java
ctx.writeAndFlush(msg);
ReferenceCountUtil.release(msg); // SAI: ownership đã chuyển.
~~~

### Sai: release trong listener của writeFuture

~~~java
ChannelFuture f = ctx.writeAndFlush(msg);
f.addListener(done -> ReferenceCountUtil.release(msg)); // SAI.
~~~

Trong hai mẫu này, outbound pipeline có trách nhiệm release reference nhận được. Listener chỉ nên ghi nhận kết quả, đóng kết nối theo chính sách hoặc hoàn tất **state ứng dụng độc lập**. Nếu ứng dụng cố ý giữ **một reference bổ sung** cho mục đích khác, nó phải quản lý reference đó riêng và giải phóng đúng một lần, không nhầm với reference đã giao cho write.

## 7. Outbound handler: forward thì bàn giao, chặn thì release và fail promise

Outbound handler nhận `msg` cùng `ChannelPromise`. Nó phải **chuyển tiếp**, hoặc **tự xử lý và hoàn tất promise**, hoặc **từ chối và dọn message**.

### Chuyển tiếp đúng

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

final class OutboundObserver extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        System.out.println("Outbound type=" + msg.getClass().getSimpleName());
        ctx.write(msg, promise); // Chuyển cả msg và promise.
    }
}
~~~

Sau `ctx.write(msg, promise)`, handler này **không** release message và **không** tự `promise.setSuccess()`: đường ghi phía trước/transport sẽ quyết định completion.

### Từ chối đúng

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class RejectOversizeOutbound extends ChannelOutboundHandlerAdapter {
    private static final int MAX_BYTES = 4096;

    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {
            ReferenceCountUtil.release(msg); // Không forward => tự dọn.
            promise.tryFailure(new IllegalArgumentException(
                "Message exceeds " + MAX_BYTES + " bytes"));
            return;
        }
        ctx.write(msg, promise);
    }
}
~~~

Nếu chỉ `return` mà không forward/release, buffer có thể leak và `ChannelPromise` có thể không bao giờ complete. Nếu release rồi vẫn forward thì downstream nhận buffer không hợp lệ. Nếu fail promise rồi vẫn forward cùng request, promise có thể đã terminal trước khi transport ghi xong.

**Thứ tự handler:** outbound event đi từ vị trí phát lệnh về `HEAD`; nếu `RejectOversizeOutbound` nằm sau vị trí gọi `ctx.writeAndFlush`, nó có thể **không được gọi**. Kiểm tra pipeline và kiểu message tại điểm đặt filter: một `StringEncoder` có thể biến String thành ByteBuf trước hoặc sau filter tùy thứ tự.

## 8. Nhiều nơi nhận cùng một buffer: retain hoặc copy *trước* mọi handoff

Giả sử cần gửi cùng một payload tới hai Channel. **Không** đưa cùng một reference vào hai write mà không cấp quyền sở hữu riêng:

~~~java
// SAI: cùng một ownership bị giao cho hai outbound paths.
channelA.writeAndFlush(payload);
channelB.writeAndFlush(payload);
~~~

Cách làm rõ ràng khi nội dung buffer là **bất biến trong suốt hai lần ghi**:

~~~java
// payload thuộc quyền sở hữu caller, refCnt ban đầu thường bằng 1.
ByteBuf toA = payload.retainedDuplicate(); // Thêm một quyền sở hữu.
ByteBuf toB = payload.retainedDuplicate(); // Thêm một quyền sở hữu.

payload.release();           // Caller trả reference gốc.
channelA.writeAndFlush(toA); // Ownership toA chuyển sang outbound A.
channelB.writeAndFlush(toB); // Ownership toB chuyển sang outbound B.
~~~

Đoạn này minh họa **happy path**: code production phải xử lý trường hợp lỗi giữa các bước tạo bản xem và submit, release reference chưa giao. `retainedDuplicate()` cho hai buffer có **reader/writer indexes độc lập**, nhưng chúng **chia sẻ nội dung bộ nhớ**. Không mutate bytes ở vùng nhớ chung trong khi bất kỳ bên nhận nào đang ghi/đọc.

Nếu yêu cầu mỗi bên có dữ liệu có thể thay đổi độc lập, dùng `payload.copy()` để tạo **vùng nhớ riêng** thay vì dùng retained duplicate. Chi phí là cấp phát và copy bytes.

## 9. duplicate, slice, retainedSlice, retainedDuplicate và copy

Một nguồn lỗi ownership thường gặp là **nhầm view dùng chung reference count với một reference được retain thêm**.

| API | Chia sẻ nội dung với nguồn? | Tăng reference count? | Index/offset | Khi nào dùng |
| --- | --- | --- | --- | --- |
| `buf.duplicate()` | **Có** | **Không** | Reader/writer index của view độc lập. | Xem cùng bytes trong **cùng khoảng lifetime**, không tạo quyền sở hữu độc lập. |
| `buf.retainedDuplicate()` | Có | **Có** | Reader/writer index độc lập. | Bàn giao bản xem cho consumer khác và giữ lifetime riêng. |
| `buf.slice(index, length)` | Có | **Không** | View trên một vùng dữ liệu con, index theo slice. | Xử lý đồng bộ khi chủ sở hữu gốc còn sống. |
| `buf.retainedSlice(index, length)` | Có | **Có** | View theo vùng con. | Chuyển một phần message sang consumer riêng. |
| `buf.readSlice(length)` | Có | **Không** | Tạo slice và dịch readerIndex của nguồn. | Parse đồng bộ trong cùng ownership. |
| `buf.readRetainedSlice(length)` | Có | **Có** | Tạo retained slice và dịch readerIndex của nguồn. | Parser cần giao một frame con cho handler khác. |
| `buf.copy()` | **Không**, bộ nhớ độc lập | Buffer mới có ownership riêng | Dữ liệu được sao chép. | Cần độc lập lifetime **và** độc lập nội dung; chấp nhận tốn copy. |

Các view dùng chung vùng nhớ cũng **chia sẻ cơ chế reference counting của vùng nhớ đó**. Một lời gọi `duplicate()` không tăng bộ đếm; không thể release `buf` rồi vẫn tiếp tục dùng view như một buffer độc lập.

~~~java
ByteBuf source = Unpooled.copiedBuffer("abcdef", StandardCharsets.UTF_8);

ByteBuf borrowed = source.slice(0, 3);          // Không retain.
ByteBuf owned = source.retainedSlice(3, 3);     // Thêm một reference.

source.release();  // Borrowed không có lifetime riêng; đừng dùng nữa.
try {
    System.out.println(owned.toString(StandardCharsets.UTF_8)); // "def"
} finally {
    owned.release(); // Trả reference của retained slice.
}
~~~

Trong đoạn mã này `borrowed` chỉ minh họa view **không sở hữu reference riêng**. Sau khi `source.release()`, bộ đếm vùng nhớ vẫn có thể lớn hơn 0 vì `owned` đã retain; tuy nhiên, quyền sử dụng `borrowed` **không được tự động gia hạn**: người tạo view chưa được cấp ownership riêng cho nó.

**Đừng nhầm memory safety với thread safety:** `retain()` chỉ bảo đảm lifetime, **không** đồng bộ thao tác thay đổi bytes, readerIndex, writerIndex hoặc metadata khác. Nếu hai thread cần tự do sửa dữ liệu, copy hoặc thiết kế immutable handoff; nếu chỉ đọc shared memory, cũng phải bảo đảm không thread nào còn ghi cùng vùng bytes.

## 10. Async handoff: buffer có thể bị auto-release trước khi worker chạy

Trong `SimpleChannelInboundHandler<ByteBuf>`, callback `channelRead0` sẽ trả về trước khi một worker khác nhận task. Nếu worker giữ nguyên tham chiếu `msg` mà không retain/copy, message có thể đã bị auto-release.

### Anti-pattern: giữ msg qua callback

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> process(msg)); // SAI: msg có thể bị release.
}
~~~

### Phương án 1: copy sang dữ liệu Java độc lập

Đây thường là cách dễ kiểm soát nhất khi input có kích thước **được giới hạn**:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;

final class CopyBeforeAsync extends SimpleChannelInboundHandler<ByteBuf> {
    private static final int MAX_INPUT = 8192;
    private final ExecutorService workers;

    CopyBeforeAsync(ExecutorService workers) {
        this.workers = workers;
    }

    private static byte[] calculate(byte[] input) {
        // Minh họa echo dữ liệu độc lập với ByteBuf.
        // Có thể thay bằng công việc ứng dụng phù hợp với worker.
        return input;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        if (msg.readableBytes() > MAX_INPUT) {
            ctx.close();
            return; // Base class vẫn auto-release inbound.
        }

        byte[] copy = new byte[msg.readableBytes()];
        msg.getBytes(msg.readerIndex(), copy); // Không đổi readerIndex.

        try {
            workers.execute(() -> {
                try {
                    byte[] response = calculate(copy); // Hàm ứng dụng.
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive()) {
                            // Phải có outbound encoder phù hợp với byte[].
                            ctx.writeAndFlush(Unpooled.wrappedBuffer(response));
                        }
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // Không còn executor để ghi response; byte[] do GC dọn.
                } catch (RuntimeException failure) {
                    // Ứng dụng chọn chính sách báo lỗi/close thích hợp.
                }
            });
        } catch (RejectedExecutionException tooBusy) {
            ctx.fireExceptionCaught(tooBusy);
        }
    }
}
~~~

Đây là **mẫu handler minh họa** với phép echo byte đơn giản; ứng dụng cung cấp `ExecutorService` được quản lý ở vòng đời service và có thể thay `calculate(...)` bằng công việc thật. Vì worker chỉ giữ `byte[]`, vòng đời inbound `ByteBuf` không bị kéo dài qua callback. Tuy nhiên, copy có chi phí memory/CPU, worker pool cần queue có giới hạn, và ứng dụng phải định nghĩa thứ tự phản hồi nếu một Channel gửi nhiều request đồng thời.

**Lưu ý:** `Unpooled.wrappedBuffer(response)` chỉ được tạo **bên trong nhánh Channel còn active** và giao ngay cho `writeAndFlush`. Nếu tạo ByteBuf trước rồi executor không nhận task, chính code ứng dụng phải release nó. Cách đặt thời điểm tạo như ví dụ giảm rủi ro này.

### Phương án 2: retained reference cho tác vụ cần ByteBuf

Khi cần zero-copy và một worker chỉ đọc dữ liệu, có thể giữ thêm reference:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf workerView = msg.retainedDuplicate();
    try {
        workers.execute(() -> {
            try {
                processReadOnly(workerView); // Không mutate shared bytes.
            } finally {
                workerView.release(); // Worker trả reference của mình.
            }
        });
    } catch (RejectedExecutionException rejected) {
        workerView.release(); // Task chưa được nhận: caller tự dọn.
        ctx.fireExceptionCaught(rejected);
    }
}
~~~

`workers` và `processReadOnly(...)` là thành phần ứng dụng. **Có một rủi ro bổ sung so với phương án copy:** nếu task được **nhận vào queue rồi bị hủy trước khi chạy**, khối `finally` của worker có thể **không bao giờ thực hiện**. Production phải thiết kế cơ chế ownership cho cả **queued-but-never-started**: dọn từng item khi remove/cancel khỏi queue, hoặc gói task trong một đối tượng có cleanup idempotent và trạng thái chuyển quyền rõ ràng.

Vì vậy, `retain()` không phải phương pháp “miễn phí và luôn an toàn” cho async. Nó giảm copy nhưng đòi hỏi quản lý cancellation, worker rejection, Channel close và executor shutdown cẩn thận hơn.

## 11. ByteBufHolder: DatagramPacket và HttpContent

Không phải mọi message reference-counted đều xuất hiện trực tiếp dưới dạng `ByteBuf`. Ví dụ:

- `DatagramPacket` chứa nội dung `ByteBuf` và thông tin địa chỉ gửi/nhận.
- `HttpContent`/`LastHttpContent` chứa `ByteBuf` trong HTTP pipeline.
- Những lớp triển khai `ByteBufHolder` thường có `content()`, `retain()` và `release()`; lifetime của holder và nội dung được liên kết theo contract.

**Forward nguyên holder:** nếu một inbound handler chỉ quan sát, dùng `ctx.fireChannelRead(msg)`, không release thêm. **Tiêu thụ holder:** release holder theo hợp đồng. Đừng đồng thời gọi `packet.release()` và `packet.content().release()` trên **cùng ownership**, vì holder đã giải phóng phần nội dung tương ứng.

Ví dụ UDP echo đúng với `SimpleChannelInboundHandler<DatagramPacket>`:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

final class UdpEcho extends SimpleChannelInboundHandler<DatagramPacket> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                DatagramPacket packet) {
        // packet được base class auto-release sau callback.
        // Tạo holder MỚI với retained reference của content.
        DatagramPacket reply = new DatagramPacket(
            packet.content().retain(),
            packet.sender());
        ctx.writeAndFlush(reply); // Outbound sở hữu reply.
    }
}
~~~

Nếu muốn forward **nguyên holder** sang nơi khác trong `SimpleChannelInboundHandler` mặc định auto-release, phải `packet.retain()` trước khi bàn giao. Nếu tạo holder mới với cùng content, phải retain content trước và xử lý ownership của holder mới riêng. Địa chỉ `sender()`/`recipient()` trong UDP là metadata; chúng không thay thế reference count của payload.

### HTTP body và TLS không miễn trừ ownership

Khi dùng HTTP codecs, `HttpContent` có thể bị handler tiêu thụ và release, hoặc được giữ để aggregate/stream. Với `SslHandler`, dữ liệu TLS được giải mã thành message cho các handler phía sau; app không được giữ `ByteBuf` sau khi callback tiêu thụ mà chưa retain. Các handler TLS/codec quản lý phần buffer nội bộ theo contract riêng; **không tự giải phóng một lần nữa những buffer đã chuyển cho chúng**.

## 12. Codec tự động quản lý input: đọc hợp đồng class cụ thể

Các codec như `MessageToMessageDecoder<I>` và `MessageToMessageEncoder<I>` thường quản lý việc release input phù hợp sau khi decode/encode. Ví dụ trong một `MessageToMessageDecoder<ByteBuf>`, nếu muốn phát cùng buffer nguồn ra `out`, phải cấp retained reference trước khi base class release input.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

final class PassThroughDecoder extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg.retain()); // Base class sẽ release input.
    }
}
~~~

**Không** viết `out.add(msg)` khi base class sẽ release input sau callback; downstream có thể nhận buffer hết reference. Nếu tạo một `ByteBuf` mới từ copy, output có ownership độc lập và **không cần retain input** chỉ để giữ output sống.

`ByteToMessageDecoder` lại có mô hình **cumulation**: nó quản lý byte nhận chưa đủ frame và việc release buffer nội bộ theo logic decoder. Trong `decode(...)`, một `readRetainedSlice(length)` có thể hữu ích khi muốn giao một frame vào `out`; `readSlice(length)` không cấp reference riêng. Không tự release buffer input của `ByteToMessageDecoder` bừa bãi, vì decoder framework đang sở hữu và có thể tiếp tục dùng buffer đó.

~~~java
// Bên trong ByteToMessageDecoder.decode(...):
if (in.readableBytes() >= frameLength) {
    out.add(in.readRetainedSlice(frameLength));
    // Frame có retained ownership; downstream phải xử lý/release.
}
~~~

Đoạn này chỉ minh họa cách cắt frame khi đã biết `frameLength` và đã kiểm tra đủ bytes; codec thực tế phải xử lý length prefix, giới hạn frame, input không hợp lệ và các trạng thái tích lũy. **Không chia sẻ** cùng một instance decoder có state giữa nhiều TCP Channel.

## 13. Handler đặt nhiều chỗ, ownership vẫn phải duy nhất

Xét pipeline TCP:

~~~text
Socket -> [FrameDecoder] -> [StringDecoder] -> [BusinessHandler]
       -> [OutboundEncoder] -> Socket    (hướng outbound đi ngược)
~~~

Các codec có thể **thay đổi kiểu message**, nên phải xác định **tại từng vị trí** đang giữ `ByteBuf`, `String` hay `ByteBufHolder`:

| Vị trí | Message ví dụ | Quy tắc |
| --- | --- | --- |
| Đầu inbound | `ByteBuf` từ socket | Không retain để “phòng xa”; forward hoặc consume có chủ đích. |
| Frame decoder | `ByteBuf` / frame derived buffer | Framework codec quản lý cumulation; output có ownership riêng theo codec. |
| String decoder | `String` | Không có refCnt của `ByteBuf` trên String; codec quản lý ByteBuf input theo contract. |
| Business handler | `String` hoặc DTO | Trả về `String`/DTO mới, hoặc nếu dùng ByteBuf thì áp đúng retain/release. |
| Outbound encoder | `ByteBuf` mới hoặc message khác | Khi output được giao outbound, encoder không release lại cùng reference. |
| Socket outbound | ByteBuf đang chờ transport | Netty outbound buffer quản lý, bao gồm khi write bị lỗi hoặc Channel đóng. |

**Handler non-sharable / sharable:** một handler `@Sharable` chỉ an toàn nếu không giữ `ByteBuf` của Channel A trong field rồi bị Channel B ghi đè. Reference counting đúng **không** thay thế cách ly state của từng Channel. Mỗi `ChannelHandlerContext` là một vị trí riêng; luôn dùng `ctx` của message hiện tại.

## 14. Write và ChannelFuture: thành công, thất bại, đóng kết nối

Một Channel write có thể ở một trong các tình huống:

1. Write thành công: outbound buffer có thể giải phóng message khi transport xử lý xong.
2. Write thất bại: outbound pipeline/transport có trách nhiệm xử lý message đã nhận; listener chỉ quan sát lỗi và đưa ra quyết định tiếp theo.
3. Channel bị đóng khi còn message pending: Netty xử lý outbound pending theo vòng đời Channel, nhưng **message do ứng dụng tự giữ ở queue khác** vẫn do ứng dụng cleanup.
4. Việc gọi write bị chặn bởi một outbound handler ứng dụng: handler đó phải release hoặc tiếp tục handoff và hoàn tất promise phù hợp.

~~~java
// Ghi message đã có ownership để bàn giao:
ChannelFuture future = ctx.writeAndFlush(msg);
future.addListener(done -> {
    if (!done.isSuccess()) {
        System.err.println("Write failed: " + done.cause());
        done.channel().close(); // Chỉ theo chính sách lỗi ứng dụng.
    }
    // KHÔNG release(msg) ở đây.
});
~~~

Future thành công chỉ mô tả completion của I/O mà Netty theo dõi. Nếu ứng dụng cần biết phía kia **xử lý** yêu cầu, phải có phản hồi/ACK từ protocol, không dùng `future.isSuccess()` làm bằng chứng giao dịch thành công.

## 15. Backpressure và quyền sở hữu queue nghiệp vụ

`WRITE_BUFFER_WATER_MARK` và `Channel.isWritable()` giúp ứng dụng phát hiện một mức pending outbound của Netty. Tuy nhiên, dữ liệu do **queue nghiệp vụ** của ứng dụng tự giữ **nằm ngoài** vùng trách nhiệm của Netty outbound buffer cho đến khi được bàn giao.

~~~text
Producer ứng dụng
   |
   v
Queue ứng dụng (ownership: ứng dụng)
   |
   +-- drop/cancel --> ứng dụng phải release pending ByteBuf
   |
   +-- ctx.write --> chuyển ownership sang Netty outbound buffer
                        |
                        +-- flush/write/close --> Netty quản lý reference đã nhận
~~~

Nếu queue bị đầy và bạn chọn bỏ message, **phải release** reference chưa từng handoff. Nếu queue drain vào `ctx.write(...)` thành công, **không release lại** từ queue. Phải thiết kế thao tác lấy phần tử ra khỏi queue và chuyển quyền sở hữu đủ nguyên tử theo concurrency policy để không có hai thread cùng release hoặc cùng write một reference.

**Không dùng `isWritable()` như lời hứa rằng mọi write đều sẽ thành công.** Tín hiệu writable có thể đổi khi peer chậm; giới hạn cả queue và số request đang xử lý, đồng thời dùng future listener để biết kết quả write. Khi tạm dừng đọc bằng `AUTO_READ=false`, phải tính tới control frames/ACK và cách bật đọc lại, tránh tự gây deadlock tầng ứng dụng.

## 16. Kiểm thử ownership với EmbeddedChannel

`EmbeddedChannel` chạy pipeline trong bộ nhớ, phù hợp để kiểm tra **ai đang sở hữu ByteBuf sau mỗi lần handoff**. Các kiểm thử sau không cần mở TCP port hoặc tạo `EventLoopGroup` mạng.

### Bộ test Java: forward, echo và reject

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;

public final class OwnershipContractTest {
    static final class Forward extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            ctx.fireChannelRead(msg); // Không release sau handoff.
        }
    }

    static final class Echo extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
            // Auto-release inbound: outbound phải có reference riêng.
            ctx.writeAndFlush(msg.retain());
        }
    }

    static final class Reject extends ChannelOutboundHandlerAdapter {
        @Override
        public void write(ChannelHandlerContext ctx,
                          Object msg, ChannelPromise promise) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(
                new IllegalArgumentException("Rejected by test handler"));
        }
    }

    static void check(boolean condition, String detail) {
        if (!condition) {
            throw new AssertionError(detail);
        }
    }

    static void testForward() {
        EmbeddedChannel ch = new EmbeddedChannel(new Forward());
        try {
            ByteBuf source = Unpooled.copiedBuffer(
                "forward", StandardCharsets.UTF_8);

            ch.writeInbound(source);
            ByteBuf received = ch.readInbound();
            check(received != null, "Forwarded message bị mất");
            try {
                check(received.refCnt() == 1, "Forward không được retain thêm");
                check("forward".equals(
                    received.toString(StandardCharsets.UTF_8)),
                    "Sai nội dung inbound");
            } finally {
                received.release(); // Test đã lấy ownership khỏi inbound queue.
            }
            check(source.refCnt() == 0, "Test chưa release message");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testEchoWithRetain() {
        EmbeddedChannel ch = new EmbeddedChannel(new Forward(), new Echo());
        try {
            ByteBuf source = Unpooled.copiedBuffer(
                "echo", StandardCharsets.UTF_8);

            ch.writeInbound(source);
            ByteBuf out = ch.readOutbound();
            check(out != null, "Không có outbound echo");
            try {
                check("echo".equals(out.toString(StandardCharsets.UTF_8)),
                    "Sai nội dung echo");
                check(out.refCnt() > 0,
                    "Buffer đã release trước khi outbound consumer dùng");
            } finally {
                out.release(); // Test sở hữu outbound message đã lấy ra.
            }
            check(source.refCnt() == 0, "Echo còn leaked reference");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testRejectedWrite() {
        EmbeddedChannel ch = new EmbeddedChannel(new Reject());
        try {
            ByteBuf source = Unpooled.copiedBuffer(
                "reject", StandardCharsets.UTF_8);

            ChannelFuture future = ch.writeAndFlush(source);
            check(future.isDone(), "Promise không được hoàn tất");
            check(!future.isSuccess() && future.cause() != null,
                "Promise phải thất bại");
            check(source.refCnt() == 0,
                "Outbound handler từ chối phải release");
            check(ch.readOutbound() == null,
                "Message từ chối không được xuất hiện trong outbound queue");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        testForward();
        testEchoWithRetain();
        testRejectedWrite();
        System.out.println("Ownership contract: PASS");
    }
}
~~~

**Diễn giải kết quả:**

1. `testForward` chứng minh handler A giao message cho inbound queue phía sau; khi test lấy ra bằng `readInbound()`, **test** chịu trách nhiệm release.
2. `testEchoWithRetain` chứng minh `SimpleChannelInboundHandler` có thể auto-release inbound mà outbound vẫn giữ reference nhờ `retain()`. Khi test lấy outbound và release, bộ đếm cuối về 0.
3. `testRejectedWrite` chứng minh outbound handler tự release message bị từ chối và đánh dấu `ChannelPromise` thất bại. Không có message nào được gửi ra outbound queue.

`finishAndReleaseAll()` giúp giải phóng các message **còn nằm trong queue** của `EmbeddedChannel`. Nó **không thay thế** nghĩa vụ release message mà test đã lấy ra bằng `readInbound()/readOutbound()`, hay buffer bị giữ trong một field hoặc executor của ứng dụng.

**Giới hạn kiểm thử:** `EmbeddedChannel` không mô phỏng chính xác áp lực send buffer kernel, socket TCP thật, epoll/kqueue/io_uring hay TLS handshake. Nó rất phù hợp để kiểm tra ownership local, nhưng vẫn cần integration test dưới tải thật để phát hiện race khi request bị cancel/Channel đóng.

## 17. Leak detector, refCnt assertions và xử lý lỗi

Netty có `ResourceLeakDetector` để tìm những buffer reference-counted bị quên release. Trong **môi trường test**, có thể bật mức kiểm tra cao:

~~~bash
# Ví dụ JVM option cho test (có overhead lớn):
-Dio.netty.leakDetection.level=paranoid
~~~

Ở production, chọn mức leak detection phù hợp với hiệu năng và nhu cầu quan sát. Mức `PARANOID` có thể làm hệ thống chậm đáng kể, nên không xem đó là thiết lập mặc định cho server tải cao.

Khi cần lần theo ownership:

~~~java
ByteBuf msg = ...; // Một buffer còn sống, ứng dụng thực sự sở hữu.
msg.touch("received before handing off to async worker");
// Khi bàn giao, không truy cập/release cùng reference nữa.
~~~

`touch(hint)` hỗ trợ gắn dấu truy vết cho leak detector, nhưng **không thay đổi refCnt** và không giải phóng buffer. Đừng đưa nội dung mật khẩu, token, khóa mã hóa hoặc dữ liệu cá nhân vào log/hint chỉ để điều tra leak.

### RefCnt checks cần dùng đúng chỗ

- Trong test sở hữu message, có thể assert `refCnt()==1` trước handoff và `refCnt()==0` sau khi **mọi** reference được release.
- Không assert những con số trung gian của một write bất đồng bộ khi EventLoop khác có thể thay đổi chúng ngay giữa các câu lệnh.
- `IllegalReferenceCountException` thường báo đã sử dụng message không còn quyền truy cập, hoặc release quá số lần retain. Trước khi thêm `retain()`, vẽ lại ownership thay vì che giấu lỗi.
- Java GC không thay thế `release()`. Chạy không thấy exception cũng không chứng minh không leak; nhiều lỗi chỉ bộc lộ khi bộ nhớ direct tăng hoặc dưới tải lâu.

## 18. Các lỗi thường gặp và cách sửa

| Triệu chứng / anti-pattern | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `ctx.fireChannelRead(msg); msg.release();` | Release reference đã chuyển cho downstream. | Bỏ release; nếu cần giữ riêng, retain/copy **trước** handoff. |
| `ctx.writeAndFlush(msg); msg.release();` | Double ownership/early release sau write. | Không release reference đã giao outbound. |
| `writeFuture.addListener(f -> msg.release())` | Nghĩ caller vẫn sở hữu buffer khi write kết thúc. | Listener xử lý result; Netty quản lý message đã nhận. |
| `SimpleChannelInboundHandler<ByteBuf>` echo không `retain()` | Auto-release inbound và outbound cùng dùng một reference. | `ctx.writeAndFlush(msg.retain())`. |
| Handler override `channelRead` rồi return không forward/release | Bỏ quên message. | Forward đúng kiểu hoặc consume và release. |
| Outbound handler chặn write nhưng không release/`tryFailure` | Leak và future bị treo. | Release message còn sở hữu và fail promise. |
| `out.add(msg)` trong `MessageToMessageDecoder` tự release input | Output không có reference riêng. | `out.add(msg.retain())` hoặc tạo output mới. |
| `buf.slice()` hoặc `buf.duplicate()` dùng sau khi vùng nhớ hết ref | View không tăng refCnt. | `retainedSlice/retainedDuplicate` hoặc `copy()`. |
| Một `ByteBuf` gửi cho hai Channel mà không cấp thêm reference | Hai outbound path đều sẽ release cùng ownership. | Cấp một retained reference/bản sao cho **mỗi** consumer. |
| Worker async dùng `msg` sau khi callback kết thúc | Base handler đã auto-release hoặc upstream đã chuyển quyền. | Copy/retain trước khi submit; cleanup mọi nhánh. |
| Cancel queued task làm leak retained ByteBuf | Task chưa chạy nên `finally` trong body không được gọi. | Có cleanup khi hủy item đang chờ; cân nhắc copy sang `byte[]`. |
| `DatagramPacket.release()` rồi còn `content().release()` | Release trùng cùng ownership. | Chọn hợp đồng holder, không release cả hai bừa bãi. |
| Queue ứng dụng drop message nhưng không release | Message chưa được giao cho Netty nên app vẫn sở hữu. | Release tại đường drop/cancel/overflow. |
| Channel đóng nhưng memory vẫn tăng | Queue riêng, retained buffer, timer hoặc worker còn giữ message. | Xem lại ownership ngoài Netty outbound buffer và cleanup lifecycle. |
| Shared handler giữ `ByteBuf` của Channel A trong field | State/lifetime của các connection bị trộn, có thể race. | Dùng handler per Channel hoặc state cô lập theo Channel. |
| `future.isSuccess()` được dùng làm application ACK | Write completion khác peer xử lý. | Thêm ACK/correlation ID theo giao thức. |

## 19. Tình huống áp dụng thực tế

**Tình huống A — TCP echo:** `SimpleChannelInboundHandler<ByteBuf>` nhận 1024 bytes, cần echo nguyên buffer. Vì base class auto-release, phải retain trước `writeAndFlush`. Nếu sử dụng `ChannelInboundHandlerAdapter` và chuyển trực tiếp qua outbound mà không auto-release, thường không cần retain vì đang chuyển **cùng một ownership** từ inbound sang outbound.

**Tình huống B — gateway ghi log rồi forward:** Handler logging chỉ đọc `readableBytes()`/metadata, gọi `ctx.fireChannelRead(msg)`. Nó không được release; logger cũng không được lưu `msg` trong queue async khi không có copy/retain. Nếu cần log nội dung, phải kiểm soát dữ liệu nhạy cảm và giới hạn kích thước.

**Tình huống C — fan-out nhiều client:** Một snapshot read-only được gửi tới ba Channel. Cấp một retained duplicate cho từng outbound path hoặc tạo bản sao độc lập; người tạo trả reference gốc. Nếu một Channel chậm, theo dõi `isWritable()` và hạn chế queue; không mutate shared backing bytes trong khi writes còn pending.

**Tình huống D — UDP telemetry:** `SimpleChannelInboundHandler<DatagramPacket>` nhận gói rồi gửi phản hồi. Tạo `DatagramPacket` outbound mới với `packet.content().retain()` và địa chỉ người gửi, hoặc giữ nguyên holder bằng `packet.retain()` khi forward. Không release holder inbound thủ công thêm nếu auto-release đã bật.

**Tình huống E — worker bị timeout:** Handler có thể sao chép tối đa 8 KiB input sang `byte[]` và offload. Nếu chọn retain ByteBuf thay copy, phải xác định ai release khi worker chạy xong, khi submit bị từ chối, khi Channel đóng hoặc khi task bị hủy **trước khi chạy**. Timeout của Future không tự release buffer.

**Tình huống F — TLS/HTTP server:** `SslHandler` và codec chuyển đổi message qua các tầng. Đừng giải phóng trực tiếp một input mà decoder đang sở hữu. Với `HttpContent` hoặc `ByteBufHolder`, release theo hợp đồng holder. TLS write future thành công không thay thế ACK từ hệ thống nghiệp vụ.

## 20. Bài tập thực hành

1. **Vẽ ownership:** với `ChannelInboundHandlerAdapter`, mô tả người sở hữu sau `fireChannelRead`, sau `ctx.write` và sau `writeAndFlush`; giải thích tại sao `refCnt` không cần tăng khi chỉ chuyển một reference.
2. **Sửa echo:** viết hai handler echo `ByteBuf`: một kế thừa `ChannelInboundHandlerAdapter` chuyển message qua outbound; một kế thừa `SimpleChannelInboundHandler<ByteBuf>`. Làm rõ khi nào cần `retain()`.
3. **Derived buffers:** tạo `slice`, `retainedSlice`, `duplicate` và `copy` từ cùng nguồn; thử release nguồn, đo `refCnt` và giải thích cách quản lý ownership của từng view. Chỉ thực hiện truy cập khi reference còn hợp lệ.
4. **Outbound reject:** sửa `RejectOversizeOutbound` để từ chối message vượt giới hạn; dùng `EmbeddedChannel` assert future failed và `refCnt()==0`.
5. **Fan-out:** gửi một payload tới ba `EmbeddedChannel` bằng retained duplicate hoặc copy; thử đóng một Channel sớm rồi kiểm tra hai Channel còn lại không bị lỗi refCnt.
6. **Async cleanup:** dùng bounded executor với hai nhánh: task được chạy và task bị reject. Thử cả việc hủy task khi còn trong queue; chứng minh không còn reference giữ lại sau mỗi nhánh.
7. **UDP holder:** nhận `DatagramPacket` và echo tới sender. So sánh cách tạo holder mới từ `packet.content().retain()` với forward nguyên holder bằng `packet.retain()`.
8. **Backpressure:** tạo queue ứng dụng có giới hạn byte; khi queue drop phần tử chưa handoff, phải release; khi write đã handoff, không release lại từ queue. Kiểm thử race giữa producer, consumer và Channel close.
9. **Leak diagnosis:** bật leak detector mức `paranoid` trong test, cố tình tạo một handler nuốt `ByteBuf` mà không release, quan sát cảnh báo rồi sửa contract ownership. Không giữ thiết lập nặng đó làm mặc định production.

### Câu hỏi tự kiểm tra

1. **`fireChannelRead(msg)` có tự `retain()` không?** Không; thường chỉ chuyển ownership của reference hiện có.
2. **Sau `ctx.writeAndFlush(msg)` có được `release(msg)` không?** Không, khi reference đó đã được giao cho outbound pipeline.
3. **Vì sao `SimpleChannelInboundHandler<ByteBuf>` cần `retain()` khi echo cùng buffer?** Vì base class tự release inbound reference sau callback; outbound cần reference riêng.
4. **`duplicate()` có tăng `refCnt` không?** Không; `retainedDuplicate()` mới cấp thêm reference.
5. **`copy()` khác `retainedSlice()` thế nào?** Copy cấp bộ nhớ độc lập; retained slice chia sẻ backing bytes nhưng có quyền sở hữu lifetime riêng.
6. **Handler outbound từ chối ghi phải làm gì?** Release message chưa forward và fail `ChannelPromise`.
7. **Khi `ChannelFuture` ghi thành công, peer đã commit nghiệp vụ chưa?** Không; cần ACK theo protocol.
8. **Nếu worker giữ `ByteBuf` nhưng Future bị cancel trước khi task chạy, ai release?** Thành phần quản lý task/queue phải có cleanup độc lập; `finally` trong task không chạy nếu task chưa bắt đầu.
9. **`DatagramPacket.release()` có thể release content không?** Có, theo contract holder; không release lại cùng ownership tùy tiện.
10. **Khi lấy `ByteBuf` từ `EmbeddedChannel.readOutbound()`, ai phải release?** Test/code lấy message.
11. **`retain()` có tự làm ByteBuf thread-safe không?** Không; nó chỉ giữ lifetime, không đồng bộ hóa thao tác trên vùng bytes dùng chung.
12. **Queue ứng dụng drop message chưa write thì ai release?** Ứng dụng vẫn sở hữu message, phải release tại đường drop.

**Tiêu chí hoàn thành:** Bạn theo dõi được một message từ inbound handler đến outbound transport, xác định đúng owner sau mỗi lần forward/write, cấp và trả reference khi cần nhiều consumer hoặc async, hiểu auto-release của các base handler/codec, và có test chứng minh không leak/double-release cả khi thành công lẫn khi từ chối ghi.

## 21. Tài liệu tham khảo chính thức

- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html): `refCnt`, `retain`, `release`, `slice`, `retainedSlice`, `duplicate` và `copy`.
- [Netty 4.2 — `ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html) và [`ReferenceCountUtil`](https://netty.io/4.2/api/io/netty/util/ReferenceCountUtil.html): hợp đồng release và tiện ích cho message tổng quát.
- [Netty Wiki — Reference counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, transfer, derived buffers và leak detection.
- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html), [`ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): `channelRead`, `fireChannelRead`, `write` và `writeAndFlush`.
- [Netty 4.2 — `SimpleChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/SimpleChannelInboundHandler.html): `autoRelease` trong `channelRead0`.
- [Netty 4.2 — `ChannelOutboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundHandler.html), [`ChannelPromise`](https://netty.io/4.2/api/io/netty/channel/ChannelPromise.html): cách xử lý `write` và kết quả thao tác.
- [Netty 4.2 — `ByteBufHolder`](https://netty.io/4.2/api/io/netty/buffer/ByteBufHolder.html) và [`DatagramPacket`](https://netty.io/4.2/api/io/netty/channel/socket/DatagramPacket.html): reference count của holder và UDP payload.
- [Netty 4.2 — `MessageToMessageDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/MessageToMessageDecoder.html), [`MessageToMessageEncoder`](https://netty.io/4.2/api/io/netty/handler/codec/MessageToMessageEncoder.html), [`ByteToMessageDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/ByteToMessageDecoder.html): ownership và release qua codec.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html), [`ResourceLeakDetector`](https://netty.io/4.2/api/io/netty/util/ResourceLeakDetector.html): kiểm thử và điều tra memory leak.

> **Quy tắc cốt lõi:** **Forward hoặc write là bàn giao ownership; consume thì release; muốn dùng sau handoff thì retain hoặc copy trước.** Mỗi reference phải có đúng một trách nhiệm cleanup, kể cả khi worker bị hủy, outbound promise thất bại, Channel đóng hoặc ứng dụng drop message vì backpressure.
