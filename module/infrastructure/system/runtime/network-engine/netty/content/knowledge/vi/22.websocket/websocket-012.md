# Quản lý tham chiếu của WebSocketFrame trong Netty

## 1. Vì sao WebSocketFrame cần quản lý tham chiếu?

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client/server bất đồng bộ với Netty, kết hợp `EventLoop`, `Channel`, `ChannelPipeline`, codec và các transport TCP/UDP. Khi chuyển sang WebSocket, dữ liệu không còn được xử lý trực tiếp dưới dạng chuỗi byte tùy ý: Netty giải mã các frame theo giao thức và chuyển các đối tượng như `TextWebSocketFrame`, `BinaryWebSocketFrame`, `PingWebSocketFrame`, `PongWebSocketFrame` vào pipeline.

Điểm dễ bỏ sót: **`WebSocketFrame` là đối tượng có quản lý số lượng tham chiếu (reference counting)** vì nó chứa một `ByteBuf`. Chỉ cần lưu một frame để xử lý sau, chuyển tiếp nó sai cách hoặc phát cùng frame tới nhiều client là có thể gặp hai nhóm lỗi:

- **Rò rỉ bộ nhớ (memory leak):** không giải phóng tham chiếu còn sở hữu, đặc biệt nguy hiểm với pooled/direct memory khi hệ thống duy trì hàng chục nghìn WebSocket channel.
- **Sử dụng bộ nhớ đã giải phóng:** `IllegalReferenceCountException` hoặc đọc dữ liệu không còn hợp lệ do một thành phần `release()` frame trong khi thành phần khác vẫn dùng nó.

Ví dụ, một server chat nhận `TextWebSocketFrame` từ client A và muốn phát tới B, C. Nếu handler nhận frame rồi tự giải phóng nó, trong khi vẫn chuyển cùng frame cho hai lần ghi outbound, một client có thể nhận lỗi hoặc dữ liệu không hợp lệ. Ngược lại, nếu mỗi lần chuyển tiếp đều `retain()` nhưng không ai `release()` đúng số lần, bộ nhớ có thể tăng đều qua mỗi tin nhắn.

**Mục tiêu:** nhận diện ai sở hữu một reference tại mỗi ranh giới xử lý, phân biệt `retain`/`release` với `copy`/`duplicate`, sử dụng đúng cơ chế tự giải phóng của handler, và kiểm chứng vòng đời frame bằng `EmbeddedChannel`.

## 2. Mô hình đối tượng: WebSocketFrame, ByteBuf và refCnt

Trong Netty 4.1, các frame WebSocket kế thừa `WebSocketFrame`; lớp này dựa trên `DefaultByteBufHolder` và triển khai hành vi `ReferenceCounted` thông qua bộ đệm nội dung.

```text
WebSocketFrame (ByteBufHolder / ReferenceCounted)
 ├─ TextWebSocketFrame
 ├─ BinaryWebSocketFrame
 ├─ ContinuationWebSocketFrame
 ├─ PingWebSocketFrame
 ├─ PongWebSocketFrame
 └─ CloseWebSocketFrame
          │
          └── content() → ByteBuf (có refCnt)
```

Các phương thức quan trọng:

| API | Tác dụng | Khi dùng |
| --- | --- | --- |
| `frame.content()` | Lấy `ByteBuf` chứa payload của frame | Đọc/ghi payload trong khi reference vẫn hợp lệ |
| `frame.refCnt()` | Quan sát số tham chiếu của bộ đệm | Gỡ lỗi và kiểm thử vòng đời |
| `frame.retain()` | Tăng reference count thêm một; không sao chép dữ liệu | Cần giữ quyền truy cập sau thời điểm bên hiện tại sẽ `release` |
| `frame.release()` | Giảm reference count một; có thể giải phóng vùng nhớ khi về 0 | Khi hoàn tất quyền sở hữu tương ứng |
| `frame.copy()` | Tạo frame với dữ liệu payload được sao chép độc lập | Cần một bản dữ liệu riêng không phụ thuộc nguồn |
| `frame.duplicate()` | Tạo một view/frame khác dùng chung nội dung, **không tăng refCnt** | Chỉ an toàn khi bảo đảm vòng đời nguồn còn hiệu lực |
| `frame.retainedDuplicate()` | Tạo view/frame khác dùng chung dữ liệu **và tăng refCnt** | Gửi đến nhiều nơi mà không cần copy payload |
| `frame.touch(hint)` | Gắn gợi ý truy vết truy cập bộ nhớ nếu leak detector hỗ trợ | Điều tra leak trong môi trường kiểm thử |

