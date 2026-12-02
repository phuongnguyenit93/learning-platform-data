# ReferenceCountUtil và xử lý kiểu thông điệp tổng quát

Trong chương **Quản lý tham chiếu** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, nhiều handler không chỉ nhận một loại message cố định. Một `ChannelInboundHandlerAdapter` có thể nhận tham số `Object msg` là `ByteBuf`, `ByteBufHolder`, `DatagramPacket`, chuỗi `String` đã decode hoặc đối tượng nghiệp vụ tùy biến. Với các loại có **reference counting**, handler phải quyết định rõ **giữ, chuyển tiếp hay giải phóng**. Với kiểu thông thường không reference-counted, gọi nhầm `release()` theo cách ép kiểu sẽ gây lỗi.

`ReferenceCountUtil` cung cấp các thao tác tổng quát như `retain(Object)`, `release(Object)` và `touch(Object)`, giúp viết code xử lý nhiều loại thông điệp **mà không cần ép mọi object thành `ByteBuf`**. Nhưng tiện ích này không thay thế thiết kế ownership: **ai đang giữ quyền sử dụng message, khi nào quyền được chuyển và ai chịu trách nhiệm release cuối cùng** vẫn do ứng dụng và hợp đồng handler quyết định.

> **Quy tắc vàng:** Nếu handler **tiêu thụ** một message reference-counted và không chuyển ownership, nó phải release. Nếu handler **chuyển tiếp**, nó không tự release cùng reference đó. Nếu cần **giữ để dùng sau callback**, tạo thêm reference bằng `retain()` hoặc tạo bản sao rồi bảo đảm cleanup trên mọi nhánh, kể cả cancel/error/Channel close.

Bài học kết nối trực tiếp với `ChannelPipeline`, `EventLoop`, codec, TCP/UDP, backpressure, `ByteBuf`, TLS và kiểm thử `EmbeddedChannel`. Mục tiêu không phải gọi `release` ở mọi nơi, mà là **không leak, không double-release và không use-after-release** khi message đi qua nhiều tầng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt message `ReferenceCounted` với message Java thông thường trong một callback nhận `Object`.
2. Hiểu chính xác hành vi của `ReferenceCountUtil.release`, `retain`, `touch` và `safeRelease`.
3. Thiết lập quy tắc ownership cho ba hành động: **consume**, **forward** và **async retain**.
4. Biết vì sao `ByteBufHolder` và nhiều envelope/packet cũng cần quản lý tham chiếu như `ByteBuf`.
5. Tránh lỗi khi dùng `SimpleChannelInboundHandler<Object>` với auto-release rồi lại forward message.
6. Viết server TCP có handler xử lý `Object msg`, chuyển tiếp và giải phóng đúng tầng.
7. Quản lý message khi ghi outbound, offload công việc, cancel task và Channel đóng.
8. Kiểm thử `refCnt`, đường release, mixed message types, lỗi, cancellation và leak detection.

## 2. ReferenceCounted là hợp đồng, không phải tên kiểu dữ liệu

Netty dùng giao diện `io.netty.util.ReferenceCounted` cho những đối tượng có bộ đếm tham chiếu. Những API điển hình của giao diện gồm:

- `refCnt()`: đọc số tham chiếu hiện tại.
- `retain()` và `retain(int)`: tăng số tham chiếu khi cần tạo thêm quyền giữ.
- `release()` và `release(int)`: giảm số tham chiếu; tài nguyên có thể được deallocate khi bộ đếm về 0.
- `touch()` và `touch(Object hint)`: hỗ trợ gắn dấu vết cho công cụ chẩn đoán leak khi được bật.

Một `ByteBuf` thông thường được cấp phát có bộ đếm ban đầu là 1. Khi lần release cuối khiến `refCnt()` bằng 0, dữ liệu không còn được sử dụng hợp lệ qua reference đó. Với buffer pooled, vùng nhớ có thể được Netty tái sử dụng.

```text
ByteBuf mới:         refCnt = 1
       │
       ├── retain()  refCnt = 2
       │
       ├── release() refCnt = 1
       │
       └── release() refCnt = 0  → deallocate / recycle
                                          │
                                          └── Không được tiếp tục đọc/ghi
```

**Bộ đếm tham chiếu không phải số lượng biến Java đang trỏ tới object.** Gán `ByteBuf b = a` không tự tăng `refCnt()`. Một `slice()` hoặc `duplicate()` thông thường có thể chia sẻ ref-count với buffer gốc mà **không tăng** bộ đếm; trái lại `retainedSlice()` hoặc `retainedDuplicate()` biểu thị giữ thêm reference theo API Netty.

### 2.1. Những loại message thường gặp

| Loại inbound message | Có thường dùng `ReferenceCounted`? | Ghi chú ownership |
| --- | --- | --- |
| `ByteBuf` | Có | Phổ biến khi đọc TCP byte stream, binary framing, decoder |
| `ByteBufHolder` / `DefaultByteBufHolder` | Có | Holder quản lý `content()`; release **holder**, không release cả holder và content lần nữa |
| `HttpContent`, `FullHttpRequest` / `FullHttpResponse` | Có trong các implementation Netty thông dụng | Payload HTTP có thể nằm trong `ByteBuf` được reference-counted |
| `DatagramPacket` (Netty) | Có trong mô hình envelope chứa `ByteBuf` | UDP message có content và thông tin địa chỉ; release packet theo ownership |
| `WebSocketFrame` | Có qua cấu trúc holder | Payload frame có reference counting |
| `String`, `Integer`, immutable DTO thông thường | Không | Không gọi `ByteBuf.release()` bằng ép kiểu; `ReferenceCountUtil.release(obj)` là no-op |
| Custom message | Tùy thiết kế | Có thể tự implement `ReferenceCounted` hoặc chứa một `ByteBuf` với hợp đồng cleanup riêng |

**Lưu ý:** Một POJO *chứa trường* kiểu `ByteBuf` nhưng **không implement `ReferenceCounted`** sẽ không được `ReferenceCountUtil.release(pojo)` tự động quét trường rồi release. Trách nhiệm giải phóng phải được thực hiện bởi wrapper/handler theo hợp đồng cụ thể.

### 2.2. Ownership đi theo message, không đi theo tên handler

Giả sử pipeline:

```mermaid
flowchart LR
    A["Socket inbound"] --> B["FrameDecoder"]
    B --> C["AuditHandler"]
    C --> D["BusinessHandler"]
    D --> E["TAIL"]
    C -. "forward: chuyển quyền" .-> D
    D -. "consume: release" .-> F["refCnt → 0"]
```

- Decoder tạo/trao message cho pipeline với trách nhiệm sở hữu đã xác định.
- Handler C chỉ quan sát rồi **forward** message sang D; C không release reference đã chuyển.
- Handler D xử lý xong và **không forward**, nên D release nếu message là reference-counted.
- Nếu D giữ message cho một task khác, nó phải tạo quyền sở hữu rõ ràng trước khi callback hoàn tất.

Không thể quyết định “có release không” chỉ từ kết quả `msg instanceof ByteBuf`: điều kiện **consume hay forward** quan trọng tương đương loại message.

## 3. Các API của ReferenceCountUtil

