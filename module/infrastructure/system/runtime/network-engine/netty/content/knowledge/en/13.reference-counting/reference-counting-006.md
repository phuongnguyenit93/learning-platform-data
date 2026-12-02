# SimpleChannelInboundHandler và cơ chế tự giải phóng

## 1. Tại sao một handler “đơn giản” vẫn có thể gây lỗi bộ nhớ?

Giả sử một Netty TCP server nhận `ByteBuf` và muốn gửi lại chính dữ liệu đó:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg); // Trông hợp lý nhưng có nguy cơ sai ownership.
}
```

Với `SimpleChannelInboundHandler<ByteBuf>` ở cấu hình **mặc định**, Netty sẽ **tự release message inbound đã được handler chấp nhận** sau khi `channelRead0` kết thúc. Nếu cùng buffer đó đã được chuyển sang outbound nhưng không giữ một reference riêng, hai đường xử lý có thể tranh quyền sở hữu và dẫn đến `IllegalReferenceCountException`, dữ liệu không còn hợp lệ hoặc lỗi phụ thuộc thời điểm thực thi.

Cách echo an toàn cho trường hợp trên là:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // Chuyển một reference được retain cho outbound.
    ctx.writeAndFlush(msg.retain());
    // Reference inbound ban đầu sẽ được SimpleChannelInboundHandler auto-release.
}
```

Bài học **“SimpleChannelInboundHandler và cơ chế tự giải phóng”** thuộc chương **Quản lý tham chiếu** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module hướng tới xây dựng client/server TCP/UDP bất đồng bộ, hiểu `EventLoop`, `Channel`, `ChannelPipeline`, codec, TLS, backpressure, quản lý `ByteBuf` và kiểm thử `EmbeddedChannel`.

Ở đây, mục tiêu sâu hơn việc biết cú pháp `retain()/release()`: **mỗi reference phải có chủ sở hữu rõ ràng**. Người học cần biết lúc nào Netty tự release, lúc nào handler phải release, và lúc nào quyền sở hữu đã được chuyển cho một consumer khác.

Sau bài này, bạn có thể:

- Giải thích chính xác `SimpleChannelInboundHandler<I>` lọc kiểu và tự giải phóng message như thế nào.
- Phân biệt **message được chấp nhận** với **message không khớp kiểu và được forward**.
- Chọn đúng giữa `retain()`, `copy()`, `retainedDuplicate()` và tắt `autoRelease`.
- Tránh double-release, use-after-release, memory leak khi echo, forward, offload và đóng channel.
- Kiểm tra `refCnt()` bằng `EmbeddedChannel` trong các kịch bản có ownership khác nhau.

## 2. Reference counting là gì và nó đếm điều gì?

Netty dùng interface `ReferenceCounted` cho nhiều đối tượng mang dữ liệu, nổi bật là `ByteBuf` và các `ByteBufHolder` như `DatagramPacket`, `FullHttpRequest` hoặc `WebSocketFrame`. Một buffer mới thường có `refCnt() == 1`.

Các thao tác chính:

| Phương thức | Ý nghĩa | Tác động thường gặp |
| --- | --- | --- |
| `refCnt()` | Đọc số reference còn hiệu lực. | Không thay đổi ownership. |
| `retain()` | Tăng số reference giữ vùng dữ liệu. | Thường 1 → 2. |
| `release()` | Giảm số reference; khi về 0, vùng nhớ có thể được thu hồi/tái sử dụng. | Thường 1 → 0. |
| `ReferenceCountUtil.release(msg)` | Release nếu đối tượng có cơ chế reference counting; không làm gì với kiểu không hỗ trợ. | Hữu ích khi `msg` có kiểu `Object`. |
| `copy()` | Tạo một bản sao dữ liệu riêng. | Ownership và bộ nhớ độc lập. |
| `retainedSlice()` / `retainedDuplicate()` | Tạo view chia sẻ backing memory, đồng thời retain. | Giữ thêm lifetime, nhưng không tạo bản sao byte. |

Một biến Java mới **không** tự tăng ref count:

```java
ByteBuf a = ctx.alloc().buffer(16); // refCnt thường là 1
ByteBuf b = a;                      // Chỉ thêm một biến trỏ cùng object.
assert a.refCnt() == 1;

a.release();                        // refCnt về 0.
// b.readByte() lúc này là không hợp lệ.
```

Không được diễn giải `refCnt()` là “số biến Java đang trỏ tới buffer”. Nó là một **cơ chế ownership rõ ràng** do code Netty và ứng dụng quản lý, độc lập với garbage collector.

### 2.1. Chia sẻ bộ nhớ khác với sở hữu bộ nhớ

Khi gọi `slice()` hoặc `duplicate()` thông thường, view có thể chia sẻ memory với parent nhưng **không thêm reference**. Nếu parent bị release về 0, view có thể trở nên vô hiệu. `retainedSlice()` và `retainedDuplicate()` thêm reference để consumer khác có lifetime hợp lệ; consumer ấy có trách nhiệm release.

Một nguyên tắc an toàn:

> **Ai giữ thêm một reference thì phải có đường release tương ứng, kể cả lỗi, timeout, task bị từ chối và channel đóng.**

### 2.2. Sơ đồ ownership

```mermaid
flowchart TD
    A["Nhận ByteBuf inbound refCnt=1"] --> B{"Handler làm gì?"}
    B -->|Chỉ đọc tại chỗ| C["Để autoRelease giảm 1→0"]
    B -->|Forward/echo cùng ByteBuf| D["retain: 1→2"]
    D --> E["Chuyển reference mới cho downstream/outbound"]
    E --> F["autoRelease input: 2→1"]
    F --> G["Consumer cuối release: 1→0"]
    B -->|Offload async| H{"Copy hay retain?"}
    H -->|Copy| I["Bản sao độc lập, quản lý lifetime riêng"]
    H -->|Retain| J["Worker sở hữu một reference"]
    J --> K["Worker finally release; input autoRelease reference gốc"]
```

Sơ đồ giả định mỗi nhánh chuyển giao thành công và không có reference phụ khác. Trong thực tế, nếu code retain hai lần, phải release hai quyền sở hữu tương ứng.

## 3. Cơ chế thực sự của SimpleChannelInboundHandler<I>

### 3.1. Mô hình lọc kiểu và giải phóng

`SimpleChannelInboundHandler<I>` nhận message qua `channelRead(ChannelHandlerContext, Object)`. Nó quyết định có chấp nhận message hay không bằng `acceptInboundMessage(msg)`, rồi gọi `channelRead0(ctx, I msg)` khi kiểu phù hợp.