**Cần phân biệt đối tượng Java và vùng nhớ payload:** hai đối tượng frame khác nhau có thể cùng trỏ tới bộ nhớ nền; hai view chia sẻ reference count của vùng nhớ đó. `duplicate()` có thể trả ra đối tượng Java mới nhưng không cấp thêm quyền sở hữu bộ nhớ.

Với bộ đệm thông thường, vòng đời có thể hình dung:

```mermaid
flowchart LR
    A["Tạo WebSocketFrame<br/>refCnt = 1"] --> B["retain()<br/>refCnt = 2"]
    B --> C["release() quyền A<br/>refCnt = 1"]
    C --> D["release() quyền B<br/>refCnt = 0"]
    D --> E["Bộ đệm không còn sử dụng được"]
```

Ví dụ đơn giản:

```java
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

TextWebSocketFrame frame = new TextWebSocketFrame("xin chào");

System.out.println(frame.refCnt()); // Thông thường là 1.
frame.retain();
System.out.println(frame.refCnt()); // 2

frame.release(); // 1: vẫn còn một quyền sở hữu hợp lệ.
System.out.println(frame.refCnt()); // 1

frame.release(); // 0: không còn quyền truy cập payload.
System.out.println(frame.refCnt()); // 0

// frame.text(); // SAI: có thể ném IllegalReferenceCountException.
```

`release()` trả về `true` khi lần gọi đó thực sự khiến reference count về 0; trả về `false` nếu vẫn còn reference khác. **Không gọi `release()` lần thứ hai chỉ vì lần thứ nhất trả về `false`**. Phải dựa vào số quyền sở hữu mà mã của mình nhận được. Một số buffer đặc biệt có hành vi quản lý khác (chẳng hạn buffer rỗng không giải phóng được); do đó đừng suy luận ownership chỉ từ việc quan sát `refCnt()`.

## 3. Quy tắc ownership tại các ranh giới pipeline

`ChannelPipeline` chuyển message qua nhiều handler. Netty không thể tự biết một handler có lưu message để dùng sau hay không; mã xử lý phải tuân theo một quy tắc nhất quán: **mỗi reference được nhận phải được chuyển giao hoặc giải phóng đúng một lần**.

| Tình huống | Bên đang sở hữu | Hành động đúng |
| --- | --- | --- |
| Handler inbound nhận frame và xử lý xong tại chỗ | Handler đang nhận, tùy cơ chế quản lý của lớp cha | `release` khi tự quản lý; để auto-release làm việc nếu dùng `SimpleChannelInboundHandler` mặc định |
| Handler inbound chuyển tiếp nguyên message cho handler sau | Chuyển quyền xuống pipeline | Gọi `ctx.fireChannelRead(msg)`; không tự `release` nếu đã chuyển giao và đang tự quản lý |
| Handler auto-release muốn chuyển tiếp frame mình nhận | Handler tự giải phóng sau callback | Gọi `ctx.fireChannelRead(frame.retain())` để trao một reference hợp lệ cho handler sau |
| Muốn dùng frame sau khi callback auto-release kết thúc | Cần quyền sở hữu mới | `retain()` trước khi callback trả về và `release()` khi công việc sau hoàn tất; hoặc copy nội dung cần dùng |
| Tạo frame mới để ghi outbound | Mã tạo frame giữ quyền sở hữu trước khi gọi write | Gọi `writeAndFlush(frame)` để chuyển quyền cho Netty; không `release` lại chỉ vì ghi chưa hoàn tất |
| Có frame tạo ra nhưng quyết định không gửi | Mã tạo frame vẫn sở hữu | `release()` trong nhánh bỏ qua |
| Phát cùng payload đến nhiều channel | Mỗi lần ghi cần một reference riêng | Dùng `retainedDuplicate()` hoặc `copy()` cho từng lần ghi; giải phóng reference gốc |