`io.netty.util.ReferenceCountUtil` làm việc với tham số tổng quát `Object`. Những phương thức chính:

| Phương thức | Với object implement `ReferenceCounted` | Với object thông thường | Ý nghĩa thực tế |
| --- | --- | --- | --- |
| `ReferenceCountUtil.retain(msg)` | Gọi `retain()`, tăng bộ đếm | Trả lại object không thay đổi | Tạo thêm quyền giữ reference khi cần |
| `ReferenceCountUtil.retain(msg, n)` | Tăng bộ đếm `n` | Không làm gì | Chỉ dùng khi có kế hoạch hoàn trả đủ `n` references |
| `ReferenceCountUtil.release(msg)` | Gọi `release()` | Trả `false`, không làm gì | Trả lại một quyền sở hữu |
| `ReferenceCountUtil.release(msg, n)` | Giảm số tham chiếu `n` | Trả `false` | Dành cho ownership được đếm rõ ràng |
| `ReferenceCountUtil.touch(msg)` | Ghi dấu chẩn đoán nếu object hỗ trợ | Không làm gì | Truy vết đường đi của message |
| `ReferenceCountUtil.touch(msg, hint)` | Gắn hint khi leak detector hỗ trợ | Không làm gì | Gắn ngữ cảnh cho các lần thao tác buffer |
| `ReferenceCountUtil.safeRelease(msg)` | Thử release, bắt/log lỗi phát sinh | Không làm gì | Cleanup best-effort; không thay thế ownership đúng |

**Chi tiết dễ nhầm:** `release(msg)` trả `true` **khi lần giảm bộ đếm thực sự làm object được deallocate**. Nó trả `false` khi `msg` không reference-counted **hoặc** khi đã release một lần nhưng bộ đếm vẫn lớn hơn 0. Do đó `false` **không có nghĩa “release không thực hiện gì”**.

Ví dụ:

```java
ByteBuf buf = Unpooled.buffer(8);  // refCnt = 1
buf.retain();                      // refCnt = 2

boolean first = ReferenceCountUtil.release(buf);  // false; refCnt = 1
boolean second = ReferenceCountUtil.release(buf); // true;  refCnt = 0
boolean third = ReferenceCountUtil.release("text"); // false; no-op

// Không sử dụng buf sau khi refCnt đã về 0.
```

Đây là ví dụ trạng thái. Cần import `io.netty.buffer.ByteBuf`, `Unpooled` và `io.netty.util.ReferenceCountUtil` khi chạy.

### 3.1. Vì sao không viết `((ByteBuf) msg).release()` trong handler tổng quát?

