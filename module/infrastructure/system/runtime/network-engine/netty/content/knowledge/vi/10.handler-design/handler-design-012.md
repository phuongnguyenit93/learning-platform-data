# Kiểm chứng thứ tự sự kiện khi thay đổi handler

Trong Netty, một `ChannelPipeline` gồm các `ChannelHandler` được nối theo thứ tự. Thêm, xóa, thay thế hoặc di chuyển một handler không chỉ đổi danh sách hiển thị: thao tác đó có thể làm **đường đi của sự kiện inbound/outbound thay đổi**, ảnh hưởng tới callback vòng đời (`handlerAdded`, `handlerRemoved`), codec, trách nhiệm sở hữu `ByteBuf`, độ trễ và cả các thao tác ghi đang chờ. Nếu chỉ nhìn tên handler rồi suy luận, bạn rất dễ bỏ qua một encoder, áp validation ở sai vị trí hoặc cho request cũ đi qua protocol mới giữa chừng.

Bài thuộc chương **Thiết kế Handler** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu của module là xây dựng client/server bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline, codec và các transport TCP/UDP; quản lý `ByteBuf`/reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Trọng tâm bài này là **cách kiểm chứng thực nghiệm thứ tự các sự kiện sau khi thay đổi cấu trúc pipeline**, thay vì đoán từ vị trí mã nguồn.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt **thứ tự vị trí handler** với **thứ tự thực thi event**, và hiểu điểm bắt đầu lan truyền sự kiện từ `HEAD`, `TAIL` hoặc `ChannelHandlerContext`.
2. Dự đoán thứ tự inbound (`channelRead`, `channelReadComplete`) và outbound (`write`, `flush`) khi gọi `addFirst`, `addLast`, `addBefore`, `addAfter`, `remove` và `replace`.
3. Ghi nhận `handlerAdded`/`handlerRemoved` mà không nhầm chúng với `channelActive`/`channelInactive`.
4. Dùng `EmbeddedChannel` cùng một **event trace** có thứ tự để chứng minh mỗi thay đổi pipeline ảnh hưởng ra sao.
5. Xử lý các ca khó: một handler bị thay trong khi callback đang chạy, sự kiện đã được enqueue ở executor khác, decoder đang giữ một phần frame, hay một write/promise chưa hoàn tất.
6. Giữ đúng ownership `ByteBuf`, giới hạn tải, TLS và vị trí encoder khi triển khai hot-swap handler.
7. Thiết kế chính sách chuyển phiên bản giao thức có điểm cắt rõ ràng, có khả năng rollback và test hồi quy.

**Điều kiện đầu vào:** biết `ChannelPipeline`, `ChannelHandlerContext`, `ChannelInboundHandlerAdapter`, `ChannelDuplexHandler`, TCP là dòng byte, `ChannelInitializer` và `EventLoop`. Ví dụ sử dụng API Netty 4.x, Java và JUnit 5.

## 2. Ba loại thứ tự không được đánh đồng

| Loại thứ tự | Ví dụ | Điều cần kiểm chứng |
| --- | --- | --- |
| **Vị trí trong pipeline** | `HEAD → auth → decoder → business → TAIL` | Danh sách hiện tại khi gọi `pipeline.names()` hay `pipeline.context(name)` |
| **Thứ tự propagation** | Inbound qua `auth` trước `business`; outbound chạy ngược về `HEAD` | Handler nào thực sự nhận `channelRead`, `write`, `flush`? |
| **Thứ tự theo thời gian** | `handlerAdded`, `channelRead`, `handlerRemoved` ở các thời điểm khác nhau | Có callback đang chạy, task đang đợi, kết quả async hoàn tất trễ không? |

Một thay đổi được kiểm chứng tốt phải trả lời đủ ba câu hỏi trên. Chỉ kiểm tra rằng `pipeline.names()` chứa tên handler mới **không chứng minh** sự kiện đã đi qua handler như dự định.

### 2.1. Hai hướng sự kiện

~~~mermaid
flowchart LR
    S["Socket / transport"] --> H["HEAD"] --> A["A"] --> B["B"] --> C["C"] --> T["TAIL"]
~~~

Giả sử A, B, C đều là `ChannelDuplexHandler` và đều chuyển tiếp đầy đủ:

~~~text
Inbound channelRead / channelReadComplete:
    HEAD -> A -> B -> C -> TAIL

Outbound channel.writeAndFlush(message):
    TAIL -> C -> B -> A -> HEAD

Outbound ctx.writeAndFlush(message) gọi TẠI B:
    B-context -> A -> HEAD
    (không đi qua C và không quay lại write() của chính B)
~~~

Netty tự động **bỏ qua handler không triển khai đúng hướng sự kiện**: `ChannelInboundHandlerAdapter` không nhận callback outbound `write`; `ChannelOutboundHandlerAdapter` không nhận inbound `channelRead`. Một `ChannelDuplexHandler` có thể quan sát cả hai, nếu override callback tương ứng.

### 2.2. Vị trí không đồng nghĩa có mặt trong mọi đường đi

Xem pipeline:

~~~text
HEAD -> tls -> frame -> decoder -> auth -> encoder -> business -> audit -> TAIL
~~~

Khi business gọi `ctx.writeAndFlush(reply)`, outbound bắt đầu từ **context của business** rồi đi ngược về HEAD. Handler `audit` ở phía TAIL sẽ **không thấy outbound write ấy**. Nếu bên ngoài gọi `channel.writeAndFlush(reply)`, outbound bắt đầu từ TAIL và có thể đi qua `audit`. Vì vậy một cuộc “thay đổi vị trí handler” phải kiểm chứng **từng callsite phát event**, không chỉ kiểm tra một đường đi.

## 3. Các thao tác thay đổi pipeline và ảnh hưởng dự kiến

Netty cung cấp các API thao tác handler theo tên, class hoặc instance; để dễ suy luận, ví dụ bên dưới dùng **tên duy nhất**.