Một phiên bản **mã giả minh họa hành vi**, không phải bản sao đầy đủ mã nguồn Netty:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg)
        throws Exception {
    boolean shouldRelease = true;
    try {
        if (acceptInboundMessage(msg)) {
            channelRead0(ctx, (I) msg);
        } else {
            shouldRelease = false;
            ctx.fireChannelRead(msg); // Truyền ownership cho inbound kế tiếp.
        }
    } finally {
        if (autoRelease && shouldRelease) {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

Từ đây rút ra bốn quy tắc:

1. **Khớp kiểu:** gọi `channelRead0` và mặc định tự release message sau callback.
2. **Không khớp kiểu:** forward bằng `ctx.fireChannelRead(msg)`, **không auto-release ở handler này**.
3. **Callback ném exception:** với message đã được chấp nhận và `autoRelease=true`, việc release vẫn diễn ra trong đường `finally`.
4. **Bật/tắt autoRelease là lựa chọn của handler**, không phải “tính chất mặc định của mọi ChannelInboundHandler”.

### 3.2. Đừng hiểu sai phạm vi của autoRelease

Tự release có nghĩa là release **chính message inbound mà SimpleChannelInboundHandler đã chấp nhận**, không đồng nghĩa:

- Netty tự dọn mọi `ByteBuf` do ứng dụng tự tạo.
- Netty đóng Channel sau mỗi request.
- Netty tự giải phóng một object được ứng dụng `retain()` thêm và giữ ở nơi khác.
- Mọi handler trong pipeline đều tự release message.
- Message có kiểu không khớp cũng bị handler đó release.
- Kết quả `writeAndFlush()` đã tới peer và được xác nhận.

### 3.3. Hai điểm kết thúc khác nhau của message

```mermaid
flowchart TD
    A["channelRead(ctx, msg)"] --> B{"acceptInboundMessage(msg)?"}
    B -->|Có| C["channelRead0(ctx, I msg)"]
    C --> D{"autoRelease?"}
    D -->|true mặc định| E["ReferenceCountUtil.release(msg) trong finally"]
    D -->|false| F["Ứng dụng tự quản lý hoặc chuyển giao ownership"]
    B -->|Không| G["ctx.fireChannelRead(msg)"]
    G --> H["Handler inbound kế tiếp / TAIL"]
    H --> I["Handler sau phải consume/forward/release đúng"]
```

Lưu ý: nếu không có handler phù hợp, thông điệp có thể tới TAIL; pipeline có thể giải phóng một message không được xử lý theo cơ chế của nó. Nhưng **không nên dựa vào việc message rơi tới TAIL** như một chính sách phân loại protocol, logging hoặc nghiệp vụ có chủ đích.

## 4. Mặc định autoRelease=true: trường hợp nào rất tiện?

### 4.1. Handler chỉ đọc ByteBuf trong callback

Đây là trường hợp phù hợp nhất cho `SimpleChannelInboundHandler<ByteBuf>`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class InspectFrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        if (frame.readableBytes() < 1) {
            ctx.close();
            return;
        }

        int messageType = frame.getUnsignedByte(frame.readerIndex());
        // Xử lý nhanh, không giữ frame sau callback.
        recordMetric(messageType);
    }

    private void recordMetric(int type) {
        // Demo: cập nhật counter nhẹ, không blocking I/O.
    }
}
```

Với một `ByteBuf` có `refCnt() == 1` đi vào handler, sau callback Netty sẽ release reference đó về 0 (nếu không có reference bổ sung). Không cần gọi `frame.release()` trong `channelRead0()`.

### 4.2. Dùng String, POJO không reference-counted

```java
public final class CommandHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String cmd) {
        ctx.writeAndFlush("OK:" + cmd + "\n");
    }
}
```

`String` không implement `ReferenceCounted`, nên `ReferenceCountUtil.release(String)` về cơ bản không làm gì. Cơ chế auto-release **vẫn được gọi về mặt control flow**, nhưng không có vùng nhớ tham chiếu để giảm đếm.

Nếu một POJO `Request` chứa `ByteBuf` bên trong nhưng **không tự triển khai `ReferenceCounted` hoặc cleanup contract thích hợp**, `ReferenceCountUtil.release(request)` cũng không tự đi vào mọi field và release buffer. Đây là điểm rất dễ gây leak khi chuyển `ByteBuf` thành domain object chứa raw buffer.

### 4.3. Kiểu message inbound phải đúng

Các codec trong pipeline quyết định kiểu Java được đưa tới handler.

| Pipeline sinh kiểu gì? | Handler chọn kiểu | Có gọi channelRead0 không? |
| --- | --- | --- |
| `StringDecoder` → `String` | `SimpleChannelInboundHandler<String>` | Có. |
| TCP frame decoder → `ByteBuf` | `SimpleChannelInboundHandler<ByteBuf>` | Có. |
| TCP frame decoder → `ByteBuf` | `SimpleChannelInboundHandler<String>` | Không; forward ByteBuf. |
| `HttpObjectAggregator` → `FullHttpRequest` | `SimpleChannelInboundHandler<FullHttpRequest>` | Có. |
| UDP transport → `DatagramPacket` | `SimpleChannelInboundHandler<DatagramPacket>` | Có. |
| WebSocket codec → `TextWebSocketFrame` | `SimpleChannelInboundHandler<TextWebSocketFrame>` | Có. |
| Binary WebSocket frame | `SimpleChannelInboundHandler<TextWebSocketFrame>` | Không; forward. |

Lọc kiểu là **độc lập** với cơ chế reference counting. `SimpleChannelInboundHandler<String>` không tự biến ByteBuf thành String. Muốn nó xử lý text TCP, phải có framing decoder và `StringDecoder` trước đó.

## 5. Chuyển tiếp message đã được chấp nhận: retain trước khi forward

### 5.1. Anti-pattern: forward rồi để auto-release input

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg); // SAI khi autoRelease=true.
}
```

Vì `msg` đã **khớp kiểu**, lớp cơ sở vẫn release nó sau `channelRead0`. Handler kế tiếp có thể đọc buffer với `refCnt==0`, đặc biệt khi nó chạy trên executor khác hoặc xử lý sau. Ngay cả khi callback downstream chạy ngay trong cùng thread, quy tắc ownership vẫn sai: consumer phía sau có thể đã release buffer, và auto-release của handler phía trước trở thành **double-release**.