Một handler kiểu `channelRead(ctx, Object msg)` có thể nhận `String` sau `StringDecoder`, một HTTP object dạng `ByteBufHolder`, hoặc custom DTO. Ép kiểu `ByteBuf` sẽ gây `ClassCastException` với những trường hợp khác.

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        consumeMessage(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
```

Mẫu trên phù hợp khi handler **chịu trách nhiệm cuối cùng** với message và `consumeMessage` chỉ mượn nội dung trong phạm vi callback. `ReferenceCountUtil.release` gọi release đúng cho `ReferenceCounted`, còn đối với `String`, `Integer` hay object thông thường thì không thao tác gì.

**Không copy mẫu này vào một handler đang forward message.** Nếu `consumeMessage` đã chuyển ownership cho một nơi khác, `finally release(msg)` có thể tạo double-release hoặc use-after-release.

### 3.2. `retain(Object)` không biến object thành thread-safe

`ReferenceCountUtil.retain(msg)` chỉ tăng ref-count (nếu object hỗ trợ). Nó **không**:

- Sao chép dữ liệu.
- Khóa nội dung để khỏi bị sửa.
- Bảo đảm decoder/handler khác sẽ không thay `readerIndex`.
- Dừng task đang xử lý khi request bị cancel.
- Giữ toàn bộ Java object graph của một POJO không implement `ReferenceCounted`.

Nếu cần dữ liệu **độc lập** giữa các thread hoặc giữa lifetime không liên quan, hãy cân nhắc `ByteBuf.copy()`, snapshot `byte[]` hoặc DTO bất biến, rồi đặt quota cho lượng dữ liệu copy.

### 3.3. `touch(Object, hint)` dùng để làm gì?

`touch` không tăng hoặc giảm `refCnt`; nó là dấu vết để công cụ leak detection của Netty có thể giúp lần theo đường đi của một object đang được theo dõi.

```java
ReferenceCountUtil.touch(msg, "after frame decoder");
ctx.fireChannelRead(msg);
```

Một số hint có thể hữu ích: `"decoded"`, `"queued-business-task"`, `"handed-to-outbound"`. Không đưa password, token, PII hoặc toàn bộ payload vào hint. Hint chỉ hữu ích khi cơ chế tracking tương ứng hoạt động; gọi `touch` **không tự chứng minh** sẽ có log leak.

### 3.4. `safeRelease` không có nghĩa release “an toàn để gọi bao nhiêu lần cũng được”

`safeRelease(msg)` cố bắt/log ngoại lệ khi release thất bại, thường hữu ích trong nhánh cleanup best-effort. Tuy nhiên:

- Nó không tự xác định chính xác owner.
- Nó không biến một lần release trùng thành hành vi đúng.
- Nó có thể làm bug ownership ít lộ rõ hơn nếu bị dùng bừa bãi.
- Nó không giải quyết việc buffer đã bị dùng sau release.

Trong phần xử lý chính và unit test, thường ưu tiên `release(msg)` với quy tắc owner rõ ràng để lỗi hiện ra; dùng `safeRelease` có chủ đích khi đang cố gắng dọn tài nguyên trong một đường lỗi khác, đồng thời vẫn phải quan sát log/metrics.

## 4. Ba hành động khác nhau: consume, forward và giữ thêm

Đối với mỗi inbound `msg`, handler phải chọn hành động.

```mermaid
flowchart TD
    IN["channelRead(ctx, Object msg)"] --> DEC{"Handler làm gì?"}
    DEC -->|"Consume, kết thúc ở đây"| CON["Xử lý trong callback"]
    CON --> REL["ReferenceCountUtil.release(msg)"]
    DEC -->|"Forward cho handler sau"| FOR["ctx.fireChannelRead(msg)"]
    FOR --> NEXT["Downstream nhận ownership"]
    DEC -->|"Dùng sau callback"| RET["retain/copy và tạo owner riêng"]
    RET --> TASK["Task / callback sau"]
    TASK --> FIN["Release reference giữ thêm khi xong"]
    RET --> OWN["Reference inbound gốc: forward hoặc release"]
```

### 4.1. Consume: release đúng một lần

```java
public final class DropHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(
            ChannelHandlerContext ctx, Object msg) {
        try {
            // Handler cố ý chặn và không forward message.
            System.out.println("Dropped: " + msg.getClass().getSimpleName());
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

`DropHandler` là **điểm tiêu thụ cuối** của message, không gọi `ctx.fireChannelRead(msg)`. Nó dùng được cho `ByteBuf` và kiểu object khác. Tuy nhiên, việc drop message là **chính sách của ứng dụng**; không được cài handler này trước codec/handler nghiệp vụ khi không thực sự muốn loại bỏ dữ liệu.

### 4.2. Forward: chuyển ownership, không release sau đó

```java
public final class PassThroughHandler
        extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(
            ChannelHandlerContext ctx, Object msg) {
        ReferenceCountUtil.touch(msg, "pass-through");
        ctx.fireChannelRead(msg); // Downstream nhận message.
        // KHÔNG release(msg) ở đây.
    }
}
```

**Vì sao?** Nếu downstream là `SimpleChannelInboundHandler<ByteBuf>` có auto-release, nó sẽ giải phóng message sau khi xử lý. Nếu upstream lại gọi `release` sau `ctx.fireChannelRead`, một buffer có thể bị giải phóng **hai lần** hoặc bị giải phóng trong lúc handler sau vẫn cần dùng.

Ở đường forward, việc thay đổi reader/writer indices trước khi chuyển tiếp phải được thực hiện có chủ đích. Nếu handler chỉ cần quan sát vài byte, dùng `getByte(index)` thay vì `readByte()` khi không muốn tiêu thụ dữ liệu của handler sau.

### 4.3. Chọn consume hoặc forward theo điều kiện

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean transferred = false;
    try {
        if (shouldForward(msg)) {
            // Đánh dấu đã chuyển TRƯỚC khi gọi tiếp downstream:
            // nếu downstream lỗi, owner của message đã là downstream.
            transferred = true;
            ctx.fireChannelRead(msg);
            return;
        }
        handleLocally(msg);
    } finally {
        if (!transferred) {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

Đây là **khung minh họa**, giả định `shouldForward` và `handleLocally` do ứng dụng định nghĩa. Cần đảm bảo `handleLocally` không tự giữ/chuyển ownership; nếu có, thêm nhánh ownership tương ứng. Biến `transferred` quan trọng vì một exception sau khi đã chuyển tiếp **không** có nghĩa handler upstream được quyền release lại message.

### 4.4. Giữ thêm: hai quyền sở hữu độc lập

Ví dụ handler muốn vừa **forward một ByteBuf** cho downstream, vừa giữ nó cho một tác vụ bất đồng bộ:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Tạo một reference bổ sung cho nhánh async.
    ReferenceCountUtil.retain(msg);

    try {
        enqueueAsyncAudit(msg); // Phải sở hữu reference giữ thêm.
    } catch (RuntimeException e) {
        // Không bàn giao được reference async.
        ReferenceCountUtil.release(msg);
        throw e;
    }

    // Bàn giao reference inbound gốc cho pipeline sau.
    ctx.fireChannelRead(msg);
}
```

Đoạn trên **chỉ là skeleton về ownership**. `enqueueAsyncAudit` phải định nghĩa cleanup đúng cho thành công, thất bại, bị từ chối và task bị hủy **trước khi chạy**; nếu không, retain thêm sẽ tạo memory leak. Nếu `msg` là `String`, `retain`/`release` là no-op. Nếu `msg` là mutable `ByteBuf`, nhánh async và downstream có thể **đồng thời** chạm vào cùng dữ liệu; tốt hơn dùng snapshot bất biến khi cần xử lý trên executor khác.

## 5. Handler tổng quát so với SimpleChannelInboundHandler

Có hai lớp handler inbound thường được dùng nhưng **có hợp đồng ownership khác nhau**.

| Lớp | Callback thường override | Xử lý release mặc định |
| --- | --- | --- |
| `ChannelInboundHandlerAdapter` | `channelRead(ctx, Object msg)` | Không tự release inbound message bạn tiêu thụ |
| `SimpleChannelInboundHandler<I>` | `channelRead0(ctx, I msg)` | Với các message **khớp kiểu `I`** và `autoRelease=true`, release sau `channelRead0` |
| `SimpleChannelInboundHandler<I>` với `autoRelease=false` | `channelRead0(...)` | Không tự release; ứng dụng chịu trách nhiệm |
| `ByteToMessageDecoder` / `MessageToMessageDecoder` | `decode(...)` | Có hợp đồng riêng về input/output; phải đọc API tương ứng, không áp quy tắc generic một cách máy móc |

Trong `SimpleChannelInboundHandler<I>`, những message **không khớp kiểu `I`** thường được chuyển tiếp xuống pipeline. Còn với `SimpleChannelInboundHandler<Object>`, **mọi message đều khớp** kiểu Object, nên mặc định nó sẽ auto-release tất cả message mà callback xử lý, kể cả `ByteBuf`, `ByteBufHolder` và object custom implement `ReferenceCounted`.

### 5.1. Bẫy: forward trong `SimpleChannelInboundHandler<Object>`

```java
// SAI: handler tự autoRelease msg sau channelRead0.
public final class BrokenForwarder
        extends SimpleChannelInboundHandler<Object> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Object msg) {
        ctx.fireChannelRead(msg); // Downstream có thể đã release.
        // Sau callback, base class lại tự release msg.
    }
}
```

Lỗi này có thể không bộc lộ với `String` vì không có reference counting. Nhưng khi nhận `ByteBuf`, downstream có thể bị use-after-release hoặc double-release.

**Cách ưu tiên** cho handler muốn forward nhiều kiểu message: dùng `ChannelInboundHandlerAdapter` và không release khi đã chuyển ownership.

Nếu buộc phải dùng `SimpleChannelInboundHandler<Object>`, một lựa chọn là **retain trước khi forward** để cân bằng lần auto-release của handler hiện tại:

```java
// Minh họa cách cân bằng reference khi autoRelease=true.
// Vẫn cần downstream đảm bảo release reference được chuyển tiếp.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(ReferenceCountUtil.retain(msg));
}
```

Với buffer ban đầu `refCnt=1`, `retain` đưa lên 2, base class auto-release một lần về 1, downstream chịu trách nhiệm reference còn lại. Tuy nhiên, đây là mã khó đọc hơn pass-through adapter; **đừng retain chỉ để “cho chắc”** nếu không có owner tương ứng.

### 5.2. Tự release trong `SimpleChannelInboundHandler<ByteBuf>` là lỗi gì?

```java
// SAI nếu autoRelease=true (mặc định).
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf buf) {
    try {
        process(buf);
    } finally {
        buf.release();
    }
}
// Base class còn auto-release, dẫn đến double-release.
```

Nếu chọn tự quản lý release trong `channelRead0`, dùng constructor `super(false)` (auto-release tắt) hoặc thiết kế handler theo `ChannelInboundHandlerAdapter`. Không trộn các cơ chế mà không có hợp đồng rõ.

## 6. ReferenceCountUtil với ByteBufHolder và message wrapper

`ByteBufHolder` bao một `ByteBuf` bên trong, ví dụ HTTP content hoặc WebSocket frame. Netty thường cung cấp implementation mà bản thân holder cũng tham gia reference counting.

```java
ByteBuf payload = Unpooled.copiedBuffer(
    "example", StandardCharsets.UTF_8);
ByteBufHolder holder = new DefaultByteBufHolder(payload);

System.out.println(holder.refCnt()); // Thường 1.
ReferenceCountUtil.release(holder);  // Giải phóng ownership của holder.