| API | Trước thay đổi | Sau thay đổi | Kỳ vọng inbound |
| --- | --- | --- | --- |
| `addFirst("X", handler)` | A, B, C | X, A, B, C | X → A → B → C |
| `addLast("X", handler)` | A, B, C | A, B, C, X | A → B → C → X |
| `addBefore("B", "X", handler)` | A, B, C | A, X, B, C | A → X → B → C |
| `addAfter("B", "X", handler)` | A, B, C | A, B, X, C | A → B → X → C |
| `remove("B")` | A, B, C | A, C | A → C |
| `replace("B", "X", handler)` | A, B, C | A, X, C | A → X → C |

Nếu tất cả đều là duplex handlers, **outbound từ TAIL** đi theo thứ tự ngược lại. Nhưng nếu một handler **tiêu thụ** event mà không forward, các handler đứng sau ở hướng đang xét sẽ không nhận sự kiện. Nếu một decoder giữ lại bytes để chờ frame hoàn chỉnh, downstream có thể không nhận `channelRead` dù decoder đang ở đúng vị trí.

### 3.1. Thêm handler để bảo vệ protocol

Ví dụ pipeline ban đầu:

~~~text
HEAD -> frameDecoder -> commandDecoder -> business -> TAIL
~~~

Bạn muốn chỉ cho message đã được kiểm tra đi vào business:

~~~java
pipeline.addBefore("business", "authorize",
    new AuthorizationHandler());
~~~

Vị trí đúng về mặt cấu trúc là:

~~~text
HEAD -> frameDecoder -> commandDecoder -> authorize -> business -> TAIL
~~~

Nhưng chưa đủ: test phải chứng minh request chưa được cấp quyền **không tới business**, request được cấp quyền vẫn đi tiếp, và `AuthorizationHandler` không vô tình giải phóng `ByteBuf`/đối tượng mà business còn cần.

### 3.2. Thay handler cho phiên bản protocol mới

~~~java
pipeline.replace("commandDecoder", "commandDecoderV2",
    new CommandDecoderV2());
~~~

Đây không phải thao tác đổi tên vô hại. `CommandDecoderV2` phải hiểu **những byte/message sẽ đến sau thời điểm chuyển đổi**. Nếu decoder cũ đang tích lũy một frame chưa hoàn chỉnh, thay giữa frame có thể gây sai giao thức. Phải có điểm chuyển an toàn: sau handshake nâng phiên bản, sau một frame điều khiển hoàn chỉnh, hoặc sau khi đã dừng đọc và xử lý hết dữ liệu thuộc phiên bản cũ.

## 4. Lifecycle: thêm/xóa handler khác với active/inactive Channel

Các callback quan trọng:

| Callback | Sự kiện được báo | Không có nghĩa |
| --- | --- | --- |
| `handlerAdded(ctx)` | Handler được gắn với pipeline/context và callback thêm được thực thi | Một client TCP vừa kết nối hoặc một request đã tới |
| `handlerRemoved(ctx)` | Handler đã được gỡ/thay ra khỏi pipeline và callback gỡ được thực thi | Channel vừa đóng hoặc toàn bộ công việc async của handler đã kết thúc |
| `channelRegistered(ctx)` | Channel được đăng ký với `EventLoop` | Business protocol đã sẵn sàng |
| `channelActive(ctx)` | Channel active theo transport | TLS handshake/application handshake đã hoàn tất |
| `channelRead(ctx, msg)` | Message tại vị trí handler được phát tới | Đó là nguyên một request TCP |
| `channelInactive(ctx)` | Channel không còn active | Handler tự động được dọn mọi tài nguyên ngoài Netty |

Nếu handler được thêm vào **sau khi Channel đã active**, thông thường nó **không được phát lại** toàn bộ lịch sử `channelRegistered`/`channelActive` đã xảy ra. Logic cần biết trạng thái hiện tại phải quan sát `ctx.channel().isActive()` hoặc chuyển state ứng dụng vào handler mới một cách rõ ràng, thay vì chờ một sự kiện cũ xuất hiện lần nữa.

Thời điểm `handlerAdded`/`handlerRemoved` phụ thuộc trạng thái đăng ký Channel và executor gắn với context. Với handler chạy trên executor khác, việc callback được lên lịch có thể không đồng nghĩa hoàn thành ngay lúc thread gọi `addLast`/`remove`. Do đó hãy **ghi trace và kiểm tra đúng executor** nếu bài toán phụ thuộc thứ tự thời gian tuyệt đối.

### 4.1. Sơ đồ thay thế handler sau khi kết nối đang mở

~~~mermaid
sequenceDiagram
    participant Admin as Control / management
    participant Loop as Channel EventLoop
    participant P as ChannelPipeline
    participant Old as Handler V1
    participant New as Handler V2
    Admin->>Loop: execute(changeTask)
    Loop->>P: replace("protocol", "protocol-v2", V2)
    P-->>Old: handlerRemoved(ctx) theo lifecycle
    P-->>New: handlerAdded(ctx) theo lifecycle
    Note over P: Sơ đồ giản lược: thứ tự chi tiết<br/>phụ thuộc callback/executor
    Loop->>P: Dữ liệu tiếp theo đến pipeline
    P->>New: channelRead(msg) nếu event đi qua vị trí mới
~~~

Sơ đồ trên mang tính **quan hệ nhân quả**, không phải hợp đồng thứ tự chính xác giữa các callback lifecycle khi handler có executor tùy chỉnh. Việc thay đổi pipeline phải được kiểm chứng với phiên bản Netty/transport và điều kiện thực tế của dự án, thay vì dựa vào cách vẽ để khẳng định V1 đã hoàn tất hết mọi tác vụ.

## 5. Công cụ kiểm chứng: event trace có thứ tự

Một cách đơn giản và hiệu quả là viết một handler ghi lại **tên handler, callback và hướng event** vào một danh sách. Sau đó chạy cùng một kích thích trước và sau khi sửa pipeline; dùng assertion so sánh danh sách thực nhận với thứ tự dự kiến.

### 5.1. Recorder handler cho cả inbound và outbound

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import java.util.List;

final class EventRecorder extends ChannelDuplexHandler {
    private final String id;
    private final List<String> trace;

    EventRecorder(String id, List<String> trace) {
        this.id = id;
        this.trace = trace;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        trace.add("added:" + id);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        trace.add("removed:" + id);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        trace.add("in:" + id);
        ctx.fireChannelRead(msg); // Bàn giao ownership, không release.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        trace.add("complete:" + id);
        ctx.fireChannelReadComplete();
    }

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg,
                      ChannelPromise promise) {
        trace.add("out:" + id);
        ctx.write(msg, promise); // Giữ đúng promise.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        trace.add("flush:" + id);
        ctx.flush();
    }
}
~~~