### 5.2. Forward đúng: retain một reference cho downstream

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
}
```

Tại thời điểm thông thường:

| Thao tác | Reference count minh họa | Ai sở hữu? |
| --- | ---: | --- |
| Input vào handler | 1 | Handler hiện tại / pipeline inbound. |
| `msg.retain()` | 2 | 1 reference inbound, 1 cho downstream. |
| `ctx.fireChannelRead(...)` | 2 cho tới khi consumer release | Đã chuyển một reference cho downstream. |
| Downstream release (thứ tự có thể trước/sau) | Giảm 1 | Downstream hoàn thành ownership. |
| `SimpleChannelInboundHandler` auto-release input | Giảm 1 | Reference ban đầu đã giải phóng. |
| Sau cả hai bên hoàn tất | 0 | Không còn quyền sử dụng. |

Thứ tự release giữa downstream và callback hiện tại **không phải lúc nào cũng cố định**, nhất là khi đặt handler vào các executor khác nhau. Điều bất biến cần giữ là **mỗi bên sở hữu đúng một reference**.

### 5.3. Message không khớp kiểu thì sao?

Giả sử:

```java
new SimpleChannelInboundHandler<String>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String text) {
        // Chỉ nhận String.
    }
}
```

Nếu nó nhận `ByteBuf`, Netty tự forward message đó bằng `ctx.fireChannelRead(msg)` mà **không auto-release** trong handler này. Lúc đó:

- **Không cần** retain chỉ để sửa đường chuyển tiếp tự động của message không khớp.
- Handler phía sau chịu trách nhiệm consume/release hoặc forward tiếp.
- Không được xem “handler không chạy” là chắc chắn socket không nhận dữ liệu: có thể message vẫn là `ByteBuf` nhưng handler chọn `String`.

## 6. Echo inbound ByteBuf ra outbound: giữ reference riêng

### 6.1. Cách đúng trong SimpleChannelInboundHandler<ByteBuf>

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ByteBufEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        ctx.writeAndFlush(input.retain())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
```

`SimpleChannelInboundHandler` auto-release **reference inbound ban đầu**. Đường outbound đã nhận một reference bổ sung và sẽ giải phóng nó theo contract khi dữ liệu được ghi/không thể ghi.

Không gọi `input.release()` thêm trong callback mặc định. Cũng không release outbound buffer trực tiếp trong listener write vì pipeline đã sở hữu nó; listener dùng để ghi nhận thành công/thất bại, đóng connection hoặc thực hiện chính sách lỗi.

### 6.2. Cách khác: copy ra buffer độc lập

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf response = input.copy(); // refCnt riêng, dữ liệu độc lập.
    ctx.writeAndFlush(response)
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    // Input vẫn auto-release; response thuộc outbound.
}
```

Ưu điểm: bên nhận và bên gửi không chia sẻ vùng nhớ; tránh ảnh hưởng nếu phía nào đó mutate payload. Nhược điểm: tốn thêm CPU/bộ nhớ. Với payload nhỏ, copy đôi khi đơn giản và rõ ownership hơn; với payload lớn, phải đánh giá chi phí và đo đạc.

### 6.3. Outbound codec vẫn phải đúng đường đi

Nếu ứng dụng sử dụng length-prefixed TCP, echo payload `ByteBuf` trực tiếp chỉ có ý nghĩa khi đường outbound thêm length header phù hợp. Ví dụ pipeline:

```text
HEAD
  LengthFieldBasedFrameDecoder       inbound
  LengthFieldPrepender               outbound
  ByteBufEchoHandler                 inbound
TAIL
```

Với `ctx.writeAndFlush(input.retain())` tại echo handler, outbound đi **ngược về HEAD** qua `LengthFieldPrepender`. Nếu prepender bị đặt **phía TAIL** so với context, `ctx.writeAndFlush` có thể bỏ qua nó. Sự khác nhau giữa `ctx.write` và `channel.write` là **điểm bắt đầu truyền outbound**, không phải tính chất release.

Với TLS, `SslHandler` cần thuộc đường outbound bắt buộc; một buffer có ownership đúng nhưng bị ghi **bypass TLS** vẫn là lỗi kiến trúc/nguy cơ bảo mật.

## 7. Tắt autoRelease: dùng super(false) có trách nhiệm

### 7.1. Constructor có tùy chọn autoRelease

Bạn có thể chủ động không để lớp cơ sở release input:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ManualReleaseHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    public ManualReleaseHandler() {
        super(false); // Tắt autoRelease cho message đã chấp nhận.
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        try {
            // Chỉ đọc trong callback, không chuyển tiếp buffer.
            int value = msg.readUnsignedByte();
            // Xử lý value.
        } finally {
            msg.release(); // Ownership thuộc handler này.
        }
    }
}
```

Đây là **mẫu hợp lệ** khi muốn làm chủ việc release, nhưng không nên dùng `super(false)` như cách “chữa” một lỗi ref count chưa hiểu rõ. Khi tắt auto-release, handler phải quyết định đường release cho **mọi nhánh**, gồm:

- Success bình thường.
- Exception parse/validation.
- Early return.
- Offload sang executor thành công hoặc bị từ chối.
- Timeout, cancellation, channel close.
- Trường hợp ownership đã chuyển cho downstream/outbound.

### 7.2. Với super(false), forwarding có thể chuyển ownership mà không retain

Ví dụ handler chuyên biệt có `autoRelease=false`, không còn tự release inbound sau callback:

```java
public final class ForwardWithoutAutoRelease
        extends SimpleChannelInboundHandler<ByteBuf> {
    public ForwardWithoutAutoRelease() {
        super(false);
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Ownership chuyển cho handler kế tiếp.
        // Không tự release và không bắt buộc retain thêm.
        ctx.fireChannelRead(msg);
    }
}
```

Vì không có auto-release sau callback, một reference ban đầu có thể được **chuyển nguyên vẹn** cho downstream. Consumer nhận phải release/forward đúng.

Cẩn thận: nếu code đồng thời `msg.retain()` để forward và không release reference ban đầu trong cấu hình false, một reference sẽ bị **leak**. Không thể áp dụng công thức “luôn retain khi forward” mà bỏ qua trạng thái autoRelease.

### 7.3. Matrix cho bốn trường hợp cốt lõi

| Handler | Hành động | Nên làm gì? |
| --- | --- | --- |
| AutoRelease **true**, consume | Đọc trong `channelRead0` rồi kết thúc. | Không release thủ công. |
| AutoRelease **true**, forward/echo cùng object | Chuyển message sang consumer khác. | `retain()` cho consumer; auto-release reference gốc. |
| AutoRelease **false**, consume | Không chuyển message đi đâu. | `try/finally { msg.release(); }`. |
| AutoRelease **false**, chuyển hẳn ownership | `fireChannelRead(msg)` hoặc `writeAndFlush(msg)`. | Không release lại reference đã chuyển. |