// KHÔNG gọi payload.release() thêm cho cùng reference.
```

**Sai lầm thường gặp:**

```java
// SAI: cùng một ownership bị release hai lần.
ByteBuf content = holder.content();
ReferenceCountUtil.release(content);
ReferenceCountUtil.release(holder);
```

Một holder thường ủy quyền `refCnt/release` cho content. Nếu bạn lấy `content()` chỉ để đọc/quan sát, **release holder một lần** khi tiêu thụ xong; không release cả hai. Nếu cần dùng content ngoài đời sống của holder, tạo reference mới rõ ràng như `holder.content().retainedDuplicate()`, sau đó release reference mới độc lập.

### 6.1. DatagramPacket và message đa loại trong Netty

Netty UDP thường nhận một `DatagramPacket` chứa content `ByteBuf`, cộng địa chỉ người gửi/nhận. Thao tác giải phóng phải theo hợp đồng envelope, không tự giải phóng payload rồi lại giải phóng packet nếu cùng một ownership.

Tương tự, pipeline HTTP có thể đưa ra `HttpRequest`, `HttpContent` hoặc `FullHttpRequest`; các kiểu không giống nhau về payload/ownership. Handler generic có thể dùng `ReferenceCountUtil.release(msg)` tại **điểm consume cuối** để tránh ép kiểu `ByteBuf`, nhưng **không** có nghĩa tất cả message đều là buffer hay đều cần parser giống nhau.

### 6.2. Custom wrapper không implement ReferenceCounted

`ReferenceCountUtil.release(myPojo)` chỉ kiểm tra `myPojo` có thực sự implement `ReferenceCounted` hay không; nó không tự duyệt các trường:

```java
final class RequestEnvelope {
    final ByteBuf content;
    RequestEnvelope(ByteBuf content) {
        this.content = content;
    }
}

// Nếu RequestEnvelope không implement ReferenceCounted:
RequestEnvelope req = new RequestEnvelope(
    Unpooled.buffer(16));

ReferenceCountUtil.release(req); // no-op; content vẫn cần cleanup.
req.content.release();          // Owner hiện tại giải phóng content.
```

Khi xây loại message có payload reference-counted, hãy chọn rõ: wrapper cũng implement `ReferenceCounted` và quản lý content đúng, hoặc handler sở hữu phải có quy tắc explicit release content. Không dựa vào generic utility để giải phóng object graph.

## 7. Ví dụ hoàn chỉnh: TCP server xử lý Object message an toàn

Ví dụ Netty 4.x sau sử dụng **length-prefixed TCP**. Phía client gửi `4 byte độ dài big-endian + payload UTF-8`; `LengthFieldBasedFrameDecoder` biến byte stream thành `ByteBuf` cho từng frame. Server có:

- `TraceAndForwardHandler`: nhận `Object`, quan sát và chuyển ownership cho handler tiếp theo; **không release**.
- `GenericTerminalHandler`: nhận `Object`, đọc theo từng kiểu, trả text response rồi gọi `ReferenceCountUtil.release(msg)` trong `finally` vì handler **consume** toàn bộ message.
- `StringEncoder` trước hai handler để ghi phản hồi text UTF-8 trên đường outbound.

Đây là ví dụ TCP socket thật, dùng loopback `127.0.0.1:9098`, giới hạn frame 4096 byte và không làm nghiệp vụ blocking trên EventLoop. Nhánh `ByteBufHolder`/`String` trong terminal handler được thiết kế để **kiểm thử bằng EmbeddedChannel**, vì decoder TCP của ví dụ bình thường phát `ByteBuf`.

```mermaid
flowchart LR
    W["TCP wire<br/>[length][payload]"] --> F["LengthFieldBasedFrameDecoder"]
    F --> T["TraceAndForwardHandler<br/>forward, không release"]
    T --> G["GenericTerminalHandler<br/>consume, release trong finally"]
    G -->|"String response"| E["StringEncoder (outbound)"]
    E --> R["TCP peer"]
```

### 7.1. Mã server Java

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufHolder;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;

public final class GenericReferenceCountServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LengthFieldBasedFrameDecoder(
                                    4096, 0, 4, 0, 4))
                            // Encoder nằm trước handler tạo response.
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("trace", new TraceAndForwardHandler())
                            .addLast("terminal", new GenericTerminalHandler());
                    }
                })
                .bind("127.0.0.1", 9098)
                .sync() // Chỉ đợi ở main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9098");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    static final class TraceAndForwardHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            // Chỉ dùng touch để chẩn đoán nếu leak tracking hỗ trợ.
            ReferenceCountUtil.touch(msg, "trace-before-terminal");
            ctx.fireChannelRead(msg); // Chuyển ownership downstream.
        }
    }

    static final class GenericTerminalHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            try {
                String command;

                if (msg instanceof ByteBuf) {
                    ByteBuf data = (ByteBuf) msg;
                    // Không tiêu thụ readerIndex khi chỉ chuyển sang String.
                    command = data.toString(
                        data.readerIndex(),
                        data.readableBytes(),
                        StandardCharsets.UTF_8);
                } else if (msg instanceof ByteBufHolder) {
                    ByteBuf data = ((ByteBufHolder) msg).content();
                    command = data.toString(
                        data.readerIndex(),
                        data.readableBytes(),
                        StandardCharsets.UTF_8);
                } else if (msg instanceof String) {
                    command = (String) msg;
                } else {
                    send(ctx, "ERR unsupported message type\n");
                    return;
                }

                if ("PING".equals(command)) {
                    send(ctx, "PONG\n");
                } else if (command.startsWith("ECHO ")) {
                    send(ctx, command.substring(5) + "\n");
                } else {
                    send(ctx, "ERR unknown command\n");
                }
            } finally {
                // Terminal handler không forward nên sở hữu lần release.
                // String/POJO thường không implement ReferenceCounted:
                // ReferenceCountUtil.release() là no-op với chúng.
                ReferenceCountUtil.release(msg);
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }

        private static void send(
                ChannelHandlerContext ctx, String response) {
            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }
}
```

**Cách hiểu ownership của pipeline này:**

1. `LengthFieldBasedFrameDecoder` tạo một inbound frame `ByteBuf`, được bàn giao cho pipeline sau khi decode theo hợp đồng Netty.
2. `TraceAndForwardHandler` không sử dụng `SimpleChannelInboundHandler<ByteBuf>` auto-release; nó chỉ quan sát và gọi `ctx.fireChannelRead(msg)`. Sau đó **không release**.
3. `GenericTerminalHandler` đọc message theo kiểu thực tế. Nếu là `ByteBufHolder`, nó đọc `content()` nhưng **release holder**, không release content riêng.
4. `GenericTerminalHandler` có `finally` để cleanup kể cả khi chuyển text bị lỗi. Với `String` không reference-counted, `ReferenceCountUtil.release` không làm gì.
5. Outbound response là `String`, đi ngược pipeline qua `StringEncoder` trước khi ra TCP. Không chuyển inbound buffer trực tiếp cho outbound; do đó inbound có thể release sau khi dựng response.
6. `CLOSE_ON_FAILURE` đóng kết nối khi ghi outbound thất bại, không đồng nghĩa Future thành công xác nhận peer ứng dụng đã đọc phản hồi.
7. Frame có header dài 4 byte, và `maxFrameLength=4096` tính theo chiều dài frame mà decoder đo. Payload hợp lệ phải tuân theo giới hạn tổng này, không mặc định toàn bộ 4096 byte dành cho payload.