Đây là recorder cho **thử nghiệm xác định**, không phải handler logging production. `ArrayList` không thread-safe; nó chỉ phù hợp khi test chạy trên `EmbeddedEventLoop` và không gắn executor ngoài hoặc không cho nhiều thread ghi đồng thời. Trong môi trường nhiều executor, hãy dùng trace có correlation ID/timestamp, cấu trúc đồng bộ phù hợp hoặc một collector tuyến tính hóa; **đừng dùng thứ tự các bản ghi không đồng bộ để suy ra chắc chắn thứ tự callback**.

### 5.2. Tại sao record cả readComplete, write và flush?

Giả sử A, B, C cùng dùng recorder và đều forward:

~~~text
Kỳ vọng sau một lượt inbound + outbound:
in:A
in:B
in:C
complete:A
complete:B
complete:C
out:C
out:B
out:A
flush:C
flush:B
flush:A
~~~

`channelReadComplete` là sự kiện riêng sau một đợt đọc, không phải request end. `write` và `flush` cũng là hai thao tác riêng; nếu chỉ đếm `channelRead`, bạn không phát hiện handler nào đó đã **nuốt flush** khiến client không nhận phản hồi.

## 6. Unit test hoàn chỉnh với EmbeddedChannel và JUnit 5

`EmbeddedChannel` giúp phát inbound/outbound event trực tiếp mà không mở socket thật. Phần test sau tự chứa cả recorder và ba trường hợp: pipeline ban đầu, thêm handler ở giữa, xóa/thay handler. Tên handler được đặt tường minh để assertion rõ ràng.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PipelineMutationOrderTest {

    static final class Recorder extends ChannelDuplexHandler {
        final String name;
        final List<String> events;

        Recorder(String name, List<String> events) {
            this.name = name;
            this.events = events;
        }

        @Override
        public void handlerAdded(ChannelHandlerContext ctx) {
            events.add("added:" + name);
        }

        @Override
        public void handlerRemoved(ChannelHandlerContext ctx) {
            events.add("removed:" + name);
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            events.add("in:" + name);
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            events.add("complete:" + name);
            ctx.fireChannelReadComplete();
        }

        @Override
        public void write(ChannelHandlerContext ctx,
                          Object msg,
                          ChannelPromise promise) {
            events.add("out:" + name);
            ctx.write(msg, promise);
        }

        @Override
        public void flush(ChannelHandlerContext ctx) {
            events.add("flush:" + name);
            ctx.flush();
        }
    }

    private static EmbeddedChannel channel(List<String> events) {
        EmbeddedChannel ch = new EmbeddedChannel();
        ch.pipeline()
            .addLast("A", new Recorder("A", events))
            .addLast("B", new Recorder("B", events))
            .addLast("C", new Recorder("C", events));
        return ch;
    }

    // Một vòng inbound rồi outbound, thu về trace sự kiện.
    private static List<String> round(
            EmbeddedChannel ch, List<String> events) {
        events.clear(); // Bỏ log handlerAdded trước vòng thử.

        assertTrue(ch.writeInbound(
            Unpooled.copiedBuffer("i", StandardCharsets.UTF_8)));
        ByteBuf inbound = ch.readInbound();
        assertNotNull(inbound);
        try {
            assertEquals("i", inbound.toString(StandardCharsets.UTF_8));
        } finally {
            inbound.release(); // Test sở hữu message trong inbound queue.
        }

        assertTrue(ch.writeOutbound(
            Unpooled.copiedBuffer("o", StandardCharsets.UTF_8)));
        ByteBuf outbound = ch.readOutbound();
        assertNotNull(outbound);
        try {
            assertEquals("o", outbound.toString(StandardCharsets.UTF_8));
        } finally {
            outbound.release();
        }

        return new ArrayList<>(events);
    }

    private static List<String> order(String... names) {
        List<String> expected = new ArrayList<>();
        for (String name : names) {
            expected.add("in:" + name);
        }
        for (String name : names) {
            expected.add("complete:" + name);
        }
        for (int i = names.length - 1; i >= 0; i--) {
            expected.add("out:" + names[i]);
        }
        for (int i = names.length - 1; i >= 0; i--) {
            expected.add("flush:" + names[i]);
        }
        return expected;
    }

    @Test
    void originalPipelineHasForwardInboundAndReverseOutbound() {
        List<String> events = new ArrayList<>();
        EmbeddedChannel ch = channel(events);
        try {
            assertEquals(order("A", "B", "C"), round(ch, events));
            assertNotNull(ch.pipeline().context("A"));
            assertNotNull(ch.pipeline().context("B"));
            assertNotNull(ch.pipeline().context("C"));
            // Không phụ thuộc vào tên handler nội bộ của EmbeddedChannel;
            // assert trên trace mới là phần quan trọng.
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void addBeforeChangesBothDirections() {
        List<String> events = new ArrayList<>();
        EmbeddedChannel ch = channel(events);
        try {
            events.clear();
            ch.pipeline().addBefore("B", "X", new Recorder("X", events));
            assertTrue(ch.pipeline().get("X") instanceof Recorder);
            assertEquals(order("A", "X", "B", "C"),
                round(ch, events));
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void removeAndReplaceChangeOnlySubsequentTraversal() {
        List<String> events = new ArrayList<>();
        EmbeddedChannel ch = channel(events);
        try {
            // Thứ tự ban đầu.
            assertEquals(order("A", "B", "C"), round(ch, events));

            events.clear();
            ch.pipeline().remove("B");
            assertTrue(events.contains("removed:B"));
            assertNull(ch.pipeline().get("B"));
            assertEquals(order("A", "C"), round(ch, events));

            events.clear();
            ch.pipeline().replace("C", "D", new Recorder("D", events));
            assertTrue(events.contains("removed:C"));
            assertTrue(events.contains("added:D"));
            assertNull(ch.pipeline().get("C"));
            assertNotNull(ch.pipeline().get("D"));
            assertEquals(order("A", "D"), round(ch, events));
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Cách hiểu test:**

- `writeInbound(...)` đưa `ByteBuf` vào inbound path, các recorder forward tới TAIL. Vì không có business handler tiêu thụ, `EmbeddedChannel` giữ message trong inbound queue; `writeInbound` trả `true` và test đọc ra rồi `release()`.
- `writeOutbound(...)` bắt đầu ở phía TAIL và phát `write`/`flush` về HEAD. Không có encoder thay đổi dữ liệu, nên outbound ByteBuf cuối cùng còn nguyên nội dung `"o"`.
- `round(...)` xóa trace sự kiện thêm handler để chỉ so sánh những sự kiện **của lượt thử**.
- Sau `addBefore("B", "X", ...)`, inbound đi A → X → B → C; outbound đi C → B → X → A.
- Sau `remove("B")`, các lượt mới không còn qua B. Sau `replace("C","D",...)`, các lượt mới qua D; việc remove/replace không “quay ngược thời gian” để đổi những callback đã hoàn tất.
- `handlerAdded` và `handlerRemoved` được quan sát trong test vì pipeline của `EmbeddedChannel` này không dùng executor handler riêng. Trong hệ thống có executor khác, không suy ra chúng phải hoàn tất tức thì ở thread gọi mutation.
- `finishAndReleaseAll()` dọn các message còn lại trong queue. Cả hai `ByteBuf` đã được lấy ra trong `round` đều được test release.

**Lưu ý về assertion tên:** `pipeline.names()` có thể chứa handler hệ thống của `EmbeddedChannel` hoặc thay đổi chi tiết tùy phiên bản. Nếu muốn test chỉ các handler nghiệp vụ, lấy các tên được gán tường minh hoặc kiểm tra `context("A")`/`context("B")`; trọng tâm bài là **trace của callback**, không phải một danh sách tên cứng theo vị trí tuyệt đối.

### 6.1. Test nào sẽ phát hiện mất event?

Nếu sửa `Recorder.channelRead(...)` để **không** gọi `ctx.fireChannelRead(msg)`, recorder phía sau sẽ không thấy `in:...`; test `round` cũng không còn message trong inbound queue, làm assertion thất bại. Với reference-counted message, nếu cố ý chặn event, handler phải tự release đúng ownership.

Nếu sửa `Recorder.write(...)` để **không** gọi `ctx.write(msg, promise)`, outbound buffer có thể không xuất hiện và promise có thể treo. Khi từ chối outbound có chủ đích, phải fail promise và release message đúng cách.

Nếu bỏ `ctx.flush()` trong `flush(...)`, write có thể chưa xuất hiện ở outbound queue tại thời điểm test kỳ vọng. Đây là lý do bộ trace phải ghi cả hai event.

## 7. Tự kiểm chứng bằng sơ đồ sự kiện trước/sau thay đổi

~~~mermaid
flowchart TB
    Before["Trước: A → B → C"] --> M["addBefore(B, X)"]
    M --> After["Sau: A → X → B → C"]
    After --> In["Inbound tiếp theo:<br/>A → X → B → C"]
    After --> Out["Outbound từ TAIL tiếp theo:<br/>C → B → X → A"]
    In --> Assert["So sánh trace với expected order"]
    Out --> Assert
~~~

Một quy trình đáng tin cậy:

1. **Chốt trạng thái trước thay đổi.** Lưu danh sách handler, kiểu handler, executor được gắn và các vị trí phát write/read.
2. **Chọn kích thích rõ ràng.** Với test propagation thuần, dùng một `ByteBuf` inbound và một `ByteBuf` outbound. Với test protocol, dùng frame hợp lệ và frame lỗi.
3. **Dự đoán thứ tự.** Viết ra chuỗi `in:X`, `out:X`, `flush:X` trước khi chạy.
4. **Ghi trace thực.** Thu tại callback, không chỉ đọc danh sách pipeline.
5. **So sánh và giải thích sai khác.** Có handler bỏ qua event, decoder đang tích lũy, ctx.write từ vị trí khác, hay exception không được forward?
6. **Kiểm tra ownership và kết quả.** Inbound/outbound ByteBuf còn hợp lệ? Promise/future hoàn tất? Queue có bị giữ?
7. **Kiểm tra sau thay đổi lần nữa.** Kích hoạt một sự kiện mới, không dùng một callback cũ làm bằng chứng cho thứ tự pipeline mới.

## 8. Thay handler khi có sự kiện đang xử lý: ranh giới khó nhất

Khi event A đang đi qua pipeline, một handler có thể bị thay ngay sau khi một callback bắt đầu. Đừng giả định thay đổi cấu trúc sẽ biến event đang bay thành một event hoàn toàn mới và bắt nó đi qua mọi handler mới.

### 8.1. Những rủi ro cần nhận diện

- Một callback đã bắt đầu ở handler cũ **không bị tự động hủy** chỉ vì handler vừa bị gỡ.
- Một request có thể đã được giải mã theo protocol V1, trong khi outbound handler vừa được thay sang V2; kết quả có thể bị encode khác version nếu ứng dụng không phối hợp.
- Task được enqueue trước mutation nhưng chưa chạy có thể quan sát cấu trúc/state ở thời điểm khác với lúc task được tạo.
- Nếu handler gắn `EventExecutorGroup` riêng, xử lý của handler đó không nhất thiết hoàn tất cùng lúc với cập nhật pipeline trên Channel EventLoop.
- `handlerRemoved` không tự động hủy tất cả HTTP/JDBC/CPU tasks mà handler cũ đã phát sang executor khác.

### 8.2. Mẫu thay đổi tại Channel EventLoop

Để giảm nguy cơ race, thay pipeline tại executor điều phối của Channel, thay vì để một management thread tùy ý vừa sửa vừa xử lý state:

~~~java
Channel ch = ...;  // Channel cần cập nhật, thuộc server Netty.
ch.eventLoop().execute(() -> {
    if (!ch.isActive()) {
        return;
    }

    ChannelPipeline pipeline = ch.pipeline();
    if (pipeline.context("protocol-v1") != null) {
        pipeline.replace("protocol-v1", "protocol-v2",
            new ProtocolV2Handler());
    }
});
~~~

`ProtocolV2Handler` là handler do ứng dụng cung cấp. Đây là **mẫu đặt thao tác mutation trong EventLoop**, không tự bảo đảm an toàn nếu đang có frame dở, các handler có executor riêng hoặc task async V1 chưa hoàn tất. Với những trường hợp ấy, cần cơ chế **quiesce/drain** và một ranh giới chuyển protocol có thể xác minh, không chỉ gọi `replace(...)`.

### 8.3. Khi nào có thể nói đã “đổi xong”?

“Gọi `replace(...)` trả về” và “mọi request từ đây đều xử lý theo V2” là hai mức cam kết khác nhau. Muốn cam kết mức hai, cần quy định:

- **Điểm cắt:** sau một frame điều khiển đặc biệt, khi request in-flight V1 bằng 0 hoặc sau khi ACK nâng phiên bản.
- **Đọc/ghi:** tạm ngừng tiếp nhận request mới có kiểm soát, không làm kẹt bytes của frame hiện tại.
- **Trạng thái:** chuyển/migrate thông tin phiên, auth state, counters hoặc stream state từ handler cũ.
- **Đường lỗi:** nếu khởi tạo V2 thất bại thì giữ V1 hoặc đóng kết nối theo policy, không tiếp tục pipeline nửa hoàn chỉnh.
- **Xác minh:** test request trước/sau điểm cắt; xác minh message, wire format, ownership, future và không có callback V1 xuất hiện sau mốc đã công bố (nếu yêu cầu hợp đồng đó).

## 9. Decoder đang giữ partial frame: không thay giữa chừng

Với TCP, một message có thể đến theo nhiều lần đọc. `ByteToMessageDecoder` và các decoder liên quan có thể tích lũy phần byte chưa đủ. Nếu thay handler **ngay khi có prefix nhưng chưa đủ payload**, câu hỏi là ai sở hữu những bytes còn dở và decoder mới kỳ vọng dữ liệu theo cấu trúc nào.

~~~text
TCP protocol V1:
  [4 byte length][payload]

Đã đọc:
  [00 00 00 06][ABC...]   (chưa đủ 6 byte payload)

Mutation thiếu phối hợp:
  replace(V1 decoder, V2 decoder)

Rủi ro:
  Bytes V1 còn dở có thể bị phát/giải quyết theo lifecycle cũ;
  V2 có thể diễn giải byte tiếp theo theo format mới.
~~~

Không được khẳng định rằng Netty **luôn vứt** bytes chưa xử lý khi gỡ decoder; một số decoder có logic giải quyết và phát phần cumulation khi bị remove. Điều cần làm là xem hợp đồng loại decoder thực tế, định nghĩa **ranh giới protocol**, rồi viết integration/unit test cho tình huống chuyển đổi.

**Chính sách an toàn hơn:** chỉ đổi decoder sau khi đã nhận **một frame điều khiển hoàn chỉnh** xác nhận chuyển phiên bản; không tự đặt `replace` trong lúc request đang decode dở. Nếu cần xử lý bytes buffer theo hai format, hãy xây một **stateful negotiation decoder** được thiết kế rõ cho tình huống đó thay vì hot-swap tùy ý.

### 9.1. Test ở ranh giới frame đã hoàn thành

Với một pipeline dùng `LineBasedFrameDecoder`, có thể test:

~~~text
1) Gửi "HELLO\n", chứng minh handler V1 đã xử lý.
2) Đợi không còn pending message/việc xử lý theo V1.
3) Thay handler giao thức V1 bằng V2 (giữ nguyên framing).
4) Gửi "HELLO\n" mới, chứng minh handler V2 xử lý.
5) Gửi frame lỗi, xác minh chính sách V2 và outbound tương ứng.
~~~

Trong khi đó, test gửi `"HEL"` rồi thay decoder rồi gửi `"LO\n"` phải được coi là **ca thử rủi ro đặc biệt**, không áp kỳ vọng một cách tùy tiện; thiết kế migration quyết định phải giữ, reject hay đóng kết nối.

## 10. Thứ tự outbound và vị trí phát write sau mutation

Thay đổi handler có thể ảnh hưởng outbound mà bạn không nhận ra, đặc biệt khi protocol/business handler gọi `ctx.writeAndFlush(...)` thay vì `channel.writeAndFlush(...)`.

Giả sử:

~~~text
HEAD -> wireMetrics -> encoder -> business -> outboundAudit -> TAIL
~~~

Nếu business gọi:

~~~java
ctx.writeAndFlush(reply);
~~~

Event đi từ **context của business** về HEAD. `outboundAudit` nằm sau business về TAIL nên **không được gọi**. Dời audit bằng:

~~~java
pipeline.remove("outboundAudit");
pipeline.addBefore("business", "outboundAudit",
    new OutboundAuditHandler());
~~~

Từ những write **sau khi mutation hoàn tất trong điều kiện đã phối hợp**, outbound từ business có thể đi qua audit trước khi tới encoder/wire metrics. Nhưng đừng lạm dụng remove + add với một **instance handler có state** mà không hiểu callback `handlerRemoved`, `handlerAdded` và trạng thái pending. Nếu cần giữ một vị trí và thay implementation, dùng `replace` khi phù hợp rồi kiểm tra chuyển state.

### 10.1. Đừng mất ChannelPromise

Một `ChannelDuplexHandler` dùng để quan sát outbound phải forward cả message và promise:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {
    recordOutbound(msg); // Metric nhẹ; không thay readerIndex.
    ctx.write(msg, promise);
}

@Override
public void flush(ChannelHandlerContext ctx) {
    ctx.flush();
}
~~~

Nếu muốn **chặn** một message do protocol không cho phép, cần hoàn tất promise thất bại và release dữ liệu nếu handler vẫn giữ ownership:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {
    if (deny(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalArgumentException("Outbound rejected"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`recordOutbound` và `deny` là các hàm do ứng dụng triển khai; import `ChannelPromise`/`ReferenceCountUtil` tương ứng. Không trả về từ `write` và để message/promise lơ lửng. Future ghi thành công cũng **không phải** ACK nghiệp vụ từ client.

## 11. Ownership ByteBuf khi thêm, xóa hoặc thay handler

Một lần mutation có thể đổi handler nào sở hữu message. Đặc biệt nguy hiểm khi thay một handler chỉ quan sát bằng một handler **tiêu thụ** message mà không chuyển tiếp.

| Tình huống | Quy tắc ownership |
| --- | --- |
| `ChannelInboundHandlerAdapter` chỉ audit rồi `fireChannelRead(msg)` | Bàn giao ownership cho handler tiếp; không release cùng tham chiếu |
| Handler nhận và tiêu thụ `ByteBuf`, không forward | `release()` đúng trong mọi nhánh sau khi dùng xong |
| `SimpleChannelInboundHandler<ByteBuf>` | Mặc định auto-release inbound message được xử lý; echo buffer thường cần `retain()` cho outbound |
| `ChannelDuplexHandler.write` forward | `ctx.write(msg,promise)`; downstream tiếp nhận ownership, không tự release |
| Duplex handler từ chối write | Release message thuộc sở hữu của nó, fail promise |
| Thay decoder khi frame chưa đủ | Xem hợp đồng cumulation/lifecycle của decoder; không tự thao tác buffer nó đang giữ |
| Task async giữ buffer sau khi handler bị remove | Retain/release hoặc copy có giới hạn; trách nhiệm cleanup **không tự chuyển** sang handler mới |

### 11.1. Ví dụ sai: vừa forward vừa release

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // SAI: double-ownership/double-release.
}
~~~

Bên nhận có thể gặp `IllegalReferenceCountException` hoặc truy cập buffer đã bị giải phóng. Nếu handler mới chỉ cần đo `readableBytes()`, có thể đọc kích thước **không thay reader index**, rồi forward ngay.

### 11.2. Handler cũ đã gửi task async thì sao?

Khi handler cũ tạo task async giữ dữ liệu, `handlerRemoved` không đảm bảo task đã dừng. Bạn cần có **cancellation token**, generation/version ID, deadline và đường dọn tài nguyên. Nếu kết quả V1 hoàn tất sau khi pipeline chuyển V2, hệ thống phải biết đó là kết quả hợp lệ, cần encode theo V1, theo V2, bỏ hoặc đóng kết nối; quy tắc này thuộc hợp đồng giao thức.

Có thể lưu **protocol generation** per-Channel, đánh dấu request ID/version lúc nhận, kiểm tra lại trong callback kết quả. Nếu protocol đòi hỏi response theo thứ tự, bảo đảm **reorder hoặc serialize** kết quả thay vì phụ thuộc vào thứ tự hoàn tất của executor.

## 12. EventLoop, executor và chuyện “sự kiện xảy ra theo thứ tự”

Netty thường gán một Channel cho một EventLoop; phần lớn callback I/O của Channel đó chạy theo tuần tự trên EventLoop khi không gán executor ngoài. Điều này giúp dự đoán propagation trong test đơn luồng, nhưng **không bảo đảm** mọi callback của tất cả handler được chạy trên cùng thread nếu dùng `EventExecutorGroup` riêng.

~~~mermaid
flowchart LR
    E["Channel EventLoop"] --> A["Handler A"]
    E --> Q["Queue tới executor khác"]
    Q --> B["Handler B: offloaded"]
    B --> C["Callback hoàn tất trên executor"]
    E --> D["Handler C và tasks khác"]
~~~

Các điểm cần kiểm chứng thêm khi có executor:

- `handlerAdded`/`handlerRemoved` có thể được lên lịch theo executor của context; không dựa vào độ trễ của API call để suy ra lifecycle đã hoàn tất.
- Nhiều handler cùng Channel có thể có ranh giới executor; event propagation được xếp hàng, không nhất thiết là lời gọi Java đồng bộ xuyên suốt mọi handler.
- `CompletableFuture` hoặc service phụ thuộc có thể hoàn tất **đảo thứ tự** so với các request đã nhận.
- Trạng thái mutable cần được cập nhật trên executor sở hữu state hoặc theo quy tắc đồng bộ rõ ràng.
- Nếu một callback blocking chạy lâu trên EventLoop, các Channel **cùng EventLoop** bị chậm; đừng làm thao tác blocking trong `handlerAdded` hay `handlerRemoved` khi mutation.
- Một event recorder dùng `ArrayList` không an toàn để đo concurrency; thay bằng collector phù hợp và correlation ID nếu muốn suy luận causal order trên nhiều executor.

### 12.1. Ví dụ lưu thông tin executor để debug

~~~java
@Override
public void handlerAdded(ChannelHandlerContext ctx) {
    boolean onChannelLoop =
        ctx.channel().eventLoop().inEventLoop();
    boolean onMyExecutor =
        ctx.executor().inEventLoop();

    recordLifecycle("added", onChannelLoop, onMyExecutor);
}
~~~

`recordLifecycle` là metric/logging do ứng dụng triển khai. Nếu handler được gắn executor riêng, `onChannelLoop` không nhất thiết true; `onMyExecutor` giúp quan sát ngữ cảnh callback. Đừng dùng `Thread.currentThread().getName()` như bằng chứng duy nhất của ownership, vì tên thread thay đổi theo cấu hình.

## 13. TLS, UDP và backpressure khi hot-swap

### 13.1. TLS handler không phải một codec thông thường để dịch chuyển tùy ý

Trong TCP/TLS, inbound thường là:

~~~text
socket ciphertext -> SslHandler -> frameDecoder -> messageDecoder
                   -> auth/protocol -> business
~~~

Outbound từ business đi ngược qua encoders và `SslHandler` trước khi ra socket. Nếu dời `SslHandler` xuống sau frame decoder ứng dụng, decoder có thể nhận ciphertext và thất bại. Nếu replace TLS handler giữa handshake hoặc khi còn TLS records đang chờ, có thể làm hỏng trạng thái bảo mật và bỏ mất dữ liệu. Thay đổi TLS/certificate nên có chính sách phù hợp với vòng đời kết nối, không xem `replace("tls", ...)` là thao tác an toàn mặc định.

`channelActive` không chứng minh TLS handshake thành công; `SslHandler.handshakeFuture()` hoặc TLS event mới phản ánh trạng thái handshake theo API. Nếu muốn đổi handler giao thức sau khi handshake, chỉ làm ở điểm cắt đã được xác nhận, không mặc định mọi byte hiện đã là một frame ứng dụng.

### 13.2. UDP: event inbound chứa DatagramPacket

Với `NioDatagramChannel`, handler có thể nhận `DatagramPacket` gồm `ByteBuf` payload và địa chỉ người gửi/nhận, chứ không phải ByteBuf TCP thuần. Test mutation phải dùng **đúng message type** và kiểm tra không làm mất `sender()` khi chuyển tiếp. UDP giữ ranh giới datagram, nhưng không bảo đảm giao hàng/thứ tự; không suy luận “một datagram = giao dịch nghiệp vụ đã hoàn tất”.

Khi thay decoder cho UDP, cần bảo đảm protocol mới phân biệt đúng packet version và xử lý datagram sai version theo chính sách; không áp dụng máy móc frame decoder TCP lên `DatagramPacket`.

### 13.3. Backpressure khi tạm dừng đọc để thay pipeline

`Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark` và số request in-flight giúp quyết định có nên nhận thêm việc. Tuy nhiên:

- `AUTO_READ=false` chỉ ngăn tiếp tục đọc theo cơ chế auto, **không xóa** các bytes đã được kernel hoặc pipeline nhận.
- Nếu dùng `ctx.read()` thủ công, phải có đường resume khi queue giảm; không được làm kết nối đứng im vĩnh viễn.
- Dừng đọc cũng không khiến mọi task async trước đó hoàn thành. Cần drain/cancel theo thế hệ giao thức.
- Đừng gọi `Thread.sleep()`, `Future.get()` hoặc `sync()` trong EventLoop chỉ để “đợi handler thay xong”.
- Hãy giới hạn queue, frame length và thời gian chuyển trạng thái, đặc biệt khi client cố tình gửi nửa frame để giữ session cũ.

## 14. Những lỗi hay gặp khi thay đổi handler

| Hiện tượng | Nhầm lẫn thường gặp | Hướng kiểm chứng/sửa |
| --- | --- | --- |
| Handler mới thấy ít event hơn dự kiến | Handler trước tiêu thụ message hoặc codec chưa đủ frame | Ghi trace ở hai phía; kiểm tra `fireChannelRead` và framing |
| Thêm encoder nhưng outbound không qua nó | Encoder nằm sau context phát `ctx.write` | Vẽ đường outbound từ callsite, đổi vị trí handler |
| `handlerAdded` chạy nhưng không có `channelActive` | Handler được thêm sau khi Channel đã active | Kiểm tra trạng thái hiện tại thay vì đợi phát lại lịch sử |
| Remove xong vẫn có callback V1 trong log | Callback đã chạy, đang in-flight hoặc đã enqueue trước thay đổi | Gắn request/generation ID; chờ drain theo policy |
| Replace decoder làm request tiếp theo sai | Decoder cũ còn partial frame hoặc V2 hiểu wire format khác | Chỉ đổi ở điểm cắt frame/protocol đã xác minh |
| Write future treo sau mutation | Outbound handler nuốt `write` hoặc quên hoàn tất promise | Assert future và ownership trong test |
| Client không nhận reply | `flush` bị chặn hoặc handler encoder bị bỏ qua | Trace `write`/`flush` và đọc outbound bytes |
| `IllegalReferenceCountException` | Handler cũ/mới forward và release trùng hoặc giữ buffer đã giải phóng | Kiểm tra retain/release theo từng ownership |
| Handler state bị trộn giữa kết nối | Share instance mutable không an toàn | Per-Channel instance hoặc `@Sharable` thiết kế đúng |
| Điều kiện race chỉ xuất hiện khi chạy production | Test dùng một executor, production có executor riêng | Integration test có concurrent load và sequencing |
| CPU/latency tăng lúc cấu hình động | Callback mutation blocking hoặc log đồng bộ lớn | Giữ lifecycle callback ngắn, đo event loop lag |
| TLS lỗi ngay sau đổi pipeline | Thứ tự TLS/codec sai hoặc thay lúc handshake/record in-flight | Không hot-swap TLS vô điều kiện, theo dõi handshake |
| UDP packet đến protocol mới thiếu sender | Adapter đổi ByteBuf không giữ metadata packet | Kiểm thử `DatagramPacket.sender()` và ownership |

## 15. Bộ kiểm thử cần có trước khi triển khai mutation

### 15.1. Unit test xác định

- [ ] Assert `pipeline.context(name)` trước/sau `addBefore`, `addAfter`, `remove`, `replace`.
- [ ] Assert chuỗi `channelRead`/`channelReadComplete` theo inbound order.
- [ ] Assert chuỗi `write`/`flush` theo outbound order từ **đúng điểm phát write**.
- [ ] Assert `handlerAdded`/`handlerRemoved` cho những handler cần lifecycle.
- [ ] Có test một handler **consume** event để chắc handler phía sau không được gọi.
- [ ] Có test write bị reject: promise thất bại và `ByteBuf` không leak.
- [ ] Có test message `ByteBuf` được forward và release đúng, không double-release.
- [ ] Có test frame split/coalesce khi decoder ở trước handler nghiệp vụ.
- [ ] Test chuyển protocol sau frame hoàn chỉnh và test xử lý nửa frame khi có yêu cầu migration.
- [ ] Với TLS/UDP, test thứ tự và message type tương ứng.

### 15.2. Integration test và vận hành

- [ ] Test TCP thật với nhiều Channel, xác minh không trộn state và không chặn EventLoop.
- [ ] Test nhiều callback async cùng Channel, kết quả có thể hoàn tất đảo thứ tự.
- [ ] Test rollback khi handler V2 không thể khởi tạo hoặc request mới không tương thích.
- [ ] Test slow consumer, giới hạn outbound queue và resume inbound đọc thủ công.
- [ ] Test shutdown/reconnect khi Channel đóng trong lúc mutation đang được enqueue.
- [ ] Thu metrics theo Channel ID, protocol generation, loại event và độ trễ thay đổi.
- [ ] Giới hạn logs để tránh chính việc quan sát làm chậm EventLoop.

`EmbeddedChannel` kiểm chứng **logic propagation** và quan hệ sự kiện do test tạo; nó **không chứng minh** lịch scheduler thực trên mạng, tính đúng đắn của handshake TLS thực, cách kernel phân chia TCP bytes hoặc sự cạnh tranh CPU giữa nhiều EventLoop. Phần đó cần integration/soak tests.

## 16. Bài tập có đáp án định hướng

### Bài A — Dự đoán mũi tên

Pipeline: `A → B → C`; cả ba là `ChannelDuplexHandler` pass-through. Thêm `X` ngay sau `A`, rồi gửi một inbound message và một outbound write từ TAIL. Hãy viết thứ tự.

**Gợi ý:** Sau `addAfter("A","X",...)`: inbound A → X → B → C; outbound C → B → X → A. `channelReadComplete` cũng đi hướng inbound, `flush` đi hướng outbound.

### Bài B — Một handler tiêu thụ message

Cho B override `channelRead` để xử lý rồi **không forward**. Inbound đến A, B, C. C có nhận `channelRead` không? Ai sở hữu `ByteBuf`? Điều gì thay đổi nếu B chỉ audit và forward?

**Gợi ý:** C không nhận event đã bị B giữ; B phải chịu trách nhiệm release message nếu tiêu thụ. Khi B forward, C có thể nhận event và ownership chuyển tiếp.

### Bài C — Thay handler giữa các request

Server line protocol đã xử lý `"UPGRADE\n"` ở V1. Khi phản hồi UPGRADE thành công, muốn thay `ProtocolV1Handler` bằng `ProtocolV2Handler`. Hãy mô tả điểm cắt, request in-flight, format response và cách kiểm chứng V2 nhận đúng request đầu tiên.

**Gợi ý:** Không gọi `replace` khi decoder còn giữ partial frame; phối hợp trạng thái protocol và drain request V1 rồi chuyển tại ranh giới hoàn chỉnh.

### Bài D — ctx.write từ giữa pipeline

Pipeline: `A → B → C`. Handler B gọi `ctx.writeAndFlush(msg)`, còn code bên ngoài gọi `channel.writeAndFlush(msg)`. Ghi outbound handlers nào có thể nhận từng message. Vì sao chỉ dựa vào `pipeline.names()` không đủ để kiểm chứng audit?

**Gợi ý:** Từ B-context sẽ đi về A, bỏ C và chính B theo đường tìm outbound context; từ Channel/Tail sẽ đi C → B → A.

### Bài E — Kiểm chứng tự động

Viết test theo `PipelineMutationOrderTest`, thêm một handler `Y` bằng `addFirst` và handler `Z` bằng `addAfter("C",...)`. Assert toàn bộ chuỗi `in`, `complete`, `out`, `flush`. Sau đó xóa Y, thay Z bằng Z2 và chạy lại. Không so sánh chỉ mỗi danh sách handler.

### Bài F — Race và async

Handler V1 submit tác vụ truy vấn backend; trước khi kết quả về, pipeline chuyển V2. Tác vụ V1 trả kết quả sau 300 ms. Hãy đề xuất generation ID, điều kiện gửi response, ownership dữ liệu và chính sách hủy. Nếu V2 có wire format khác, reply cũ phải được encode ra sao?

**Gợi ý:** Không có đáp án chung: phải định nghĩa protocol upgrade và hành vi với request in-flight; chỉ gọi `replace` không đủ.

### Bài G — TLS và backpressure

Nếu muốn đổi auth handler sau khi TLS handshake đã xong, cần xác minh những điều kiện nào? Nếu outbound queue của client chậm đang đầy, có nên nhận vô hạn request mới ngay trong lúc thay handler không?

**Gợi ý:** Theo dõi handshake tương ứng, ranh giới frame, in-flight requests, `Channel.isWritable()`, giới hạn queue và policy pause/resume.

## 17. Checklist tự đánh giá

Bạn đã nắm bài khi có thể trả lời:

1. Tại sao hai handler đứng cạnh nhau trong pipeline không chắc nhận cùng một số `channelRead`?
2. Sự kiện `channelReadComplete` đi theo chiều nào và có phải EOF TCP không?
3. Vị trí gọi `ctx.writeAndFlush` ảnh hưởng thế nào đến outbound handler phía sau nó?
4. `handlerAdded` có được phát lại `channelActive` cho handler mới khi Channel đã active không?
5. Điều gì xảy ra nếu remove handler đang giữ ByteBuf trong task async?
6. Vì sao một test chỉ xác minh `pipeline.names()` là chưa đủ?
7. `EmbeddedChannel` chứng minh thứ tự propagation gì, và loại race nào cần kiểm tra với executor/socket thật?
8. Khi thay decoder giữa frame, bạn phải biết ai sở hữu cumulation ở đâu?
9. Tại sao `ChannelPromise` cần được forward hoặc hoàn tất khi outbound event bị chặn?
10. Bạn cần những điều kiện nào để gọi một protocol upgrade là **an toàn về mặt nghiệp vụ**, không chỉ “pipeline mới đã được lắp”?

**Kết luận:** Thay đổi handler đúng không dừng ở việc `addBefore`/`replace` trả về thành công. Phải kiểm chứng **thứ tự callback**, **đường đi và kiểu message**, **lifecycle**, **ownership**, **in-flight work** và **điểm cắt giao thức** bằng trace và test có assertion cụ thể.

## 18. Tài liệu tham khảo

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — Channel, pipeline, EventLoop, inbound/outbound handlers.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — `addBefore`, `addAfter`, `remove`, `replace`, `names` và thứ tự sự kiện.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — propagation từ context và executor gắn với handler.
- [`ChannelHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandler.html) — `handlerAdded`, `handlerRemoved` và hợp đồng lifecycle.
- [`ChannelInboundHandlerAdapter` API](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html) — forward inbound events.
- [`ChannelDuplexHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html) — inbound/outbound hooks.
- [`ChannelPromise` API](https://netty.io/4.1/api/io/netty/channel/ChannelPromise.html) — completion của thao tác outbound.
- [`ByteToMessageDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — decoder cumulation và lifecycle.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — mô phỏng pipeline và kiểm chứng sự kiện.
- [Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — quản lý `ByteBuf` và ownership.

*Phạm vi áp dụng:* Nội dung và ví dụ dựa trên API dòng Netty 4.x. Test mô tả kỳ vọng theo pipeline pass-through trên EmbeddedChannel; hãy chạy cùng dependency thực tế của dự án. Chưa thực hiện vòng Content QA chuyên môn hay kiểm thử tích hợp/bảo mật nâng cao của các bước tiếp theo.