**Điểm mấu chốt:** `writeAndFlush` trả về `ChannelFuture`, nhưng mã gọi không giữ thêm quyền `release` đối với đối tượng đã giao cho pipeline. Kể cả khi future thất bại, không tự giải phóng lần nữa vì Netty thường xử lý giải phóng message trong đường ghi thất bại. Việc gọi `release` sau write rất dễ tạo double-release.

## 4. SimpleChannelInboundHandler: dễ dùng nhưng có auto-release

`SimpleChannelInboundHandler<I>` mặc định được cấu hình `autoRelease = true`. Sau khi xử lý frame **khớp kiểu I** trong `channelRead0`, lớp cha tự gọi `ReferenceCountUtil.release(msg)`. Message không khớp kiểu `I` được chuyển tiếp qua pipeline theo cơ chế của lớp cha.

### 4.1. Chỉ đọc và phản hồi bằng frame mới

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class EchoTextHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            TextWebSocketFrame inbound) {

        // text() được gọi khi inbound vẫn hợp lệ.
        String text = inbound.text();

        // Frame phản hồi có ByteBuf riêng; quyền sở hữu được chuyển cho write.
        ctx.writeAndFlush(new TextWebSocketFrame("Echo: " + text));

        // KHÔNG gọi inbound.release(): lớp cha sẽ auto-release.
    }
}
```

Khi `channelRead0` kết thúc, nếu không có ai tăng reference count, `inbound.refCnt()` thường về 0. Bản `String` tạo bằng `inbound.text()` độc lập với vùng nhớ của frame; có thể dùng nó sau callback. Không lưu `inbound.content()` hoặc bản view của buffer cho tác vụ khác nếu không có chiến lược sở hữu rõ ràng.

### 4.2. Chuyển tiếp một frame đã khớp kiểu

Trong handler dưới đây, ta chỉ xử lý frame văn bản bắt đầu bằng `/local`; các frame văn bản còn lại được gửi tiếp cho handler kế tiếp:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class CommandGate
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (frame.text().startsWith("/local")) {
            ctx.writeAndFlush(new TextWebSocketFrame("Đã xử lý tại chỗ"));
            return; // Lớp cha giải phóng frame gốc.
        }

        // Thêm một reference trước khi lớp cha auto-release.
        ctx.fireChannelRead(frame.retain());
    }
}
```

Diễn biến với frame ban đầu có `refCnt=1`: `retain()` đưa count lên 2, handler sau nhận một reference, rồi `SimpleChannelInboundHandler` tự giảm count về 1. Handler nhận tiếp chịu trách nhiệm tiêu thụ/chuyển giao reference còn lại.

**Lỗi thường gặp:**

```java
// SAI khi viết bên trong SimpleChannelInboundHandler.channelRead0:
ctx.fireChannelRead(frame);
// Sau đó lớp cha vẫn auto-release -> handler sau có thể gặp refCnt = 0.
```

Cũng **không** nên gọi `release()` trong `channelRead0` rồi trả về để lớp cha tự release lần nữa. Nếu thật sự muốn tự quản lý toàn bộ vòng đời, có thể dùng constructor `super(false)` và xây dựng trách nhiệm giải phóng rõ ràng, nhưng phần lớn handler nghiệp vụ nên giữ mặc định để giảm rủi ro.

## 5. ChannelInboundHandlerAdapter: tự quyết định chuyển giao hoặc release