### 7.2. Java client thử TCP thật

Client Java dùng `DataOutputStream.writeInt` để gửi length-prefix big-endian. Phía server trả text với newline nên client đọc bằng `BufferedReader.readLine`:

```java
import java.io.BufferedReader;
import java.io.DataOutputStream;
import java.io.InputStreamReader;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class GenericReferenceCountClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9098);
             DataOutputStream out =
                 new DataOutputStream(socket.getOutputStream());
             BufferedReader in = new BufferedReader(
                 new InputStreamReader(socket.getInputStream(),
                     StandardCharsets.UTF_8))) {

            socket.setSoTimeout(5000);
            for (String command : new String[] {
                    "PING", "ECHO hello", "UNKNOWN", "PING"}) {
                byte[] payload = command.getBytes(StandardCharsets.UTF_8);
                out.writeInt(payload.length);
                out.write(payload);
                out.flush();

                String response = in.readLine();
                System.out.println(command + " -> " + response);
            }
        }
    }
}
```

Output điển hình:

```text
PING -> PONG
ECHO hello -> hello
UNKNOWN -> ERR unknown command
PING -> PONG
```

Một lỗi lệnh hợp lệ không nhất thiết đóng TCP Channel; đây chỉ là lựa chọn của giao thức ví dụ. Nếu decoder gặp frame dài vượt ngưỡng hoặc input bị cắt cụt, xử lý ngoại lệ và chính sách đóng phải được thiết kế riêng. Code mẫu ưu tiên minh họa **reference counting với nhiều loại message** chứ chưa phải server production có TLS, xác thực và quota hoàn chỉnh.

## 8. Xử lý bất đồng bộ: retain, copy, cancellation và EventLoop

### 8.1. Tại sao cần giữ thêm reference?

Một handler dạng `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release inbound buffer khi `channelRead0` kết thúc. Nếu đưa buffer thẳng vào một task chạy sau, task có thể sử dụng vùng nhớ đã được release:

```java
// SAI nếu buffer bị auto-release sau callback.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ctx.executor().schedule(() -> {
        process(input); // Có thể dùng ByteBuf đã refCnt=0.
    }, 1, TimeUnit.SECONDS);
}
```

Nếu cần sử dụng sau callback, phải **copy** hoặc **retain** kèm cleanup phù hợp.

### 8.2. Ưu tiên snapshot cho công việc trên executor khác

Nếu payload có kích thước giới hạn, một phương án rõ ownership là chuyển sang `byte[]` độc lập **trước khi callback trả về**:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    int size = input.readableBytes();
    if (size > 8192) {
        ctx.close();
        return;
    }

    byte[] snapshot = new byte[size];
    input.getBytes(input.readerIndex(), snapshot);

    try {
        boundedBusinessPool.execute(() -> {
            String result = blockingService(snapshot);
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(result + "\n");
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.close(); // Ví dụ chính sách từ chối.
    }
}
```

Đây là **đoạn trích không chạy độc lập**: `boundedBusinessPool`, `blockingService` và outbound encoder phải được cấu hình; production cần xử lý lỗi/timed-out result, thứ tự response, executor shutdown, quota theo Channel, exception ở business thread và metrics. Tuy nhiên, `snapshot` độc lập với vòng đời của `input`, giảm rủi ro use-after-release; `SimpleChannelInboundHandler` vẫn tự release inbound `ByteBuf`.

Nếu thao tác chậm có thể gây backpressure, chỉ copy payload sau khi có quota/inflight capacity; không đưa hàng nghìn snapshot vào hàng đợi vô hạn. Với payload rất lớn, cân nhắc streaming/chunking và giới hạn bộ nhớ.

### 8.3. Retain không đồng nghĩa giải quyết hết cancellation

Mẫu giữ thêm reference:

```java
ByteBuf owned = input.retainedDuplicate();

try {
    executor.execute(() -> {
        try {
            process(owned);
        } finally {
            owned.release();
        }
    });
} catch (RejectedExecutionException e) {
    owned.release(); // Task chưa được executor nhận.
    throw e;
}
```

Mã trên chỉ đúng khi executor thực sự chạy task **một lần**, task không bị hủy trước khi bắt đầu và `process` không chuyển ownership. Nếu một Future/task bị cancel **trước khi Runnable bắt đầu**, `finally` trong Runnable không chạy, gây leak. Nếu task đã bắt đầu, release ngay trong thread cancel có thể gây use-after-release.

Giải pháp production cần một **owner state machine** quản lý task và buffer, biết lúc nào consumer không còn dùng memory, và release **đúng một lần**. Không chỉ gọi `ReferenceCountUtil.safeRelease(msg)` ở cả callback, cancel listener và future listener rồi hy vọng không có double-release.

### 8.4. Retain và forward đồng thời có thể tạo race

Tăng ref-count cho phép tồn tại **hai quyền sở hữu**, không tự cô lập các thay đổi của dữ liệu:

```text
                    +--- Downstream handler: có thể thay readerIndex
ByteBuf shared ------|
                    +--- Async auditor: đọc cùng vùng nhớ
```

Nếu auditor đọc sau khi downstream chỉnh `readerIndex` hoặc ghi đè byte, kết quả có thể sai. Muốn hai bên có dữ liệu bất biến, tạo snapshot hoặc quy định rõ rằng không bên nào sửa. Với binary protocol nhạy cảm, **copy có chủ ý** thường dễ kiểm chứng hơn tối ưu “zero-copy” thiếu lifetime contract.

## 9. Outbound ownership: khi nào không được release?

Netty quản lý nhiều loại message outbound có reference counting, ví dụ `ByteBuf`. Khi gọi `ctx.writeAndFlush(buf)` và message được chuyển vào outbound pipeline, framework/handler outbound chịu trách nhiệm theo hợp đồng của thao tác. Code ứng dụng **không được release cùng reference ngay sau đó**.

```java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes("OK\n".getBytes(StandardCharsets.UTF_8));

// Chuyển ownership cho outbound pipeline.
ctx.writeAndFlush(response)
    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// SAI: response.release() ngay ở đây nếu đã chuyển ownership.
```

**Nếu cần giữ để đọc tiếp sau khi gửi**, hãy dùng quyền sở hữu bổ sung trước khi write:

```java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes("OK\n".getBytes(StandardCharsets.UTF_8));

ByteBuf localCopy = response.copy(); // Snapshot riêng để audit.
ctx.writeAndFlush(response);         // Bàn giao response cho Netty.

try {
    audit(localCopy);
} finally {
    localCopy.release(); // Chỉ release bản copy do mình sở hữu.
}
```

Đoạn trên đơn giản về ownership nhưng gọi `audit` đồng bộ. Nếu `audit` có I/O blocking hoặc CPU nặng, hãy offload sang executor có giới hạn và quản lý lifetime của `localCopy` qua completion/cancel. Không chạy blocking trên EventLoop.

### 9.1. Cẩn thận khi viết outbound handler tự tạo