Đây là mô hình “**mỗi reference có một chủ sở hữu**”, không phải quy tắc vô điều kiện rằng mọi `writeAndFlush` luôn cần retain.

## 8. So với ChannelInboundHandlerAdapter: sự khác nhau về ownership

`ChannelInboundHandlerAdapter` nhận `Object msg` qua `channelRead()`. Khi override để **tiêu thụ** message, nó **không tự release** cho ứng dụng.

### 8.1. Tiêu thụ và hủy message đúng cách

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class DropHandler extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            // Chính sách demo: chủ động bỏ message, không forward.
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

Nếu thiếu release, `ByteBuf` hoặc `ByteBufHolder` có thể leak. Nếu message chỉ là `String`, `ReferenceCountUtil.release(String)` không làm gì.

### 8.2. Forward mà không tự release

```java
public final class PassThroughHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        ctx.fireChannelRead(msg); // Chuyển ownership sang downstream.
    }
}
```

**Không** gọi `ReferenceCountUtil.release(msg)` sau `ctx.fireChannelRead(msg)` khi đã chuyển nguyên reference. Consumer phía sau có thể đọc buffer sau khi nó đã bị free hoặc tự release khiến double-release.

### 8.3. Bảng đối chiếu

| Tiêu chí | `SimpleChannelInboundHandler<I>` | `ChannelInboundHandlerAdapter` |
| --- | --- | --- |
| Lọc message theo generic | Có qua `acceptInboundMessage`. | Không tự lọc theo generic. |
| Callback xử lý chính | `channelRead0(ctx, I msg)`. | `channelRead(ctx, Object msg)`. |
| Message không khớp | Forward tự động, không auto-release ở handler này. | Handler tự quyết định; adapter mặc định forward. |
| Message khớp và đã xử lý | Auto-release mặc định true. | Nếu tự tiêu thụ khi override, phải release. |
| Forward accepted ByteBuf | Cần retain nếu auto-release vẫn bật. | Forward nguyên ownership thường không cần retain. |
| Phù hợp | Consumer cuối của một kiểu message; code đơn giản. | Observer/filter tổng quát, xử lý nhiều kiểu, quyền sở hữu tùy chỉnh. |

Chọn lớp theo **contract ownership**, không chỉ theo số dòng code ít hơn.

## 9. Những message wrapper cũng reference-counted

Không phải chỉ `ByteBuf` mới có ref count. Nhiều message chứa ByteBuf trong một wrapper, ví dụ:

- `DatagramPacket`: gói UDP gồm `content()` và địa chỉ sender/recipient.
- `FullHttpRequest` / `FullHttpResponse`: HTTP message với body `ByteBuf`.
- `TextWebSocketFrame` / `BinaryWebSocketFrame`: WebSocket frame mang ByteBuf.
- Những lớp implement `ByteBufHolder`, `ReferenceCounted` theo contract của Netty.

**Release wrapper** thường là đường đúng để giải phóng content theo ownership của wrapper. Không release wrapper rồi release thêm `wrapper.content()` như thể hai reference độc lập, nếu chưa retain một reference khác.

### 9.1. UDP handler: response mới, không giữ input quá callback

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import java.nio.charset.StandardCharsets;

public final class UdpReplyHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {

        // Đọc input khi còn ở trong callback.
        String command = packet.content().toString(StandardCharsets.UTF_8);

        ByteBuf reply = ctx.alloc().buffer();
        reply.writeCharSequence("ACK:" + command, StandardCharsets.UTF_8);

        // Buffer response mới, ownership chuyển sang outbound.
        ctx.writeAndFlush(new DatagramPacket(reply, packet.sender()));

        // Input DatagramPacket tự release theo handler mặc định.
    }
}
```

UDP giữ ranh giới datagram, không có stream framing TCP, nhưng vẫn chịu packet loss/out-of-order và không có flow control đáng tin cậy như TCP. `writeAndFlush` success không chứng minh peer đã nhận ACK.

### 9.2. HTTP FullHttpRequest: body không sống mãi

Với pipeline `HttpServerCodec` và `HttpObjectAggregator(maxContentLength)` phù hợp, một handler có thể nhận `FullHttpRequest`:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.FullHttpRequest;

public final class HttpSizeHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {
        int bytes = request.content().readableBytes();
        // Parse/validate khi request còn sống.
        // Nếu cần xử lý async, copy/retain content trước khi callback kết thúc.
    }
}
```

Sau callback, auto-release của `FullHttpRequest` có thể làm `request.content()` không còn hợp lệ. Đừng cất `request.content()` vào một field rồi dùng sau. Nếu ứng dụng muốn streaming body lớn, không dùng aggregator vô giới hạn; nên tiêu thụ `HttpContent` theo chunk với ownership riêng và giới hạn kích thước.

### 9.3. WebSocketFrame: tương tự nhưng có semantics protocol

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class TextFrameHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {
        ctx.writeAndFlush(
            new TextWebSocketFrame("ECHO:" + frame.text()));
        // Input frame auto-release; outbound frame mới thuộc pipeline.
    }
}
```

Một handler nhận `TextWebSocketFrame` không mặc nhiên xử lý `BinaryWebSocketFrame` hay control frames. Message **không khớp** được forward chứ không tự release ở handler này; pipeline cần có đường xử lý phù hợp. Không gửi trả chính `frame` mà không xét reference count và protocol.

## 10. Async offload: thời gian sống của input vượt ra ngoài channelRead0

### 10.1. Sai: giữ ByteBuf bằng biến Java rồi dùng trong worker

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workers.execute(() -> useBytes(msg)); // SAI: input có thể auto-release.
}
```

Worker có thể bắt đầu sau khi callback đã kết thúc. Khi đó `refCnt` của input có thể đã về 0; truy cập `msg.getByte()`, `readBytes()` hoặc `toString()` sẽ không an toàn.

### 10.2. Cách 1: copy sang byte[] có lifetime độc lập

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    final byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        workers.execute(() -> {
            // Xử lý dữ liệu heap độc lập; không giữ msg sau callback.
            blockingService(snapshot);
        });
    } catch (java.util.concurrent.RejectedExecutionException overloaded) {
        // Chính sách overload minh họa: đóng Channel.
        ctx.close();
    }
    // Auto-release msg ở lớp cơ sở dù submit thành công hay thất bại.
}
```

Ở đây `workers` là executor **có giới hạn** và `blockingService(byte[])` là hàm được ứng dụng cung cấp. Trong production cần xử lý exception tại worker, timeout và cleanup. Hạn mức kích thước payload phải được áp dụng **trước khi copy**; copy mỗi request lớn sang heap có thể gây OOM dù không leak direct memory.

### 10.3. Cách 2: retain/retainedDuplicate và release trong finally

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // View giữ thêm reference và có reader/writer index riêng.
    final ByteBuf owned = msg.retainedDuplicate();

    try {
        workers.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release(); // Worker hoàn tất ownership.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        owned.release(); // Task chưa nhận, ownership ở caller.
        ctx.close();
    }
    // Lớp cơ sở vẫn auto-release input gốc.
}
```