`ChannelInboundHandlerAdapter` **không tự giải phóng** inbound message. Nó phù hợp khi handler xử lý nhiều kiểu message nhưng đòi hỏi kỷ luật ownership cao hơn:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class ManualOwnershipHandler extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof TextWebSocketFrame) {
            TextWebSocketFrame textFrame = (TextWebSocketFrame) msg;
            try {
                // Tiêu thụ frame tại đây, không chuyển tiếp msg gốc.
                String text = textFrame.text();
                ctx.writeAndFlush(new TextWebSocketFrame("OK: " + text));
            } finally {
                // Bắt buộc giải phóng dù xử lý phía trên có ném exception.
                textFrame.release();
            }
        } else {
            // Chuyển quyền sở hữu message không xử lý cho handler sau.
            ctx.fireChannelRead(msg);
            // KHÔNG release msg sau khi đã forward.
        }
    }
}
```

Mẫu này phân biệt hai nhánh rõ ràng: **tiêu thụ thì release; chuyển tiếp thì nhường quyền sở hữu**. Không được vừa `ctx.fireChannelRead(msg)` vừa `release(msg)` trong cùng nhánh khi không có `retain` riêng.

Nếu có handler outbound tự tùy biến encoding, cùng nguyên tắc áp dụng với `MessageToMessageEncoder` hoặc `MessageToByteEncoder`: cần hiểu hành vi tự giải phóng đầu vào do lớp codec cung cấp trước khi giữ lại hay chuyển tiếp message. Tránh giả định tất cả handler trong pipeline có cùng chính sách auto-release.

## 6. Giữ frame để xử lý bất đồng bộ

Netty xử lý nhiều kết nối trên các `EventLoop`. Một callback hoàn tất rất nhanh nhưng có thể tạo công việc chạy sau: đưa vào hàng đợi, đợi timer hoặc chuyển sang thread pool. Nếu callback thuộc `SimpleChannelInboundHandler` thì frame sẽ bị tự giải phóng ngay sau khi callback trả về.

### 6.1. Cách ưu tiên: trích dữ liệu thành đối tượng độc lập

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    String command = frame.text(); // Sao chép thành String.

    workerPool.execute(() -> {
        // Xử lý nghiệp vụ trên worker thread, không giữ ByteBuf gốc.
        String result = handleCommand(command);

        ctx.executor().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(new TextWebSocketFrame(result));
            }
        });
    });

    // Frame inbound được auto-release bình thường.
}
```

Đoạn trên minh họa `workerPool` và `handleCommand` là thành phần ứng dụng có sẵn. Trong triển khai thật, phải xử lý lỗi của worker, trường hợp executor từ chối task và việc channel đóng giữa các bước. Ưu điểm quan trọng là công việc nền không còn giữ tham chiếu vào buffer inbound.

Với payload nhị phân lớn, copy có thể tốn bộ nhớ. Nếu cần giữ nguyên `ByteBuf` cho xử lý bất đồng bộ, hãy tăng reference count trước khi trả về:

### 6.2. Retain trước khi lên lịch, release trong finally

```java
import java.util.concurrent.RejectedExecutionException;

@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    frame.retain(); // Giữ thêm 1 reference cho tác vụ chạy sau.
    try {
        ctx.executor().execute(() -> {
            try {
                // Chạy trên EventLoop; chỉ thực hiện thao tác ngắn, không blocking.
                String text = frame.text();
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(new TextWebSocketFrame("Đã nhận: " + text));
                }
            } finally {
                frame.release(); // Trả lại reference của tác vụ.
            }
        });
    } catch (RejectedExecutionException rejected) {
        frame.release(); // Task không được nhận, không ai giải phóng hộ.
        throw rejected;
    }

    // Sau khi return, SimpleChannelInboundHandler auto-release reference ban đầu.
}
```

Ở ví dụ này, `execute()` chỉ xếp công việc ngắn lên `EventLoop`; **không dùng nó để chạy tác vụ chặn I/O, sleep hoặc tính toán nặng**. Khi chuyển sang thread pool khác, cần bảo đảm callback và mã cleanup tuân theo mô hình đa luồng, và mọi nhánh hủy task đều hoàn trả reference đã giữ. Nếu timer có thể bị hủy trước khi task chạy, chỉ `release` trong callback là chưa đủ; nhánh hủy cũng cần một cơ chế cleanup chính xác và duy nhất.

Một cách khác là tạo `frame.copy()` rồi cho bên nhận quản lý độc lập, phù hợp khi yêu cầu dữ liệu bất biến hoặc vòng đời nhiệm vụ rất dài. Cần cân nhắc chi phí sao chép với rủi ro giữ một pooled buffer lớn chỉ vì một vùng dữ liệu nhỏ vẫn còn tham chiếu.