Một `ChannelOutboundHandler` tùy biến có thể nhận `msg` là `ByteBuf`, `ByteBufHolder` hoặc POJO. Nếu handler quyết định **drop** message, nó phải giải phóng reference đang sở hữu và hoàn thành/thất bại `ChannelPromise` theo hợp đồng để caller không chờ vô hạn.

Nếu handler **forward** bằng `ctx.write(msg, promise)`, nó đã chuyển ownership downstream; không release cùng reference đó. Nếu handler **biến đổi** message cũ thành message mới, cần xử lý ownership của **cả hai**: release input nếu đã consume, chuyển output theo hợp đồng. Tránh vừa `ReferenceCountUtil.release(input)` vừa để một decoder/encoder base class tự release input.

### 9.2. Failed Future không tự nói ai sở hữu buffer

Một `ChannelFuture` của write có thể thất bại. Điều đó không cho phép tùy tiện gọi `ReferenceCountUtil.release(buf)` trong listener mà không kiểm tra **message đã được pipeline tiếp quản chưa**, vì Netty có cơ chế release message trên nhiều đường thất bại. Double-release trong failure listener là lỗi phổ biến.

Nếu cần giữ buffer khi write thất bại để retry, phải tạo **reference/copy riêng** và thiết kế retry với request ID/idempotency; không giả định buffer đã được trả lại cho caller chỉ vì Future bị lỗi.

## 10. Leak detection: chẩn đoán, không thay thế kiểm thử ownership

Netty hỗ trợ `ResourceLeakDetector` để ghi nhận dấu vết những đối tượng reference-counted bị bỏ mà chưa release. Ở môi trường test, có thể cấu hình mức leak detection phù hợp:

```text
-Dio.netty.leakDetection.level=advanced
```

Mức như `PARANOID` có thể hữu ích trong những test nhỏ nhưng chi phí rất cao; không nên bật mức nặng tùy tiện trong production. `ReferenceCountUtil.touch(msg, hint)` giúp bổ sung thông tin về nơi message đi qua khi leak tracker đang theo dõi.

**Không có cảnh báo leak không chứng minh không leak.** Tùy mức cấu hình, detector có sampling và GC mới quyết định khi nào có thể thấy dấu vết. Các lỗi **double-release** hoặc **use-after-release** có thể gây `IllegalReferenceCountException` mà không nhất thiết đi kèm log leak.

### 10.1. Ba loại bug cần phân biệt

| Bug | Triệu chứng | Nguyên nhân thường gặp |
| --- | --- | --- |
| **Memory leak** | Direct memory tăng, có thể thấy LEAK log | Consume mà không release; retain để async nhưng quên release khi cancel |
| **Double-release** | `IllegalReferenceCountException`, refCnt âm/đã 0 | Hai handler cùng coi mình là owner; release content và holder |
| **Use-after-release** | Buffer không truy cập được hoặc dữ liệu sai | Handler dùng view/slice sau khi owner cuối đã release |
| **Shared mutation** | Payload sai nhưng refCnt vẫn hợp lệ | Hai executor cùng sửa dữ liệu/readerIndex trên buffer chia sẻ |
| **Release nhầm outbound** | Ghi thất bại hoặc lỗi buffer | Caller release ngay sau write khi Netty đã sở hữu |

Để debug, log metadata như Channel ID, loại message, frame size và các bước chuyển quyền. Không log trực tiếp payload bí mật hoặc ByteBuf lớn vào exception/trace. Ưu tiên phân tích **đường đi từ nơi cấp phát đến owner cuối**, thay vì chỉ thêm `safeRelease` vào cuối tất cả callback.

## 11. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép bơm nhiều loại message vào pipeline mà không cần socket thật. Đây là cách đặc biệt hữu ích để chứng minh handler generic hoạt động đúng với `ByteBuf`, `ByteBufHolder` và `String`.

### 11.1. Test consume nhiều kiểu message

Test sử dụng `GenericTerminalHandler` từ server phần 7 và một pipeline **không có `StringEncoder`**, vì muốn kiểm tra outbound `String` trực tiếp:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufHolder;
import io.netty.buffer.DefaultByteBufHolder;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;

public final class GenericReferenceCountTest {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new GenericReferenceCountServer.GenericTerminalHandler()
        );

        try {
            ByteBuf ping = Unpooled.copiedBuffer(
                "PING", StandardCharsets.UTF_8);
            channel.writeInbound(ping);
            expect(channel, "PONG\n");

            if (ping.refCnt() != 0) {
                throw new AssertionError("PING ByteBuf not released");
            }

            ByteBufHolder holder = new DefaultByteBufHolder(
                Unpooled.copiedBuffer(
                    "ECHO holder", StandardCharsets.UTF_8));
            channel.writeInbound(holder);
            expect(channel, "holder\n");

            if (holder.refCnt() != 0) {
                throw new AssertionError("Holder not released");
            }

            channel.writeInbound("PING");
            expect(channel, "PONG\n");

            channel.writeInbound(Integer.valueOf(42));
            expect(channel, "ERR unsupported message type\n");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void expect(
            EmbeddedChannel ch, String expected) {
        Object response = ch.readOutbound();
        if (!expected.equals(response)) {
            throw new AssertionError(
                "Expected [" + expected + "], got [" + response + "]");
        }
    }
}
```

**Vì sao test có ý nghĩa?**

- `ByteBuf ping` được consume và release một lần, dẫn tới `refCnt() == 0`.
- `DefaultByteBufHolder` được release qua holder, dẫn tới bộ đếm nội dung giảm về 0.
- `String` và `Integer` không implement `ReferenceCounted` nên nhánh `ReferenceCountUtil.release(msg)` không ném exception.
- Không cài encoder, outbound ở `EmbeddedChannel` vẫn là `String`, phù hợp với phương thức `expect`. Nếu thêm `StringEncoder`, outbound sẽ là `ByteBuf` và test phải đọc nội dung rồi release sau khi lấy ra.

**Giới hạn:** Test này kiểm tra generic terminal handler, không chứng minh socket TCP đã thực hiện framing đúng hay kernel đã gửi dữ liệu. Đó là nhiệm vụ của integration test bằng server thật.

### 11.2. Test forward không double-release

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new GenericReferenceCountServer.TraceAndForwardHandler(),
    new GenericReferenceCountServer.GenericTerminalHandler()
);

try {
    ByteBuf input = Unpooled.copiedBuffer(
        "PING", StandardCharsets.UTF_8);

    channel.writeInbound(input);
    String reply = channel.readOutbound();

    if (!"PONG\n".equals(reply)) {
        throw new AssertionError("Wrong reply");
    }
    if (input.refCnt() != 0) {
        throw new AssertionError("Input must be released by terminal");
    }
} finally {
    channel.finishAndReleaseAll();
}
```

Mẫu này giả định các import tương ứng đã có. `TraceAndForwardHandler` không release; terminal handler giải phóng. Nếu sửa trace handler thành `ctx.fireChannelRead(msg); ReferenceCountUtil.release(msg);`, đường release sẽ bị thực hiện hai lần và test có thể phát hiện lỗi.

### 11.3. Test riêng ReferenceCountUtil không cần socket