Điều kiện quan trọng: task không được vừa release trong worker, vừa bị release lần nữa bởi nhánh timeout/cancel. Nếu cần task cancellation và result callback cạnh tranh, thiết kế state/ownership rõ để release **đúng một lần**.

`retainedDuplicate()` chia sẻ backing memory; nó không làm dữ liệu bất biến và không tự đồng bộ đa luồng. Không cho thread khác mutate vùng nhớ trong khi worker đọc. Nếu cần dữ liệu bất biến độc lập, dùng copy.

### 10.4. Nếu worker còn phải gửi response?

Trong worker, tạo response logic, rồi chuyển về executor của context để cập nhật trạng thái per-channel:

```java
workers.execute(() -> {
    String result = blockingLookup(snapshot);
    try {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) return;
            ctx.writeAndFlush(result + "\n");
        });
    } catch (java.util.concurrent.RejectedExecutionException shuttingDown) {
        // EventLoop có thể đang shutdown.
    }
});
```

Đây chỉ là **snippet**: `snapshot` đã được copy trước đó, `StringEncoder` outbound phải có trong pipeline, `blockingLookup` cần timeout/error handling và worker executor phải bounded. Không gọi `Future.get()/join()` để đợi worker trong EventLoop. Khi request có deadline, kết quả tới muộn sau khi channel đóng cần bị bỏ qua, không giữ lại `ByteBuf` hay session vô hạn.

## 11. View buffer, slice, duplicate và quy tắc release

### 11.1. Các trường hợp dễ nhầm

| Thao tác | Có copy bytes? | Có thêm reference? | Ý nghĩa |
| --- | --- | --- | --- |
| `ByteBuf b = a` | Không. | Không. | Hai biến tham chiếu cùng object. |
| `a.slice()` | Không. | Không. | View chia sẻ bộ nhớ và reference với parent. |
| `a.duplicate()` | Không. | Không. | View/index riêng, không giữ lifetime thêm. |
| `a.retainedSlice()` | Không. | Có. | View có quyền sở hữu reference thêm. |
| `a.retainedDuplicate()` | Không. | Có. | Duplicate view, retain để giữ lifetime. |
| `a.copy()` | Có. | Bản sao có ownership riêng. | Tốn CPU/memory nhưng không chia backing bytes. |
| `a.retain()` | Không. | Có. | Chính vùng nhớ hiện tại được giữ thêm. |

Một ví dụ:

```java
ByteBuf original = Unpooled.copiedBuffer(
    "hello", java.nio.charset.StandardCharsets.UTF_8);
ByteBuf view = original.retainedSlice(1, 3); // "ell"

try {
    original.release(); // Giảm một reference.
    // view còn sống vì retainedSlice đã giữ thêm reference.
    String text = view.toString(java.nio.charset.StandardCharsets.UTF_8);
    assert "ell".equals(text);
} finally {
    view.release();
}
```

Không dùng một `slice()` thường sau khi original bị release về 0. Bất kể view nào, code phải nắm rõ **ai có nghĩa vụ release reference cuối cùng**.

### 11.2. Decoder chuyển retained slice sang handler tiếp theo

Trong một `ByteToMessageDecoder` tách frame:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
    if (in.readableBytes() < 4) return;

    int length = in.getInt(in.readerIndex());
    if (length < 0 || length > MAX_FRAME) {
        throw new CorruptedFrameException("bad length");
    }

    if (in.readableBytes() - 4 < length) return;

    in.skipBytes(4);
    out.add(in.readRetainedSlice(length)); // Ownership gửi downstream.
}
```

Snippet giả định `MAX_FRAME` được định nghĩa, length-prefix có 4 byte và đã đặt decoder trong pipeline. `ByteToMessageDecoder` quản lý cumulation; `readRetainedSlice()` giữ thêm reference để frame vẫn hợp lệ sau khi decoder chuyển tiếp và tái sử dụng/giải phóng input cumulation.

Nếu downstream là `SimpleChannelInboundHandler<ByteBuf>` mặc định, nó sẽ auto-release frame sau xử lý. Nếu downstream muốn giữ frame bất đồng bộ, nó cần thêm copy/retain và release riêng.

### 11.3. Don't retain “cho chắc” mà không có kế hoạch release

Giả sử mỗi inbound frame được `retain()` thêm nhưng không ai release reference bổ sung. Trong workload 50.000 frame/s, memory leak sẽ tăng theo tốc độ và kích thước frame, có thể làm direct memory cạn rất nhanh. Việc tăng heap hoặc watermark không giải quyết nguyên nhân leak.

Giữ buffer lâu vì đợi application ACK cũng nguy hiểm: `ChannelFuture` write success không phải bằng chứng peer đã đọc/commit. Nếu cần retry, thường an toàn hơn khi lưu **metadata/payload giới hạn** (ví dụ immutable byte[] hoặc domain object) rồi encode lại, thay vì giữ direct `ByteBuf` vô hạn.

## 12. Xử lý lỗi, close và quyền sở hữu cuối cùng

### 12.1. Khi channelRead0 ném exception

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    if (msg.readableBytes() > 8192) {
        throw new IllegalArgumentException("frame too large");
    }
    // Không release thủ công trong callback autoRelease=true.
}
```

Dù callback ném exception, handler nền vẫn release input đã được chấp nhận thông qua đường `finally` của nó. Exception sẽ đi theo cơ chế pipeline/handler và chính sách đóng hoặc phản hồi lỗi thuộc ứng dụng. **Đừng vừa tự release rồi throw** khi autoRelease vẫn bật: đó là lỗi double-release.

### 12.2. Async task bị từ chối

Khi offload bằng `retainedDuplicate()`:

- Nếu executor **chấp nhận** task, worker chịu trách nhiệm release trong `finally`.
- Nếu executor **từ chối trước khi nhận** task, code gọi phải release reference vừa giữ.
- Nếu task đã được chấp nhận nhưng bị hủy trước khi thực thi, chính sách cancellation phải đảm bảo cleanup reference đã chuyển cho task; tránh nhánh “không ai chạy finally”.
- Nếu request timeout nhưng worker vẫn đang chạy, không release buffer đang được worker sử dụng trừ khi ownership đã được chuyển theo state machine an toàn.