## 7. Phát một thông điệp tới nhiều WebSocket channel

Broadcast là bài toán ownership phổ biến. **Không gửi lặp lại cùng một đối tượng `WebSocketFrame` vào nhiều lần `writeAndFlush`**: mỗi lần ghi có thể tiêu thụ reference, thay đổi trạng thái đọc của encoder và hoàn tất ở thời điểm khác nhau.

Giải pháp là tạo một template frame rồi cấp cho từng lần ghi một bản sao tham chiếu riêng:

```java
import io.netty.channel.Channel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;

import java.util.Collection;

public final class Broadcaster {

    public static void broadcast(
            Collection<Channel> recipients, String text) {

        TextWebSocketFrame template = new TextWebSocketFrame(text);
        try {
            for (Channel recipient : recipients) {
                if (!recipient.isActive()) {
                    continue;
                }

                // Mỗi channel nhận một frame/view riêng và một reference riêng.
                WebSocketFrame outbound = template.retainedDuplicate();
                recipient.writeAndFlush(outbound);
                // Quyền sở hữu outbound đã trao cho pipeline ghi.
            }
        } finally {
            template.release(); // Trả reference của template.
        }
    }
}
```

Ví dụ trên giả định danh sách chỉ chứa các channel đã nâng cấp WebSocket và payload không bị chỉnh sửa sau khi broadcast bắt đầu. Mỗi `retainedDuplicate()` có chỉ số reader/writer riêng, nhưng **vẫn chia sẻ nội dung byte với template**; chỉ dùng khi coi payload là chỉ đọc. Nếu cần sửa payload riêng cho từng client, thay `retainedDuplicate()` bằng `copy()` hoặc tạo `TextWebSocketFrame` mới từ dữ liệu riêng.

Khi các channel dùng các `EventLoop` khác nhau, kết quả ghi đến từng client có thể hoàn tất không theo thứ tự. Kỹ thuật chia sẻ vùng nhớ với reference count hỗ trợ nhiều write bất đồng bộ nhưng **không thay thế** chính sách backpressure: một client chậm có thể tích lũy outbound buffer. Cần giới hạn backlog, xét `Channel.isWritable()`, điều chỉnh `WriteBufferWaterMark` và chính sách loại bỏ/đóng client khi phù hợp.

Đối với fan-out từ một **frame inbound đang nằm trong `SimpleChannelInboundHandler`**, có thể gọi `retainedDuplicate()` cho từng lần gửi ngay trong callback và để handler tự giải phóng frame đầu vào sau khi kết thúc. Không gọi `inbound.release()` thêm lần nữa.

## 8. Phân biệt copy, duplicate, retainedDuplicate và slice

Các cách lấy view ảnh hưởng trực tiếp đến lifetime:

| Tác vụ | Vùng nhớ payload | Tăng refCnt của vùng nhớ gốc? | Có thể dùng sau khi nguồn được release? |
| --- | --- | --- | --- |
| `frame.copy()` | Bản sao độc lập | Không | Có, nếu quản lý reference của bản sao đúng |
| `frame.duplicate()` | Chia sẻ vùng nhớ | Không | Không bảo đảm; chỉ an toàn nếu còn reference hợp lệ ở nơi khác |
| `frame.retainedDuplicate()` | Chia sẻ vùng nhớ | Có | Có, đến khi reference của bản retained duplicate được release |
| `frame.content().slice(...)` | View chia sẻ vùng nhớ | Không | Không bảo đảm |
| `frame.content().retainedSlice(...)` | View chia sẻ vùng nhớ | Có | Có, đến khi quyền sở hữu slice được release |

Ví dụ với retained duplicate:

```java
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;

TextWebSocketFrame source = new TextWebSocketFrame("thông điệp");
WebSocketFrame anotherView = source.retainedDuplicate();

System.out.println(source.refCnt());      // 2
source.release();                         // Còn 1 reference do anotherView giữ.
System.out.println(anotherView.refCnt()); // 1

// Có thể đọc anotherView.content() ở thời điểm này.
anotherView.release();                    // Về 0.
```