```java
ByteBuf b = Unpooled.buffer(4);
try {
    if (b.refCnt() != 1) {
        throw new AssertionError("Unexpected initial refCnt");
    }

    ReferenceCountUtil.retain(b);
    if (b.refCnt() != 2) {
        throw new AssertionError("retain failed");
    }

    if (ReferenceCountUtil.release(b)) {
        throw new AssertionError("Not deallocated yet");
    }
    if (b.refCnt() != 1) {
        throw new AssertionError("Wrong refCnt");
    }
} finally {
    ReferenceCountUtil.release(b); // Đóng ownership còn lại.
}

if (ReferenceCountUtil.release("ordinary String")) {
    throw new AssertionError("String must not be ref-counted");
}
```

Ở test, chỉ gọi `release` khi chắc chắn có reference tương ứng. Đừng viết test “thử release thêm lần nữa xem sao” trong một pipeline thật có memory đang được các handler khác sử dụng.

### 11.4. Các ca kiểm thử cần bổ sung

| Test | Đường dữ liệu | Cần assert |
| --- | --- | --- |
| Consume ByteBuf | Frame hợp lệ | Handler release đúng một lần |
| Forward ByteBuf | Trace → terminal | Upstream không release; downstream release |
| Consume ByteBufHolder | Holder chứa payload | Release holder, không double-release content |
| Non-reference-counted | `String`, DTO | `ReferenceCountUtil.release` không làm hỏng object |
| Exception trước khi consume xong | Parser ném lỗi | `finally` release đầu vào; Channel policy xử lý exception |
| Async retain thành công | Retain → task dùng → release | Không leak, kết quả đúng |
| Executor reject | Retain/copy rồi task bị từ chối | Cleanup ngay, không để refCnt tăng |
| Cancel trước khi task chạy | Task chưa thực thi `finally` | Owner riêng vẫn release |
| Cancel khi task đang chạy | Consumer vẫn đọc buffer | Không release sớm; đợi completion an toàn |
| Outbound write thất bại | Handler tạo ByteBuf rồi write | Không double-release buffer đã giao Netty |
| Mixed pipeline types | ByteBuf, String, holder, custom DTO | Không ép kiểu sai; mỗi type có policy |
| Leak detector | Cố ý bỏ release trong test cô lập | Leak detection hỗ trợ điều tra, không dựa vào GC như assertion duy nhất |

## 12. ReferenceCountUtil trong bối cảnh TCP, UDP, TLS và codec

### 12.1. TCP stream và decoder

TCP không mang ranh giới message. `ByteToMessageDecoder`, `LengthFieldBasedFrameDecoder` và các codec khác biến byte stream thành frame ứng dụng. Một handler tổng quát không thể chỉ nhận raw `ByteBuf` rồi giả định mỗi `channelRead` tương ứng một request hoàn chỉnh.

Sau decoder, message có thể là `ByteBuf`, `String` hoặc POJO tùy pipeline. Ownership của mỗi loại đi theo hợp đồng handler/codec. Nếu dùng `StringDecoder`, phía sau không cần tự release một `ByteBuf` đã được decoder tiêu thụ; phía sau nhận `String` và `ReferenceCountUtil.release(String)` là no-op.

### 12.2. UDP DatagramPacket

Một `DatagramPacket` Netty mang payload cùng địa chỉ. Có thể đọc `packet.content()`, `packet.sender()`, `packet.recipient()` nhưng khi kết thúc message, release **packet owner**. Nếu gửi packet outbound qua Channel, bàn giao packet theo hợp đồng write; không release cả packet và content trong cùng quyền sở hữu.

### 12.3. TLS và HTTP/WebSocket message

Với TLS, `SslHandler` xử lý bản ghi mật mã, còn decoder phía sau thấy plaintext payload ở dạng các message phù hợp. Không tự giữ NIO view của pooled `ByteBuf` sau khi owner release chỉ vì dữ liệu đã qua TLS.

Với HTTP/WebSocket, nhiều đối tượng là `ByteBufHolder`, nhưng không được xem mọi `HttpRequest`, `HttpContent` hoặc POJO là cùng kiểu ref-counted. Dùng đúng handler types, hiểu auto-release của decoder/aggregator và tránh lặp release. Một `FullHttpRequest` có payload có thể cần release khi handler tiêu thụ, dù handler chỉ đọc headers và không trực tiếp gọi `content()`.

## 13. Backpressure và giới hạn tham chiếu giữ thêm

Reference counting giải quyết **lifetime**, không giải quyết **khả năng chứa dữ liệu vô hạn**. Một ứng dụng có thể retain đúng và cuối cùng vẫn release đúng, nhưng giữ quá nhiều payload trong hàng đợi khiến direct memory tăng vọt trước khi xử lý xong.

Ví dụ 20.000 Channel, mỗi Channel giữ 5 frame loại 64 KiB, chỉ riêng payload đã cần khoảng:

```text
20,000 × 5 × 64 KiB = 6,400,000 KiB ≈ 6.1 GiB
```

Chưa kể metadata, bộ đệm kernel, outbound queues, TLS buffers, allocator pools và object overhead. Do đó cần hạn chế **số message và tổng byte inflight**, không chỉ kiểm tra leak.

| Nút thắt | Tín hiệu cần quan sát | Chính sách phù hợp |
| --- | --- | --- |
| Worker/EventLoop bị blocking | Event-loop lag, p99 latency | Không block; offload bounded executor |
| Business pool đầy | Task queue length, reject count | Giới hạn inflight, trả BUSY/đóng có kiểm soát |
| Outbound backlog | `isWritable()`, watermarks | Pause producer, giảm tốc độ ghi |
| Inbound đến quá nhanh | Frame count/bytes per Channel | Quota, `autoRead` có resume, framing limits |
| Retained buffer nhiều | Active references, direct memory | Release khi completion/cancel; giảm lượng dữ liệu giữ |
| Client đóng sớm | `channelInactive`, pending jobs | Cancel/cleanup, bỏ response tới muộn |
| Lỗi codec hoặc TLS | Exceptions/user events | Dọn mọi buffer đã nhận ownership, đóng nếu trạng thái không tin cậy |