**Không được** gọi `release()` đồng thời từ hai nhánh cùng nghĩ mình là chủ sở hữu.

### 12.3. Đóng Channel không tự xóa mọi tài nguyên nghiệp vụ

Khi TCP child channel đóng:

- Netty xử lý pending I/O/buffer nội bộ theo contract.
- Ứng dụng vẫn phải cleanup session state, timer, worker task, request map và các reference đã retain/copy riêng.
- Callback worker có thể đến sau `channelInactive`; không gửi phản hồi mới một cách vô điều kiện và không giữ state đã đóng.
- Một `ChannelFuture` từ `writeAndFlush()` hoàn tất thành công **không** chứng minh peer đã nhận hay xử lý thông điệp.

Sử dụng cleanup idempotent: cùng một request có thể timeout, bị close và hoàn tất task gần như đồng thời. Việc release/complete một promise phải được điều phối để diễn ra đúng số lần.

## 13. Kiểm thử bằng EmbeddedChannel: kiểm chứng refCnt thay vì đoán

`EmbeddedChannel` chạy pipeline in-memory, rất phù hợp để kiểm tra **typed acceptance, auto-release, forwarding, outbound ownership**. Nó không tái hiện đầy đủ socket kernel, TLS handshake thật, UDP loss hoặc backpressure ở NIC, nên phải kết hợp integration test khi cần.

Các ví dụ sau minh họa JUnit 5 và Netty 4.1.x. Mỗi class test là độc lập hoặc có imports như chỉ ra; mọi buffer được lấy từ `readInbound()/readOutbound()` phải được release khi test sở hữu nó.