Lưu ý, `retain()` làm tăng bộ đếm của cùng nội dung, **không biến nội dung thành thread-safe để sửa đồng thời**. Truy cập đọc từ nhiều thread chỉ an toàn khi dữ liệu được công bố đúng cách, không có bên ghi sửa và các reference tồn tại trong suốt khoảng đọc. Đừng dùng `refCnt() > 0` làm phép kiểm tra rồi tin rằng bộ đệm chắc chắn an toàn đến lúc dùng: một thread khác có thể `release()` ngay sau phép kiểm tra đó.

## 9. Control frame và vị trí handler trong pipeline

`TextWebSocketFrame` và `BinaryWebSocketFrame` là hai kiểu thường gặp ở nghiệp vụ, nhưng control frame `PingWebSocketFrame`, `PongWebSocketFrame` và `CloseWebSocketFrame` **cũng mang semantics reference-counted**. Nếu handler nhận và tiêu thụ một control frame, nó phải xử lý ownership theo cùng nguyên tắc.

Ví dụ pipeline cho WebSocket server:

```java
pipeline.addLast(new HttpServerCodec());
pipeline.addLast(new HttpObjectAggregator(65536));
pipeline.addLast(new WebSocketServerProtocolHandler("/ws"));
pipeline.addLast(new EchoTextHandler());
```

`WebSocketServerProtocolHandler` có thể xử lý một số control frame trực tiếp (chẳng hạn phản hồi Ping và xử lý Close), nên handler nghiệp vụ phía sau không nhất thiết nhìn thấy mọi frame. Hành vi chuyển tiếp Pong còn tùy cấu hình, ví dụ `dropPongFrames(false)` khi chủ động theo dõi Pong.

Điều này ảnh hưởng đến **nơi ownership được chuyển giao**: nếu một handler codec/protocol đã tiêu thụ frame thì handler nghiệp vụ không được tự giải phóng lại. Chỉ xử lý những object thực sự đến callback của mình. Một `WebSocketFrame` bị bỏ qua khi viết handler không có nghĩa buffer của nó được giải phóng tự động, trừ khi handler cha hay thành phần pipeline chịu trách nhiệm đã được xác định.

## 10. Phân tích hai lỗi điển hình

### 10.1. Double release khi forward sai

```java
// Nằm trong SimpleChannelInboundHandler<TextWebSocketFrame>:
protected void channelRead0(ChannelHandlerContext ctx,
                            TextWebSocketFrame frame) {
    ctx.fireChannelRead(frame); // SAI: không retain.
}
```

Luồng diễn ra: frame vào với `refCnt=1` → handler chuyển tiếp reference mà nó còn đang sở hữu → callback kết thúc và lớp cha `release` xuống 0 → handler tiếp theo có thể đọc buffer đã bị giải phóng. Lỗi đôi khi không lộ ngay nếu handler phía sau chạy đồng bộ trước khi lớp cha thực hiện auto-release, nhưng vẫn vi phạm hợp đồng lifetime vì handler sau có thể lưu frame hoặc xử lý bất đồng bộ.

**Sửa:** `ctx.fireChannelRead(frame.retain())`, hoặc dùng `ChannelInboundHandlerAdapter` với nghĩa vụ chuyển giao rõ ràng.

### 10.2. Memory leak khi lưu frame trong queue

```java
// SAI: giữ frame mà không xác định ai release.
pendingFrames.add(frame.retain());
// Hàng đợi tồn tại lâu, không có nhánh giải phóng lúc timeout/đóng Channel.
```

Ở đây `retain()` là đúng để frame còn sống sau callback, nhưng queue giữ reference vô thời hạn. Mỗi đường đi cần xử lý: đã tiêu thụ, lỗi, timeout, cancel, channel đóng và shutdown. Nếu xóa queue, phải release các frame chưa bàn giao cho nơi khác. Một bất biến dễ kiểm tra: **số reference được queue nhận = số reference được chuyển giao hoặc release**.

Ví dụ drain:

```java
WebSocketFrame queued;
while ((queued = pendingFrames.poll()) != null) {
    queued.release(); // Chỉ dành cho các frame queue vẫn còn sở hữu.
}
```