Tạm dừng `autoRead` không tự xóa buffer đã có trong kernel hoặc hàng đợi. `isWritable()` phản ánh outbound flow control, **không** chứng minh phần việc CPU/DB đang được xử lý đúng hạn. Quota và deadline theo nghiệp vụ luôn cần thiết.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Ép mọi `Object` thành `ByteBuf` | `ClassCastException` khi gặp String/holder/DTO | Kiểm tra type; dùng `ReferenceCountUtil` tại đúng điểm |
| Handler tiêu thụ `ByteBuf` mà không release | Leak direct/heap buffer | `try/finally` ở terminal owner |
| Handler forward rồi release cùng reference | Double-release/use-after-release | Chuyển ownership bằng `ctx.fireChannelRead`, không release phía trước |
| `SimpleChannelInboundHandler<Object>` forward mà không retain | Base class auto-release sau callback | Dùng `ChannelInboundHandlerAdapter`, hoặc retain/autoRelease=false có hợp đồng |
| `SimpleChannelInboundHandler<ByteBuf>` release thủ công dù autoRelease=true | Double-release | Để base class release, hoặc dùng `super(false)` và tự quản lý |
| Release `holder.content()` rồi release holder | Double-release payload | Release holder một lần |
| Dùng `release(pojo)` để mong giải phóng ByteBuf nằm trong trường | Leak | Custom wrapper có ownership rõ hoặc explicit release content |
| Retain để dùng async nhưng không release khi cancel trước khi chạy | Memory leak | Owner theo lifecycle, cleanup trên reject/cancel/close |
| Hủy task và release trong lúc task vẫn đọc buffer | Use-after-release | Chờ consumer thật sự dừng hoặc dùng snapshot độc lập |
| Gọi `safeRelease` ở mọi nhánh | Có thể che lỗi ownership | Chọn owner duy nhất, test double-release |
| Gửi outbound rồi release cùng buffer | Dữ liệu ghi lỗi, double-release | Bàn giao ownership cho pipeline |
| Gọi `refCnt()` rồi dùng check-then-act giữa nhiều thread | Race lifetime | Serialize ownership hoặc dùng state machine |
| Dùng `touch` để “giữ” buffer | Không làm refCnt tăng | `retain` hoặc copy khi cần |
| Cho queued retained buffers tăng không giới hạn | Memory pressure dù không leak | Quota/flow control và deadline |
| Giả định test không thấy LEAK là không leak | Bỏ sót bug do sampling/GC | Kiểm thử ownership và phân tích từng đường cleanup |

## 15. Bài tập thực hành

**Bài 1 — API ReferenceCountUtil.** Cấp một `ByteBuf` có `refCnt=1`, gọi `retain` rồi hai lần `release`. Ghi nhận `refCnt` và giá trị boolean của `release` ở từng bước. Vì sao `release` có thể trả false dù bộ đếm giảm?

**Bài 2 — Mixed messages.** Viết một `ChannelInboundHandlerAdapter` nhận `Object`, ghi log kiểu, xử lý `ByteBuf`, `ByteBufHolder` và `String`. Chỉ dùng `ReferenceCountUtil.release(msg)` ở nhánh consume. Thêm unit test `EmbeddedChannel` cho từng loại.

**Bài 3 — Forward trap.** Đặt một handler `SimpleChannelInboundHandler<Object>` phía trước `GenericTerminalHandler`, cố ý forward trực tiếp rồi quan sát lỗi reference count. Sửa bằng adapter hoặc retain cân bằng, giải thích ownership đã thay đổi thế nào.

**Bài 4 — Holder và content.** Tạo `DefaultByteBufHolder` từ một `ByteBuf`. Chỉ đọc `holder.content()`, release holder và kiểm tra `refCnt`. Vì sao release thêm content là sai?

**Bài 5 — Custom envelope.** Tạo POJO `RequestEnvelope` chứa `ByteBuf` nhưng không implement `ReferenceCounted`. Chứng minh `ReferenceCountUtil.release(envelope)` không release content. Thiết kế lại wrapper hoặc handler để cleanup rõ ràng.

**Bài 6 — Async audit.** Handler vừa forward buffer vừa gửi snapshot sang audit executor. So sánh cách `retain` với `copy`. Kiểm tra executor reject, task bị cancel trước khi chạy, Channel đóng và kết quả tới muộn.

**Bài 7 — Outbound ownership.** Tạo `ByteBuf` response, gọi `writeAndFlush` rồi kiểm tra listener. Giải thích vì sao không tự `release` ngay sau write. Dùng `EmbeddedChannel` xác minh outbound message được đọc rồi release bởi test nếu test trở thành owner.

**Bài 8 — ByteBuf leak detection.** Trong môi trường thử nghiệm cô lập, bật mức leak detection thích hợp và tạo một nhánh cố tình không release. Quan sát báo cáo rồi sửa. Vì sao việc không thấy LEAK không đủ để chứng minh code đúng?

**Bài 9 — Custom decoder.** Viết `ByteToMessageDecoder` phân loại frame thành `String` và custom `ByteBufHolder`. Vẽ quyền sở hữu ở mỗi chuyển tiếp, đường exception và khi Channel inactive. Không release thêm input đã thuộc trách nhiệm decoder nếu base class xử lý theo hợp đồng.

**Bài 10 — Backpressure.** Giới hạn tổng byte retained theo Channel. Khi quota đầy, tạm ngừng autoRead có kiểm soát; khi task hoàn tất và release, bật lại. Thiết kế thêm write-buffer policy cho peer đọc chậm.

**Bài 11 — UDP.** Xử lý `DatagramPacket` nhận từ client: đọc sender/content, trả phản hồi bằng packet outbound mới và release packet inbound một lần. Chỉ rõ vì sao không release cả inbound content và envelope.

**Bài 12 — State machine ownership.** Thiết kế bảng trạng thái `NEW → QUEUED → RUNNING → DONE/CANCELLED` cho một task giữ buffer; chỉ rõ tại mỗi trạng thái ai được phép release, và xử lý race khi cancel trùng completion.

### Câu hỏi tự kiểm tra

1. `ReferenceCountUtil.release(String)` trả gì và vì sao?
2. Vì sao `release(ByteBuf) == false` không nhất thiết nghĩa là không release?
3. Khi handler forward `ByteBuf`, ai là owner tiếp theo?
4. `retain()` có tạo bản sao độc lập của nội dung không?
5. `touch()` có thay đổi reference count không?
6. `safeRelease()` có cho phép release cùng buffer vô hạn lần không?
7. `SimpleChannelInboundHandler<Object>` khác adapter thường ở việc auto-release như thế nào?
8. Vì sao release cả `ByteBufHolder` và `holder.content()` là nguy hiểm?
9. Một POJO chứa `ByteBuf` có được `ReferenceCountUtil` tự giải phóng đệ quy không?
10. Nếu async task bị cancel trước khi Runnable chạy, `finally` trong Runnable có release được buffer không?
11. Vì sao `ChannelFuture` write thất bại không đủ căn cứ để caller tự release buffer đã bàn giao?
12. Có thể giữ cả buffer và view của nó trên hai thread chỉ bằng `retain` mà bỏ qua synchronization không?
13. Test `EmbeddedChannel` cần làm gì khi `readOutbound()` trả về `ByteBuf`?
14. Vì sao memory vẫn có thể tăng mạnh dù mọi reference cuối cùng được release?
15. Nếu handler có `Object msg` sau HTTP decoder, vì sao không nên ép kiểu tất cả message thành `ByteBuf`?

**Kết luận:** `ReferenceCountUtil` giúp code tổng quát thao tác an toàn hơn với các message **có và không có reference counting**, nhưng không thể tự xác định ownership đúng. Trong một `ChannelPipeline`, hãy coi mỗi message như một tài nguyên có một đường bàn giao rõ ràng: **consume thì release; forward thì không release; dùng sau callback thì retain/copy và cleanup đủ success/error/cancel**. Kiểm tra cả `ByteBufHolder`, outbound writes, executor boundaries và leak detection trước khi đưa server Netty vào vận hành.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ReferenceCountUtil](https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html)
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html)
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Netty 4.1 API — ByteBufHolder](https://netty.io/4.1/api/io/netty/buffer/ByteBufHolder.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 API — ChannelInboundHandlerAdapter](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 API — ResourceLeakDetector](https://netty.io/4.1/api/io/netty/util/ResourceLeakDetector.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