### 13.1. Test 1 — input ByteBuf đã xử lý được auto-release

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
    void acceptedByteBufIsReleasedAfterCallback() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertEquals(3, msg.readableBytes());
                    assertEquals(1, msg.refCnt());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(new byte[] {1, 2, 3});
        try {
            ch.writeInbound(input);
            assertNull(ch.readInbound());  // Handler đã consume.
            assertEquals(0, input.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test chứng minh được reference count sau callback, không cần GC hoặc chờ leak detector. Không gọi `input.release()` lần nữa khi `refCnt()==0`.

### 13.2. Test 2 — kiểu không khớp được forward, không auto-release

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class TypeMismatchForwardTest {
    @Test
    void nonmatchingByteBufPassesThroughStringHandler() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String msg) {
                    fail("ByteBuf must not be accepted as String");
                }
            }
        );

        ByteBuf original = Unpooled.wrappedBuffer(new byte[] {7, 8});
        try {
            ch.writeInbound(original);
            ByteBuf forwarded = ch.readInbound();
            assertSame(original, forwarded);
            assertEquals(1, forwarded.refCnt());
            forwarded.release();    // Test đã nhận ownership.
            assertEquals(0, original.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Nếu handler đầu đã auto-release input không khớp, `forwarded.refCnt()` sẽ không còn 1. Điều đó **không** xảy ra với cơ chế mặc định của `SimpleChannelInboundHandler<String>`.

### 13.3. Test 3 — retain trước khi forward tới handler tiếp theo

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RetainedForwardTest {
    @Test
    void bothAcceptedHandlersReleaseOneReference() {
        AtomicInteger calls = new AtomicInteger();

        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    // Retain một reference riêng cho handler sau.
                    ctx.fireChannelRead(msg.retain());
                }
            },
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    calls.incrementAndGet();
                    assertEquals(2, msg.readableBytes());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(new byte[] {1, 2});
        try {
            ch.writeInbound(input);
            assertEquals(1, calls.get());
            assertEquals(0, input.refCnt());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Hai handler đều auto-release input được chấp nhận. Handler đầu đã retain để đường tiếp theo sở hữu reference riêng, nên sau cả hai callback kết thúc `refCnt==0`. Không làm test sai bằng cách cố forward không retain để gây double-release ngoài môi trường thử nghiệm có kiểm soát.

### 13.4. Test 4 — echo outbound bằng retain, rồi test release

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OutboundRetainTest {
    @Test
    void echoTransfersOneReferenceToOutbound() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.writeAndFlush(msg.retain());
                }
            }
        );

        ByteBuf original = Unpooled.copiedBuffer(
            "ping", StandardCharsets.UTF_8);
        try {
            ch.writeInbound(original);
            ByteBuf outbound = ch.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals("ping",
                    outbound.toString(StandardCharsets.UTF_8));
                assertEquals(1, outbound.refCnt());
            } finally {
                outbound.release(); // Test nhận ownership outbound.
            }
            assertEquals(0, original.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test này dùng `EmbeddedChannel` không có TCP socket, nên outbound có thể là chính `ByteBuf` ban đầu. Kết quả chỉ chứng minh quy tắc reference count của pipeline thử nghiệm.

### 13.5. Test 5 — tắt autoRelease thì phải release thủ công

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ManualReleaseTest {
    @Test
    void autoReleaseFalseRequiresApplicationCleanup() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>(false) {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    try {
                        assertEquals(1, msg.readableBytes());
                    } finally {
                        msg.release();
                    }
                }
            }
        );

        ByteBuf original = Unpooled.wrappedBuffer(new byte[] {9});
        try {
            ch.writeInbound(original);
            assertEquals(0, original.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Với `super(false)` hoặc constructor `(false)`, handler nền **không release** accepted message, nên test chỉ pass về refCnt=0 vì code ứng dụng đã release.

### 13.6. Test 6 — wrapper DatagramPacket được auto-release

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.DatagramPacket;
import java.net.InetSocketAddress;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DatagramAutoReleaseTest {
    @Test
    void acceptedDatagramPacketReleasesItsContent() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<DatagramPacket>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, DatagramPacket packet) {
                    assertEquals(4, packet.content().readableBytes());
                }
            }
        );

        ByteBuf body = Unpooled.wrappedBuffer(
            new byte[] {1, 2, 3, 4});
        DatagramPacket packet = new DatagramPacket(
            body, new InetSocketAddress("127.0.0.1", 9000));

        try {
            ch.writeInbound(packet);
            assertEquals(0, packet.refCnt());
            assertEquals(0, body.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test giả lập inbound packet qua pipeline, không gửi UDP thật. Nó minh họa release của wrapper đã được nhận; nếu cần xem hành vi peer, socket/OS và packet loss, phải có integration test UDP riêng.

### 13.7. Danh mục kiểm thử bổ sung

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| `channelRead0` ném exception | Input đã được chấp nhận vẫn auto-release (theo đường finally). |
| Handler lọc `String` nhận `ByteBuf` | Không gọi `channelRead0(String)`; ByteBuf forward đúng. |
| Forward accepted input không retain trong môi trường test | Tái hiện vi phạm ownership/double-release để hiểu nguyên nhân. |
| Offload task bị executor từ chối | Reference vừa retain được release bởi submitter. |
| Async task giữ `retainedDuplicate` rồi hoàn tất | Worker release cuối cùng, không leak. |
| Async task bị cancel trước khi chạy | State cleanup release đúng một lần. |
| FullHttpRequest có body | Auto-release wrapper làm content hết lifetime khi không retain. |
| Outbound encoder fail hoặc Channel đóng sớm | Promise thất bại, không double-release buffer. |
| Client đọc chậm | Pending outbound có hạn và producer phản ứng backpressure. |
| TCP decoder nhận frame chia nhỏ | Không giữ ref ngoài lifetime hoặc phát frame chưa đủ. |

## 14. Nhận diện leak và double-release trong vận hành

### 14.1. Hai nhóm lỗi có dấu hiệu khác nhau

**Use-after-release / double-release** thường lộ sớm qua:

- `IllegalReferenceCountException` khi truy cập buffer đã `refCnt==0`.
- Stack trace ở `release()` lần thứ hai hoặc ở thao tác đọc/ghi.
- Lỗi ngẫu nhiên khi callback bất đồng bộ chạy sau khi handler auto-release.

**Memory leak** có thể im lặng lâu hơn:

- Direct memory/RSS tăng dù traffic và connection count ổn định.
- Allocator pooled buffers không được tái sử dụng đúng kỳ vọng.
- JVM gặp lỗi thiếu direct memory, GC pressure hoặc throughput giảm.
- Netty leak detector báo reference-counted object không được release đúng.

Tuy nhiên, không phải mọi lần tăng direct memory đều là leak: pooled allocator có thể **giữ vùng nhớ để tái sử dụng**, outbound queue có thể tích tụ vì peer đọc chậm, và một số buffer còn đang sở hữu hợp lệ bởi request in-flight. Cần nhìn đồng thời metrics, queue, lifetime và stack ownership.

### 14.2. ResourceLeakDetector

Netty có `ResourceLeakDetector` hỗ trợ phát hiện một số đối tượng reference-counted bị bỏ quên release. Các mức như `SIMPLE`, `ADVANCED` và `PARANOID` có chi phí giám sát khác nhau. Có thể tăng mức phát hiện trong môi trường test để điều tra; **không mặc định bật mức đắt nhất trên toàn bộ production** mà chưa đo overhead.

Leak detector dựa trên cơ chế quan sát/GC và sampling tùy mức, nên **không phải một phép kiểm tra deterministic** cho từng test case. Trong unit test, hãy tự khẳng định `refCnt()` đúng trước/sau callback; dùng leak detector để bổ sung góc nhìn khi cần.

### 14.3. Vì sao safeRelease không phải phép “chữa toàn diện”?

`ReferenceCountUtil.safeRelease(msg)` được thiết kế để cố gắng release và không ném lỗi ra caller trong một số tình huống, nhưng **không biến ownership sai thành đúng**. Nếu code release trùng, việc che exception có thể làm khó tìm nguyên nhân. Chỉ dùng công cụ này khi cleanup policy thật sự cần và hiểu hậu quả, không rải mọi nơi thay vì xác định ai sở hữu buffer.

### 14.4. Checklist khi gặp IllegalReferenceCountException

1. Xác định **handler nào** nhận message, kiểu Java có khớp `I` không.
2. Kiểm tra `SimpleChannelInboundHandler` có `autoRelease=true` hay `super(false)`.
3. Message đã được **consume, forward hay write outbound**?
4. Nếu forward accepted input, có `retain()` hoặc chuyển hẳn ownership khi autoRelease=false không?
5. Nếu dùng worker/timer, input còn sống lúc task chạy không?
6. Có ai gọi `release()` trong callback mặc dù nền handler đã auto-release không?
7. Có view `slice()/duplicate()` sống lâu hơn parent mà không retain không?
8. Outbound encoder/handler có drop message nhưng quên release/fail promise không?
9. Có timeout và close đua nhau cleanup cùng reference không?
10. Tái hiện với `EmbeddedChannel` và assert `refCnt()` ở từng ranh giới chuyển ownership.

## 15. Backpressure, EventLoop và lifecycle: autoRelease không giải quyết mọi thứ

### 15.1. Tự giải phóng input không phải giới hạn bộ nhớ hệ thống

Giả sử handler auto-release `ByteBuf` ngay khi đọc xong, nhưng mỗi request lại copy 1 MiB sang `byte[]` và đẩy vào queue không giới hạn. Dù không leak direct buffer inbound, heap vẫn có thể tăng theo backlog. Vì vậy phải kết hợp:

- Giới hạn frame/message size và tốc độ nhận request.
- Bounded business executor/queue cho API blocking.
- Giới hạn số request in-flight cho toàn hệ thống và mỗi client.
- Outbound `WriteBufferWaterMark`, `isWritable()` và `channelWritabilityChanged()`.
- Deadline, timeout và cleanup khi `channelInactive`.
- Metrics direct memory, heap, queue depth, p99 latency và error/rejection rates.

```mermaid
flowchart LR
    A["TCP/UDP inbound"] --> B["Decoder / frame limit"]
    B --> C["SimpleChannelInboundHandler"]
    C --> D["Consume + autoRelease input"]
    C --> E["Optional copy/retain cho async"]
    E --> F["Bounded executor / in-flight"]
    F --> G["Outbound write / ChannelPromise"]
    G --> H["Watermark và slow-consumer policy"]
    H --> I["Socket"]
    F -. "timeout/close/cancel" .-> J["Cleanup ownership và pending state"]
```

### 15.2. Không giữ EventLoop để đợi reference “được giải phóng”

Một `EventLoop` thường phục vụ nhiều `Channel`. Không dùng `Thread.sleep()`, `Future.get()` hoặc `ChannelFuture.sync()` trong `channelRead0` để “đợi worker xong rồi release” hoặc để chờ `isWritable()==true`. Blocking có thể trì hoãn I/O và timer của các connection khác.

Nếu cần delay nhẹ, dùng `ctx.executor().schedule()`; nếu cần xử lý blocking, chuyển sang bounded executor; nếu muốn biết write hoàn tất, dùng `ChannelFuture.addListener()`. Những cơ chế đó không thay thế contract reference count: buffer nào vẫn do ứng dụng giữ cần release ở đúng thời điểm.

### 15.3. Bảo mật TLS và protocol framing

Khi pipeline có `SslHandler`, byte từ TCP được giải mã trước khi đi tới protocol decoder. `SimpleChannelInboundHandler<ByteBuf>` có thể nhận plaintext frame sau decoder; input đó vẫn reference-counted và cần quản lý ownership như bình thường.

TLS handshake thành công **không** thay đổi mặc định auto-release của handler. Ghi response qua `ctx.writeAndFlush` phải đi qua đúng outbound encoder và `SslHandler`, tránh bypass pipeline. Và như với TCP thường, `ChannelFuture` write success không đồng nghĩa peer đã parse hoặc commit nghiệp vụ.

### 15.4. Theo dõi shutdown đúng vòng đời

Trong graceful shutdown:

1. Ngừng accept request mới và giới hạn công việc mới.
2. Cho các request đang xử lý drain trong deadline.
3. Hủy timeout còn chờ, hoàn tất/fail promise của request đúng một lần.
4. Đảm bảo mọi `ByteBuf` đã retain cho worker/retry có cleanup path.
5. Đóng các Channel và chờ close future từ thread phù hợp.
6. Shutdown business executor và `EventLoopGroup` mà không block I/O thread.

Đóng một Channel không thay thế việc dọn một `ByteBuf` được ứng dụng retain trong hàng đợi độc lập.

## 16. Bài thực hành và câu hỏi tự kiểm tra

### 16.1. Bài tập A — vẽ sơ đồ reference count

Với `SimpleChannelInboundHandler<ByteBuf>` có autoRelease=true và input ban đầu `refCnt=1`, dự đoán ref count trong ba trường hợp:

- Chỉ đọc nội dung rồi return.
- Gọi `ctx.fireChannelRead(msg.retain())` tới handler nhận tiếp và release.
- Gọi `ctx.writeAndFlush(msg.retain())` tới outbound và consumer cuối release.

**Đáp án:** sau khi mọi consumer hoàn tất, refCnt tương ứng đều phải về 0. Riêng ở hai trường hợp sau, reference được retain phải thuộc về consumer mới; không được tự release trùng ở handler ban đầu.

### 16.2. Bài tập B — thay đổi autoRelease

Tạo một handler dùng `super(false)`. Viết hai biến thể:

1. Consume input và release trong `finally`.
2. Forward nguyên input sang handler tiếp theo mà không tự release.

Dùng `EmbeddedChannel` xác minh ref count về 0 sau consumer cuối. Thử cố tình thêm `retain()` ở biến thể forward mà không có release tương ứng, xem ref count tăng bất thường và giải thích memory leak.

### 16.3. Bài tập C — TCP, UDP, HTTP/WebSocket

Thiết kế bốn pipeline có handler kiểu:

- `ByteBuf` sau length-prefixed TCP frame decoder.
- `DatagramPacket` trên UDP channel.
- `FullHttpRequest` sau HTTP aggregator.
- `TextWebSocketFrame` sau WebSocket codec.

Với từng kiểu, chỉ rõ **input object nào bị auto-release**, có content reference-counted hay không, cách tạo response độc lập và nơi cần retain/copy khi offload. Phân biệt forwarding message không khớp kiểu với message đã được accepted.

### 16.4. Bài tập D — async và overload

Cho handler nhận `ByteBuf` rồi thực hiện I/O đồng bộ qua bounded worker pool. Thử:

1. Không retain/copy và đọc buffer ở worker → trường hợp sai.
2. Copy sang `byte[]` → không cần giữ inbound buffer.
3. Retained duplicate → worker release trong `finally`.
4. Executor reject/timeout/channel close → xác định ownership và cleanup đúng một lần.

Đo worker queue, direct memory, throughput và p99. Không thử gây memory leak ở production.

### 16.5. Câu hỏi tự kiểm tra

1. `SimpleChannelInboundHandler<I>` mặc định auto-release input trong trường hợp nào?
2. Khi `acceptInboundMessage(msg)==false`, message có bị handler đó release không?
3. Tại sao `SimpleChannelInboundHandler<String>` nhận `ByteBuf` không tự decode thành String?
4. Với `SimpleChannelInboundHandler<ByteBuf>`, khi nào được gọi `ctx.writeAndFlush(msg.retain())`?
5. Tại sao `ctx.fireChannelRead(msg)` trong `channelRead0` với autoRelease=true là sai ownership?
6. Với `super(false)`, cách forward nguyên reference mà không leak là gì?
7. `ChannelInboundHandlerAdapter` consume `ByteBuf` thì ai phải release?
8. Vì sao `ReferenceCountUtil.release(String)` không tương đương giải phóng một direct buffer?
9. Khi release `DatagramPacket`, vì sao không nên release thêm `packet.content()`?
10. `FullHttpRequest.content()` có hợp lệ để đọc trong worker sau callback nếu chưa retain/copy không?
11. `slice()` khác `retainedSlice()` ở quyền giữ lifetime như thế nào?
12. Vì sao gán `ByteBuf b = a` không tăng ref count?
13. Điều gì phải xảy ra với reference mới khi executor từ chối task?
14. Một `ChannelFuture` ghi thành công có xác nhận peer xử lý xong response không?
15. Vì sao Netty leak detector và assert `refCnt()` trong unit test phục vụ hai mục đích khác nhau?
16. `autoRelease` có tự giới hạn business executor queue hoặc outbound pending bytes không?
17. Khi timeout và channel close cạnh tranh với worker completion, cần bảo đảm điều gì về release?
18. Nếu một handler nhận `WebSocketFrame` không khớp subtype, input tiếp tục đi đâu?
19. Vì sao `ctx.writeAndFlush()` vẫn cần đúng thứ tự encoder/TLS dù reference count đã chuẩn?
20. Khi thiết kế graceful shutdown, những resource nào bên ngoài Netty outbound buffer vẫn cần cleanup?

**Kết luận:** `SimpleChannelInboundHandler<I>` giúp xử lý message theo kiểu rất gọn, nhưng đi kèm một quy tắc mạnh: **message khớp kiểu thường tự release sau `channelRead0`; message không khớp được forward mà không auto-release tại handler đó**. Nếu cần chuyển chính input cho downstream, outbound hoặc worker, hãy **chuyển ownership rõ ràng** bằng retain/copy hoặc thiết kế autoRelease=false với cleanup đầy đủ. Kết hợp `EmbeddedChannel`, backpressure, timeout và xử lý EventLoop không chặn để việc quản lý tham chiếu vừa đúng trong unit test vừa bền vững khi có tải thực.