Không áp dụng vòng drain này với frame đã được chuyển cho một lần `writeAndFlush`: ở thời điểm đó queue đã chuyển quyền và không còn được release reference ấy. Khi queue hỗ trợ nhiều thread, cần bảo đảm việc `poll`/xóa và chuyển quyền sở hữu là nguyên tử ở mức cấu trúc dữ liệu.

## 11. Kiểm thử vòng đời với EmbeddedChannel

`EmbeddedChannel` giúp kiểm thử các handler mà không cần mở socket thật. Trong bài này, kiểm thử quan trọng nhất là kiểm tra **reference count trước và sau nhánh xử lý**, đồng thời giải phóng những frame còn nằm trong hàng đợi inbound/outbound của EmbeddedChannel.

Ví dụ dùng JUnit 5 và Netty 4.1:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketFrameOwnershipTest {

    @Test
    void consumedFrameIsReleasedBySimpleHandler() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<TextWebSocketFrame>() {
                @Override
                protected void channelRead0(ChannelHandlerContext ctx,
                                            TextWebSocketFrame msg) {
                    assertEquals("hello", msg.text());
                }
            }
        );

        TextWebSocketFrame inbound = new TextWebSocketFrame("hello");
        assertEquals(1, inbound.refCnt());

        ch.writeInbound(inbound);
        assertEquals(0, inbound.refCnt()); // Auto-release hoàn tất.
        ch.finishAndReleaseAll();          // Dọn các message còn trong queue.
    }

    @Test
    void forwardingRetainedFrameKeepsOneReferenceForNextHandler() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<TextWebSocketFrame>() {
                @Override
                protected void channelRead0(ChannelHandlerContext ctx,
                                            TextWebSocketFrame msg) {
                    ctx.fireChannelRead(msg.retain());
                }
            }
        );

        TextWebSocketFrame inbound = new TextWebSocketFrame("forward");
        ch.writeInbound(inbound);

        TextWebSocketFrame received = ch.readInbound();
        assertNotNull(received);
        assertEquals("forward", received.text());
        assertEquals(1, received.refCnt());

        received.release();               // Quyền sở hữu của người đọc queue.
        assertEquals(0, inbound.refCnt());
        ch.finishAndReleaseAll();
    }

    @Test
    void retainedDuplicateSurvivesReleaseOfSource() {
        TextWebSocketFrame source = new TextWebSocketFrame("fanout");
        TextWebSocketFrame copy =
                (TextWebSocketFrame) source.retainedDuplicate();

        assertEquals(2, source.refCnt());
        source.release();
        assertEquals(1, copy.refCnt());
        assertEquals("fanout", copy.text());

        copy.release();
        assertEquals(0, source.refCnt());
    }
}
```

Với test có nhánh ghi outbound, có thể gọi `ch.readOutbound()` để lấy message, xác minh nội dung và `release()` khi kết thúc. Nếu không đọc từng message thì `finishAndReleaseAll()` là bước cleanup cần thiết.

Mở rộng kiểm thử cho hệ thống thật:

1. Chuyển tiếp inbound frame qua nhiều handler và kiểm tra không có frame nào bị release trước khi handler cuối xử lý.
2. Broadcast một payload đến nhiều `EmbeddedChannel` hoặc channel test; bảo đảm từng outbound frame được release đúng một lần.
3. Tạo nhánh ngoại lệ trong callback và xác nhận `try/finally` vẫn giải phóng reference thuộc handler.
4. Mô phỏng task bất đồng bộ bị từ chối hoặc hủy; kiểm tra không còn reference kẹt trong queue.
5. Bật leak detection trong môi trường test/load test để tìm code path bỏ quên release; tránh dựa hoàn toàn vào một test chạy nhanh vì leak detector lấy mẫu.

## 12. Quan sát memory leak trong vận hành

Khi thấy direct memory tăng mà heap tương đối ổn định, hoặc xuất hiện cảnh báo `LEAK: ByteBuf.release() was not called`, cần điều tra đường đời của từng frame. Netty có `ResourceLeakDetector`, có thể cấu hình mức độ phát hiện phù hợp cho môi trường kiểm thử. Ví dụ khi cần điều tra sâu bằng system property:

```text
-Dio.netty.leakDetection.level=advanced
```

Mức `advanced` bổ sung thông tin truy vết hữu ích nhưng có chi phí tài nguyên. Không nên bật cấu hình `paranoid` cho mọi hệ thống production mà chưa đánh giá overhead. `touch("đang chờ broadcast")` có thể giúp gắn điểm truy vết cho các buffer hỗ trợ leak detector.

Khi phân tích log leak, nên dò:

- Handler nào nhận một frame nhưng không forward hoặc release?
- Có đoạn lưu `frame` hoặc `frame.content()` vào field, queue, cache, future hay timer không?
- Có nhánh error/cancel/timeout bỏ qua cleanup?
- Một frame có bị write nhiều lần mà không cấp reference riêng?
- Handler đang dùng `SimpleChannelInboundHandler` mặc định hay tự quản lý trong `ChannelInboundHandlerAdapter`?

Tránh gọi `ReferenceCountUtil.safeRelease(...)` ở mọi nơi như cách che lỗi. API này hữu ích khi cleanup có thể gặp object null hoặc bất thường, nhưng việc nuốt lỗi double-release có thể làm mất dấu bug ownership cốt lõi. Cách bền vững là thiết kế rõ ràng ai sở hữu reference và tại thời điểm nào quyền đó được chuyển giao.

## 13. Checklist thực hành

Trước khi hoàn thành một handler WebSocket, hãy tự xác nhận:

- Mọi frame mình nhận được **hoặc** bị tiêu thụ và release đúng một lần **hoặc** được chuyển giao đúng một lần.
- Khi dùng `SimpleChannelInboundHandler` mặc định, không tự release frame đã được xử lý trong `channelRead0` và chỉ forward frame đã `retain`.
- Không giữ `ByteBuf`/frame qua ranh giới bất đồng bộ nếu chưa retain, copy hoặc trích xuất dữ liệu độc lập.
- Mỗi reference tăng thêm đều có nhánh giải phóng cả khi thành công, thất bại, cancel và đóng channel.
- Một message outbound sau `writeAndFlush` thuộc quyền quản lý của pipeline; không release lần hai ở caller.
- Broadcast tạo view/reference riêng cho mỗi lần ghi và giải phóng template gốc.
- Test với `EmbeddedChannel` kiểm chứng `refCnt()`, dọn inbound/outbound message và kiểm tra nhánh lỗi.

### Bài tập vận dụng

Xây dựng một WebSocket server Netty nhận `TextWebSocketFrame` và phát đến các client cùng phòng chat. So sánh ba cách gửi: tạo frame mới cho mỗi recipient, `copy()`, và `retainedDuplicate()`. Dùng `EmbeddedChannel` để đo `refCnt()` trước/sau broadcast, cố tình tạo một bản sai thiếu `retain()` để quan sát hậu quả, rồi sửa sao cho mọi nhánh hoàn tất với reference count hợp lệ. Sau đó bổ sung một queue lưu tin nhắn chờ gửi, giới hạn số lượng và bảo đảm giải phóng khi channel đóng.

## 14. Tổng kết

`WebSocketFrame` là lớp bao quanh `ByteBuf` có reference count; vì thế một frame “còn là đối tượng Java” không có nghĩa payload của nó còn hợp lệ. Hãy đọc `retain()` là **nhận thêm quyền sở hữu**, `release()` là **trả lại quyền sở hữu**, và `writeAndFlush()`/`fireChannelRead()` là **ranh giới chuyển giao**. Khi phối hợp đúng với `SimpleChannelInboundHandler`, `ChannelInboundHandlerAdapter`, `EventLoop` và kiểm thử bằng `EmbeddedChannel`, hệ thống WebSocket có thể tránh được cả memory leak lẫn lỗi dùng bộ nhớ đã giải phóng.

### Tài liệu tham khảo

- [Netty 4.1 API — WebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrame.html).
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html).
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty Wiki — Reference counted objects](https://netty.io/wiki/reference-counted-objects.html).
