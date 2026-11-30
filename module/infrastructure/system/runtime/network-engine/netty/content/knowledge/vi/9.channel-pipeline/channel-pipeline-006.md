# ctx.write khác channel.write ở điểm bắt đầu truyền outbound

## 1. Vấn đề cốt lõi: hai API cùng ghi nhưng không cùng điểm xuất phát

Khi viết handler trong Netty, ta thường thấy hai cách gửi phản hồi:

```java
// Cách A: bắt đầu từ ChannelHandlerContext đang gọi.
ctx.writeAndFlush(response);

// Cách B: bắt đầu từ cuối ChannelPipeline.
ctx.channel().writeAndFlush(response);
```

Cả hai đều đưa một message vào **luồng outbound**; cả hai đều trả về `ChannelFuture` để theo dõi tiến độ ghi. Tuy nhiên, **đường đi qua các outbound handler có thể khác nhau**:

- `ctx.write(...)` hoặc `ctx.writeAndFlush(...)`: bắt đầu tìm outbound handler **ở phía trước context hiện tại, hướng về HEAD**; không quay lại duyệt các handler nằm **sau** context về phía TAIL.
- `channel.write(...)` hoặc `channel.writeAndFlush(...)`: bắt đầu từ **TAIL của pipeline**, đi ngược về HEAD; vì vậy có thể đi qua các outbound handler nằm sau context đang gọi.
- `pipeline.write(...)` / `pipeline.writeAndFlush(...)` cũng phát outbound từ đầu mút cuối của pipeline, giống cách gọi qua `Channel` về mặt hướng duyệt.

Sự khác biệt này ảnh hưởng trực tiếp tới **thứ tự encoder, TLS, metric/logging handler, kiểm soát lỗi và việc chuyển `ByteBuf` tới socket**. Gọi sai API có thể khiến một encoder bị bỏ qua, message có kiểu Java không phù hợp với transport hoặc một outbound handler bị gọi lặp lại không mong muốn.

Bài học thuộc chương **Pipeline** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Mục tiêu là xây dựng TCP/UDP client/server bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, `ChannelPipeline`, codec, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`. Ở đây, trọng tâm không chỉ là **ghi được dữ liệu** mà còn là **đi qua đúng các handler và giữ đúng quyền sở hữu dữ liệu**.

## 2. Kiến trúc ChannelPipeline: HEAD, TAIL và ChannelHandlerContext

### 2.1. Pipeline là danh sách hai chiều, không phải một hàng xử lý một chiều

Mỗi `Channel` có một `ChannelPipeline`. Khi được thêm vào pipeline, từng `ChannelHandler` gắn với một `ChannelHandlerContext` (viết tắt là `ctx`). Context chứa vị trí của handler trong pipeline và cung cấp API chuyển tiếp sự kiện.

Mô hình đơn giản:

```text
                       ChannelPipeline
  HEAD                                               TAIL
    │                                                  │
    ▼                                                  ▼
 [H1] ────── [H2] ─────── [H3] ─────── [H4] ─────── [H5]

  inbound: HEAD  ───────────────────────────────►  TAIL
 outbound: HEAD  ◄───────────────────────────────  TAIL
```

- **Inbound** (ví dụ `channelRead`, `channelActive`, `exceptionCaught` theo cách chuyển tiếp liên quan) di chuyển từ HEAD về TAIL qua các context hỗ trợ sự kiện tương ứng.
- **Outbound** (ví dụ `write`, `flush`, `bind`, `connect`, `close`) di chuyển từ TAIL về HEAD qua các context hỗ trợ thao tác outbound.
- Khi đi qua pipeline, Netty **bỏ qua những handler không xử lý hướng sự kiện đó**. Một `ChannelInboundHandler` không tự trở thành outbound handler chỉ vì nằm trên đường.
- `ctx` là **vị trí trong pipeline**, không đơn thuần một tham chiếu tới `Channel`. Chính vị trí này quyết định điểm bắt đầu khi gọi API qua context.

Đừng diễn giải “HEAD/TAIL” theo thời gian tạo channel; đây là các đầu mút của pipeline và thứ tự `addLast/addFirst/addBefore/addAfter`.

### 2.2. Bảng so sánh các phương thức chính

| Lời gọi | Điểm bắt đầu của outbound | Ý nghĩa |
| --- | --- | --- |
| `ctx.write(msg)` | Outbound context gần nhất **trước ctx** theo hướng HEAD | Enqueue message trên nhánh outbound phía trước ctx, chưa chủ động flush. |
| `ctx.flush()` | Outbound context gần nhất **trước ctx** | Flush trên nhánh phía trước ctx. |
| `ctx.writeAndFlush(msg)` | Outbound context gần nhất **trước ctx** | Ghi và flush theo nhánh phía trước ctx. |
| `channel.write(msg)` | **TAIL của ChannelPipeline** | Đi ngược qua các outbound handler cho tới HEAD, chưa chủ động flush. |
| `channel.flush()` | **TAIL của ChannelPipeline** | Flush từ cuối pipeline. |
| `channel.writeAndFlush(msg)` | **TAIL của ChannelPipeline** | Ghi và flush từ cuối pipeline. |
| `pipeline.writeAndFlush(msg)` | **TAIL của ChannelPipeline** | Cùng kiểu khởi phát outbound từ cuối pipeline. |
| `ctx.fireChannelRead(msg)` | Inbound context **sau ctx** theo hướng TAIL | Chuyển tiếp inbound; **không phải** thao tác ghi outbound. |

**Lưu ý:** `ctx.write` có thể bị ảnh hưởng bởi pipeline đã thêm/bớt handler khi runtime; “trước context” nghĩa là **thứ tự hiện tại** của pipeline. Trong phần lớn chương trình, pipeline ổn định sau khi khởi tạo nhưng Netty vẫn hỗ trợ thay đổi động.

### 2.3. Hướng duyệt không giống hướng dữ liệu trên dây

Outbound đi **ngược danh sách handler** (TAIL → HEAD), nhưng dữ liệu cuối cùng vẫn đi **từ server ra mạng**. Đây không phải câu chuyện đảo ngược byte hay gửi phản hồi quay về một socket khác. Nó chỉ là thứ tự Netty gọi các thành phần outbound trước khi chuyển bytes xuống transport.

Đối với TCP, message hợp lệ cuối cùng thường là `ByteBuf` hoặc dạng được transport Netty hỗ trợ. Nếu một `String` chưa được encoder chuyển đổi mà đi thẳng tới HEAD, ghi dữ liệu có thể lỗi vì socket transport không biết gửi một đối tượng `String` tùy ý.

## 3. Thí nghiệm tư duy: hai đường đi khác nhau trong cùng pipeline

Giả sử pipeline theo thứ tự:

```text
HEAD
  │
  ├── A: OutboundLoggingHandler
  ├── B: OutboundTransformHandler
  ├── C: BusinessInboundHandler  ◄── ctx hiện tại
  ├── D: OutboundAuditHandler
  │
TAIL
```

Handler `C` xử lý inbound request rồi gửi phản hồi. Vì `C` là inbound-only, nó không xử lý outbound nhưng **context của nó vẫn là một điểm định vị** trong pipeline.

### 3.1. Gọi ctx.writeAndFlush trong C

```mermaid
flowchart RL
    C["C: BusinessHandler gọi ctx.writeAndFlush"] --> B["B: outbound"]
    B --> A["A: outbound"]
    A --> H["HEAD → socket"]
    D["D: outbound ở sau C"] -. "không được duyệt" .- C
```

Đường đi message **C → B → A → HEAD**. Handler `D` không được gọi cho message này.

### 3.2. Gọi channel.writeAndFlush trong C

```mermaid
flowchart RL
    T["TAIL: channel.writeAndFlush"] --> D["D: outbound"]
    D --> B["B: outbound"]
    B --> A["A: outbound"]
    A --> H["HEAD → socket"]
    C["C: inbound-only"] -. "bỏ qua khi tìm outbound" .- D
```

Đường đi **TAIL → D → B → A → HEAD**. Lúc này `D` được gọi.

Tóm tắt:

| Điểm gọi trong C | Các outbound handler được gọi, theo thứ tự | Handler D có chạy không? |
| --- | --- | --- |
| `ctx.writeAndFlush(msg)` | B → A | Không. |
| `ctx.channel().writeAndFlush(msg)` | D → B → A | Có. |
| `ctx.pipeline().writeAndFlush(msg)` | D → B → A | Có. |

**Ý nghĩa thực tế:** nếu `D` là một handler ghi audit, metric, chỉnh header, gắn request ID hoặc mã hóa bắt buộc, việc dùng `ctx.writeAndFlush` ở `C` sẽ **bỏ qua D**. Ngược lại, nếu `D` chỉ phục vụ outbound được khởi tạo từ một vị trí khác, gọi qua context có thể cố ý bỏ qua nó.

## 4. EmbeddedChannel chứng minh điểm xuất phát

Một kiểm thử `EmbeddedChannel` có thể quan sát **chính xác thứ tự callback write** mà không mở TCP socket. Ví dụ dưới đây dùng ba outbound handler A, B, D ghi dấu vào danh sách; handler inbound C chọn hai cách ghi. Chương trình cần Netty 4.1.x và JUnit 5 trong classpath.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

public class OutboundStartingPointTest {

    private static ChannelOutboundHandlerAdapter record(
            String name, List<String> visited) {
        return new ChannelOutboundHandlerAdapter() {
            @Override
            public void write(ChannelHandlerContext ctx,
                              Object msg, ChannelPromise promise) {
                visited.add(name);
                // Chuyển tiếp từ context hiện tại, không quay về TAIL.
                ctx.write(msg, promise);
            }
        };
    }

    private static EmbeddedChannel build(
            boolean startAtTail, List<String> visited) {
        return new EmbeddedChannel(
            record("A", visited),
            record("B", visited),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    String reply = "ACK:" + request;
                    if (startAtTail) {
                        ctx.channel().writeAndFlush(reply);
                    } else {
                        ctx.writeAndFlush(reply);
                    }
                }
            },
            record("D", visited)
        );
    }

    @Test
    void contextWriteSkipsOutboundHandlersAfterContext() {
        List<String> visited = new ArrayList<>();
        EmbeddedChannel ch = build(false, visited);
        try {
            ch.writeInbound("hello");
            assertIterableEquals(Arrays.asList("B", "A"), visited);
            assertEquals("ACK:hello", ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void channelWriteStartsFromTail() {
        List<String> visited = new ArrayList<>();
        EmbeddedChannel ch = build(true, visited);
        try {
            ch.writeInbound("hello");
            assertIterableEquals(Arrays.asList("D", "B", "A"), visited);
            assertEquals("ACK:hello", ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Kết quả kỳ vọng:

```text
C gọi ctx.writeAndFlush:
    B → A → HEAD
    outbound = "ACK:hello"

C gọi ctx.channel().writeAndFlush:
    D → B → A → HEAD
    outbound = "ACK:hello"
```

**Vì sao test không dùng StringEncoder?** `EmbeddedChannel` hỗ trợ đọc outbound object từ queue nội bộ, không đẩy String ra socket thật. Vì vậy test cô lập **đường đi của handler**, không đánh giá TCP send. Với một `NioSocketChannel` thật, message outbound phải được encoder chuyển thành kiểu mà transport hỗ trợ.

**Vì sao recorder dùng `ctx.write(msg, promise)`?** Recorder đang ở trong callback `write` của một **outbound handler**. Chuyển tiếp qua context giúp đi tới outbound handler trước nó và giữ đúng `ChannelPromise`; gọi `ctx.channel().write(...)` ở đây sẽ khởi động lại từ TAIL, có nguy cơ quay vào recorder lần nữa.

**Vì sao có thể thêm handler D sau C?** Một pipeline có thể chứa outbound handler ở nhiều vị trí. Netty không tự sắp lại thứ tự handler theo loại inbound/outbound; chính cách gọi qua `ctx` hay `Channel` quyết định handler nào nằm trên đường outbound.

## 5. Hệ quả với vị trí encoder: sai một vị trí có thể bỏ qua codec

### 5.1. Ví dụ StringEncoder ở sai phía so với context ghi

Giả sử handler nghiệp vụ C nhận request kiểu `String` rồi phản hồi cũng là `String`:

```text
HEAD
  ├── LengthFieldPrepender
  ├── BusinessHandler C  ◄── ctx.writeAndFlush("OK")
  ├── StringEncoder
TAIL
```

Khi C gọi `ctx.writeAndFlush("OK")`, outbound tìm từ C **về HEAD**. Nó gặp `LengthFieldPrepender` nhưng **không gặp `StringEncoder`** do encoder nằm phía **TAIL** của C. Tùy codec, Netty có thể bỏ qua message do không đúng kiểu, hoặc tiếp tục chuyển tới transport với kiểu không hợp lệ và báo lỗi.

Nếu thay bằng `ctx.channel().writeAndFlush("OK")`, đường đi khởi phát từ TAIL nên có cơ hội gặp `StringEncoder` trước `LengthFieldPrepender`. Tuy nhiên việc thay API để “chữa” encoder đặt nhầm chỗ khiến hành vi phụ thuộc vị trí ghi và khó bảo trì.

### 5.2. Đặt encoder phía HEAD của handler tạo response

Cấu hình điển hình cho giao thức TCP có **4 byte độ dài big-endian** trước chuỗi UTF-8:

```text
HEAD
  ├── LengthFieldBasedFrameDecoder       inbound
  ├── StringDecoder                      inbound
  ├── LengthFieldPrepender               outbound
  ├── StringEncoder                      outbound
  ├── BusinessHandler C                   inbound
TAIL
```

Inbound đi từ HEAD về C:

```text
TCP byte stream
  → LengthFieldBasedFrameDecoder → ByteBuf của payload
  → StringDecoder → String request
  → BusinessHandler
```

Outbound khi C gọi `ctx.writeAndFlush(String response)`:

```text
BusinessHandler C
  → StringEncoder → ByteBuf UTF-8
  → LengthFieldPrepender → header + payload
  → HEAD → TCP socket
```

Đây là điều cốt lõi: **thứ tự các outbound encoder nhìn từ HEAD ngược với thứ tự chạy khi ghi từ TAIL**. Trong trường hợp này, `StringEncoder` nằm sau `LengthFieldPrepender` trong danh sách nhưng **chạy trước** nó trên outbound.

Ví dụ cấu hình:

```java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

ChannelPipeline p = ch.pipeline();

// Input: 4-byte length + UTF-8 payload, tối đa 64 KiB payload.
p.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4));
p.addLast("stringDecoder",
    new StringDecoder(StandardCharsets.UTF_8));

// Outbound khi bắt đầu từ BusinessHandler đi ngược về HEAD:
// StringEncoder chạy trước LengthFieldPrepender.
p.addLast("frameEncoder", new LengthFieldPrepender(4));
p.addLast("stringEncoder",
    new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

`ch` là một TCP `SocketChannel` đã được tạo; `BusinessHandler` là handler ứng dụng tự viết. Với logic echo, ví dụ handler:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class BusinessHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) {
        ctx.writeAndFlush("ACK:" + request);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        cause.printStackTrace();
        ctx.close();
    }
}
```

Nếu dùng `ctx.channel().writeAndFlush("ACK:" + request)` trong pipeline này, hai encoder cũng sẽ được gọi vì chúng nằm trên đường từ TAIL. Nhưng **đừng suy từ sự tương đương trong một pipeline cố định thành tương đương ở mọi pipeline**. Chỉ cần thêm một outbound handler sau `business` thì sự khác biệt lập tức xuất hiện.

### 5.3. Data model qua outbound

| Trạm | Kiểu Java logic | Ví dụ với response `"OK"` |
| --- | --- | --- |
| BusinessHandler | `String` | `"OK"` |
| StringEncoder | `ByteBuf` | Byte UTF-8: `4F 4B` |
| LengthFieldPrepender | Header + payload dưới dạng các buffer outbound phù hợp | `00 00 00 02 4F 4B` |
| TCP transport | Byte stream | Truyền các byte theo thứ tự, không giữ ranh giới write thành message. |

`LengthFieldPrepender` trong Netty có thể ghi header và payload thành **hai message `ByteBuf` outbound** thay vì luôn gộp vào một buffer vật lý; trên dây dữ liệu logic vẫn là header rồi payload. Cấu trúc container buffer không phải ranh giới ứng dụng. TCP có thể chia/gộp dữ liệu giữa các lần read, vì vậy phải có framing decoder tương ứng ở phía nhận.

## 6. Outbound handler phải chuyển tiếp bằng ctx.write, không quay lại channel.write

### 6.1. Mẫu đúng cho ChannelOutboundHandlerAdapter

Một handler chỉ quan sát thời gian và kích thước mỗi message:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

public final class OutboundAuditHandler
        extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        long startedNanos = System.nanoTime();

        // Đăng ký listener cho promise nếu muốn biết kết quả write.
        promise.addListener(future -> {
            long elapsedNanos = System.nanoTime() - startedNanos;
            // Ghi metrics bằng công cụ phù hợp, không blocking logging.
            if (!future.isSuccess()) {
                // Có thể ghi nhận future.cause() hoặc counter lỗi.
            }
        });

        // Giữ message và promise, chuyển tiếp tới handler trước đó.
        ctx.write(msg, promise);
    }
}
```

Đối với handler này, `ctx.write(msg, promise)` là cách **truyền sự kiện outbound đi tiếp**, không phải một lựa chọn ngẫu nhiên có thể thay bằng `ctx.channel().write(msg)`.

### 6.2. Mẫu sai dễ dẫn tới lặp lại handler

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    // SAI: khởi động lại outbound từ TAIL.
    // Có thể lại đi vào chính handler này hoặc các handler trước đó.
    ctx.channel().write(msg);
}
```

Vấn đề:

- Handler đang xử lý message outbound nhưng `channel.write` khởi phát một đường duyệt mới từ TAIL.
- Đường đó đi qua chính handler này một lần nữa, có thể gây đệ quy/tạo thêm task/lặp vô hạn hoặc xử lý message nhiều lần.
- Lời gọi tạo một future/promise khác thay vì hoàn tất chính xác `promise` nhận được; future gốc có thể không được hoàn tất như mong đợi.
- Nếu handler mã hóa, ký hoặc biến đổi payload, lặp pipeline còn có nguy cơ **encode hai lần** hoặc giải phóng bộ nhớ sai.

**Quy tắc cho outbound handler:** khi muốn chuyển tiếp, gọi `ctx.write(msg, promise)`; nếu handler chủ động chặn message vì chính sách, hãy giải phóng reference-counted input phù hợp và **fail/complete promise** theo contract, không âm thầm giữ message mãi.

Ví dụ trường hợp từ chối dữ liệu đầu ra vượt giới hạn:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.buffer.ByteBuf;
import io.netty.util.ReferenceCountUtil;

public final class OutboundSizeGuard
        extends ChannelOutboundHandlerAdapter {

    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(
                new IllegalArgumentException("outbound payload too large"));
            return;
        }
        ctx.write(msg, promise);
    }
}
```

Đây là ví dụ **chặn `ByteBuf` tại đúng vị trí handler**. Nếu đặt guard sau business rồi business gọi `ctx.writeAndFlush(...)`, guard có thể bị bỏ qua. Nếu đặt guard trước business nhưng **trước encoder String → ByteBuf** theo đường outbound, guard sẽ thấy `ByteBuf` đã được encode; nếu sai vị trí, nó có thể thấy `String` và điều kiện `instanceof ByteBuf` không kiểm tra được payload thực tế.

Cần lựa chọn vị trí tương ứng **kiểu Java mà handler muốn kiểm soát**. Kiểm tra kích thước cuối cùng tại một điểm nhất định cũng không thay thế giới hạn frame/đọc đầu vào, backpressure và queue của ứng dụng.

## 7. ctx.write không có nghĩa ghi trực tiếp lên socket ngay lập tức

`ctx.write(msg)` và `channel.write(msg)` đều là thao tác ghi theo cơ chế Netty, nhưng một lời gọi `write` đơn thuần **không chủ động flush**.

| Lời gọi | Có gửi sự kiện write? | Có gửi sự kiện flush? |
| --- | --- | --- |
| `ctx.write(msg)` | Có, bắt đầu trước ctx. | Không. |
| `ctx.flush()` | Không phải write message mới. | Có, bắt đầu trước ctx. |
| `ctx.writeAndFlush(msg)` | Có. | Có. |
| `channel.write(msg)` | Có, bắt đầu từ TAIL. | Không. |
| `channel.flush()` | Không phải write message mới. | Có, bắt đầu từ TAIL. |
| `channel.writeAndFlush(msg)` | Có. | Có. |

### 7.1. Batching có lợi và có hại tùy mục tiêu

Nếu cần gửi nhiều message liên tiếp, có thể ghi rồi flush một lần:

```java
ctx.write(first);
ctx.write(second);
ctx.flush();
```

Batching có thể giảm số lần flush, syscall hoặc thao tác write ở một số workload, nhưng làm dữ liệu chờ lâu hơn nếu không có chính sách flush phù hợp. Các lệnh chỉ ghi mà quên flush có thể khiến client **không nhận response đúng hạn**.

**Điểm tinh tế:** `ctx.write(...); ctx.flush()` bắt đầu từ cùng vị trí context, nên chúng đi theo một nhánh outbound nhất quán. Nếu trộn `ctx.write(msg)` với `channel.flush()`, flush bắt đầu từ TAIL và có thể đi qua handler khác với đường write; một số outbound handler tùy biến có thể buffer hoặc biến đổi dữ liệu nên cần hiểu semantics trước khi trộn điểm bắt đầu.

### 7.2. Future của write không phải application ACK

`ChannelFuture` từ `writeAndFlush()` cho biết thao tác ghi của Netty thành công hay thất bại theo contract. Nó **không đảm bảo** remote peer đã đọc, decode, xác thực hoặc commit nghiệp vụ.

```java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        ctx.close();
    }
});
```

Không gọi `sync()` / `await()` trên future ghi **bên trong EventLoop**. Một EventLoop thường chia sẻ cho nhiều TCP/UDP channels; blocking ở một handler có thể gây tăng tail latency cho các channel khác. Dùng listener/callback hoặc offload công việc blocking ra executor có giới hạn.

## 8. Dữ liệu inbound và outbound có hai đường đi riêng

Một handler nhận message inbound bằng `channelRead0(...)` có thể gọi `ctx.fireChannelRead(msg)` để chuyển tiếp **inbound**, hoặc `ctx.write(...)` để sinh phản hồi **outbound**. Hai việc khác nhau:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Nếu handler này chỉ quan sát inbound:
    ctx.fireChannelRead(msg);
}
```

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    // Handler tiêu thụ inbound String và tạo một outbound String mới:
    ctx.writeAndFlush("ACK:" + request);
}
```

Một lỗi phổ biến là nhầm `ctx.fireChannelRead(response)` với ghi response ra mạng. Nó **không gửi outbound**; nó chuyển một inbound message tới handler kế tiếp hướng TAIL. Nếu handler phía sau không xử lý kiểu đó, message có thể rơi xuống cuối pipeline hoặc bị giải phóng theo cơ chế tail, thay vì đi tới socket.

Đối với `SimpleChannelInboundHandler<ByteBuf>` mặc định, input được auto-release sau `channelRead0()`. Nếu muốn **forward cùng input inbound** bằng `ctx.fireChannelRead(input)` hoặc gửi cùng buffer ra outbound bằng `ctx.writeAndFlush(input)`, cần cân nhắc `retain()` trước khi callback kết thúc để có reference sống cho consumer tiếp theo. Nếu không, có thể gặp `IllegalReferenceCountException` sau khi handler auto-release.

## 9. ByteBuf ownership khi thay đổi điểm bắt đầu

Việc chọn `ctx.write` hay `channel.write` thay đổi **đường đi message**, **không thay đổi** quy tắc ownership của `ByteBuf`. Một buffer gửi outbound cần có reference hợp lệ cho đến khi pipeline sử dụng/giải phóng nó theo contract.

Ví dụ echo một frame `ByteBuf` từ inbound:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ByteBufEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
        // Inbound sẽ auto-release reference ban đầu sau callback.
        // Retain một reference bổ sung cho outbound.
        ctx.writeAndFlush(inbound.retain());
    }
}
```

Không gọi `inbound.release()` ngay sau `ctx.writeAndFlush(inbound.retain())` trong callback mặc định vì handler cha sẽ tự release input. Cũng không quên release nếu **tự tiêu thụ** `ByteBuf` trong `ChannelInboundHandlerAdapter` mà không chuyển tiếp.

Nếu handler giữ `ByteBuf` sang worker executor, phải `copy()` hoặc `retain()` trước khi callback trả về, rồi release ở consumer khi hoàn tất, kể cả exception/rejection/cancellation. `slice()` và `duplicate()` thông thường chia sẻ backing memory và không tự động thêm một reference riêng; `retainedSlice()` / `retainedDuplicate()` dùng khi muốn view có lifetime được giữ thêm.

**Nếu outbound encoder bị bỏ qua:** một `String` hoặc POJO có thể chưa thành `ByteBuf`, còn nếu `ByteBuf` đã được tạo mà không có handler tiếp nhận/ghi đúng, cần xử lý promise và release đúng ở mọi nhánh. Vì vậy debug lỗi write phải kiểm tra **cả đường duyệt handler lẫn reference count**, không chỉ kiểm tra message content.

### 9.1. Quan sát reference counting trong test

Một `ByteBuf` mới cấp phát thường bắt đầu với `refCnt() == 1`. Khi `SimpleChannelInboundHandler<ByteBuf>` auto-release input, reference count giảm. Khi echo bằng `retain()`, Netty outbound sở hữu reference bổ sung. `EmbeddedChannel` cho phép lấy outbound buffer từ queue, và **test phải release buffer đã readOutbound()**. Không lấy một `ByteBuf` ra rồi để test kết thúc mà không release.

Ví dụ nhỏ không có encoder, tập trung ownership:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;

// Đặt trong phương thức test JUnit 5.
EmbeddedChannel ch = new EmbeddedChannel(
    new SimpleChannelInboundHandler<ByteBuf>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {
            ctx.writeAndFlush(msg.retain());
        }
    }
);

ch.writeInbound(
    Unpooled.copiedBuffer("ping", StandardCharsets.UTF_8)
);
ByteBuf outbound = ch.readOutbound();
try {
    assertEquals("ping", outbound.toString(StandardCharsets.UTF_8));
    assertEquals(1, outbound.refCnt()); // Reference do outbound sở hữu.
} finally {
    outbound.release();  // Test chuyển từ refCnt 1 → 0.
    ch.finishAndReleaseAll();
}
```

Test trên không có TCP socket thật nên không chứng minh p99, network throughput hoặc behavior của kernel. Nhưng nó giúp phát hiện lỗi chuyển quyền sở hữu khi handler echo một buffer.

## 10. TLS, codec và giám sát: vì sao đặt vị trí handler rất quan trọng?

### 10.1. TLS nên ở phía HEAD so với protocol codec

Với TCP+TLS, `SslHandler` thường được đặt gần HEAD để nhận byte mã hóa từ socket trên inbound và mã hóa outbound sau khi các encoder ứng dụng tạo byte rõ nghĩa.

```text
HEAD
  ├── SslHandler                     inbound decrypt / outbound encrypt
  ├── LengthFieldBasedFrameDecoder  inbound
  ├── StringDecoder                 inbound
  ├── LengthFieldPrepender          outbound
  ├── StringEncoder                 outbound
  ├── BusinessHandler               inbound
TAIL
```

Trong pipeline này, `ctx.writeAndFlush(String)` tại `BusinessHandler` đi ngược qua `StringEncoder` → `LengthFieldPrepender` → `SslHandler` → HEAD. Nếu viết từ một context **ở phía trước `SslHandler`** hoặc bypass nó bằng thiết kế handler không hợp lý, dữ liệu có thể không được mã hóa như dự kiến.

Một outbound handler bắt buộc cho bảo mật cần được đặt sao cho **mọi đường ghi hợp lệ đều đi qua nó**. Không nên chỉ dựa vào thói quen “thường gọi `channel.write`” nếu phần khác của code có thể dùng `ctx.write` từ các context khác nhau.

**Cảnh báo:** không cố “sửa” lỗi bypass TLS bằng cách tự mã hóa thủ công ở business handler hoặc gọi lung tung các phương thức qua channel; hãy thiết kế lại pipeline và điểm ghi. TLS handshake completion khác `channelActive()` và cần được quản lý qua `SslHandler.handshakeFuture()` và trạng thái ứng dụng tương ứng.

### 10.2. Logging và metric cũng có phạm vi quan sát

Giả sử một outbound metrics handler được thêm **sau** business handler:

```java
p.addLast("business", new BusinessHandler());
p.addLast("outboundMetrics", new OutboundMetricsHandler());
```

Nếu business handler sử dụng `ctx.writeAndFlush(...)`, outbound metrics handler sau nó **không nhận sự kiện write đó**. Đội vận hành có thể tưởng rằng server không gửi response vì metric ghi nhận bằng 0, dù dữ liệu thực sự đi ra mạng.

Có ba cách xử lý tùy mục tiêu:

1. **Đưa metrics handler về phía HEAD** của các context cần quan sát.
2. **Thống nhất chủ trương gọi `channel.writeAndFlush(...)`** từ tầng phát response trên một nhánh pipeline được thiết kế rõ, nếu muốn xử lý toàn bộ handler từ TAIL.
3. **Đặt metrics tại điểm chắc chắn thuộc đường đi** hoặc thu thập ở nhiều cấp (ứng dụng, encoder, outbound queue, socket). Phân biệt số response tạo ra, số write thành công, số ACK nghiệp vụ.

Với handler tracing/logging, tránh log mọi message đồng bộ khi tải cao; logging blocking trên `EventLoop` có thể tự làm latency xấu đi.

### 10.3. Việc thay đổi động pipeline làm “trước/sau” thay đổi

Netty hỗ trợ `pipeline.addFirst(...)`, `addLast(...)`, `addBefore(...)`, `addAfter(...)`, `remove(...)`, `replace(...)`. Ví dụ khi HTTP upgrade lên WebSocket, một số handler HTTP có thể bị thay thế.

Bất kỳ thay đổi runtime nào đều phải xem lại đường outbound, đặc biệt nếu code gọi qua `ctx` của handler đang được di chuyển hoặc có handler mới thêm ở phía sau nó. Một code path vẫn compile nhưng có thể bỏ qua một outbound handler mới. Dùng integration test và `EmbeddedChannel` để kiểm tra lại các loại message trước/sau khi pipeline thay đổi.

## 11. ctx.write và channel.write trên TCP so với UDP

Sự khác biệt **điểm bắt đầu outbound** là thuộc `ChannelPipeline`, vì vậy vẫn tồn tại ở TCP, UDP, HTTP, WebSocket và các giao thức chạy trên Netty. Điều thay đổi là **kiểu message cuối cùng** và semantics của transport.

| Transport/protocol | Message outbound thường gặp | Lưu ý |
| --- | --- | --- |
| TCP stream | `ByteBuf` sau codec/framing | TCP không có ranh giới message; cần decoder phía nhận. |
| UDP chưa connect | `DatagramPacket(ByteBuf content, recipient)` | Phải chỉ định địa chỉ nhận cho từng datagram. |
| UDP đã connect | Có thể gửi payload theo remote association khi transport hỗ trợ | Không có bảo đảm giao hàng hay TCP handshake. |
| HTTP/1.1 | `HttpResponse`/`HttpContent` rồi encode thành `ByteBuf` | Codec HTTP phải thuộc đường outbound được chọn. |
| WebSocket | `TextWebSocketFrame`, `BinaryWebSocketFrame`... | Frame encoder phải được đi qua trước socket; quản lý reference-counted frame. |
| TCP+TLS | ByteBuf đã qua mã hóa bằng `SslHandler` | Đảm bảo outbound không bypass SslHandler. |

Ví dụ UDP echo (handler đã nhận một datagram từ peer):

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

public final class UdpReplyHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket incoming) {
        ByteBuf reply = incoming.content().copy();
        ctx.writeAndFlush(
            new DatagramPacket(reply, incoming.sender()));
    }
}
```

Ví dụ này tạo bản sao payload có ownership riêng cho outbound. Input `DatagramPacket` được auto-release sau callback, không release thủ công lần nữa. Khi có một outbound handler kiểm tra datagram đặt **sau** `UdpReplyHandler`, `ctx.writeAndFlush(...)` sẽ bỏ qua handler đó; nếu chính sách yêu cầu kiểm tra mọi UDP packet, phải đặt handler kiểm tra trước context phát reply hoặc chọn đường ghi thống nhất.

## 12. Backpressure và đường write thực tế

Netty sử dụng `Channel.isWritable()` cùng `channelWritabilityChanged()` để báo áp lực trên pending outbound, theo `WriteBufferWaterMark` và trạng thái liên quan. Cơ chế này **không quyết định** nên bắt đầu outbound ở ctx hay channel: cả hai cần đưa message cuối cùng qua tầng transport đúng.

```mermaid
flowchart LR
    P["Producer tạo response"] --> B["Outbound handlers / encoder"]
    B --> O["Channel outbound buffer"]
    O --> S["Socket / peer đọc dữ liệu"]
    O -. "vượt high watermark" .-> W["isWritable = false"]
    W --> R["Giảm tốc / bounded queue / từ chối"]
    R -. "điều tiết producer" .-> P
```

Ví dụ đặt ngưỡng cho **child TCP Channels** của server:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Khi pending outbound vượt high watermark, channel thường chuyển sang không writable và có thể khôi phục sau khi giảm dưới low watermark. Watermark là **ngưỡng cảnh báo/điều tiết**, không phải giới hạn cứng toàn bộ heap/direct memory. Cần thêm giới hạn request in-flight, bounded queue cho executor, timeout và chính sách slow-consumer.

Nếu `ctx.writeAndFlush(...)` bỏ qua một outbound handler có chức năng throttling hoặc đếm byte, chính sách bảo vệ đó không được áp dụng. Nên đặt cơ chế bảo vệ ở **vị trí bắt buộc đi qua** và kiểm thử các lệnh ghi từ nhiều context.

Đừng dùng `Thread.sleep()` để chờ channel trở lại writable trong `EventLoop`, vì điều đó chặn các `Channel` khác cùng loop. Thay bằng listener/sự kiện writability, scheduling nhẹ hoặc điều tiết producer có giới hạn. Với UDP không có TCP flow control bảo đảm, cần giới hạn rate/drop hoặc feedback ở tầng protocol.

## 13. Debug một outbound write đi sai đường

Khi response không gửi được hoặc thiếu xử lý, hãy kiểm tra theo thứ tự sau.

1. **Xác định API gọi:** `ctx.writeAndFlush`, `channel.writeAndFlush` hay `pipeline.writeAndFlush`?
2. **Xác định context hiện tại:** handler nào thực sự gọi `ctx.write`? Handler đó đang ở trước/sau encoder hay audit?
3. **Vẽ pipeline theo thứ tự HEAD → TAIL:** đánh dấu inbound/outbound cho từng handler; outbound thực tế đi ngược về HEAD.
4. **Vẽ kiểu message tại từng điểm:** `String` → `ByteBuf` → length header + payload → TLS encrypted byte.
5. **Kiểm tra handler có bị bypass không:** outbound handler nằm phía TAIL so với ctx sẽ không chạy nếu gọi qua ctx đó.
6. **Kiểm tra write/flush:** gọi `write` mà quên `flush` có thể giữ response chờ đẩy xuống transport.
7. **Kiểm tra promise/future:** addListener, xem `cause()` khi lỗi, không block EventLoop bằng `sync()`.
8. **Kiểm tra buffer ownership:** message reference-counted có bị release sớm, release trùng hoặc bị giữ vô hạn không?
9. **Kiểm tra writable và queue:** peer đọc chậm, pending outbound, timeout và capacity của worker.
10. **Kiểm tra protocol và TLS:** socket active chưa chắc TLS handshake ready; message có được encoder phù hợp xử lý?
11. **Kiểm tra thay đổi runtime:** pipeline có add/remove/replace handler sau khi connection đã hoạt động không?
12. **Tạo test tái hiện:** dùng `EmbeddedChannel` ghi lại thứ tự outbound handler, kiểm tra data model và reference counting. Sau đó chạy socket/TLS integration test nếu liên quan mạng thật.

| Hiện tượng | Nguyên nhân đáng nghi | Hướng kiểm tra |
| --- | --- | --- |
| `channel.writeAndFlush` có metric còn `ctx.writeAndFlush` không | Metric handler nằm phía TAIL so với ctx. | In thứ tự pipeline; đặt handler về phía HEAD hoặc đổi điểm ghi theo thiết kế. |
| Write một `String` gây lỗi kiểu dữ liệu | `StringEncoder` bị bypass do nằm sau context. | Đổi vị trí encoder cho đường ctx outbound. |
| Handler outbound chạy lặp lại | Gọi `channel.write` từ trong `write(ctx,msg,promise)`. | Thay bằng `ctx.write(msg,promise)`. |
| Client không thấy response dù không có exception | Quên flush, queue/codec đang giữ dữ liệu hoặc peer đọc chậm. | Phân biệt `write` và `flush`, kiểm tra future/pending bytes. |
| Lỗi `IllegalReferenceCountException` | Input auto-release trong khi outbound chưa sở hữu reference hợp lệ. | `retain/copy` và release đúng theo vòng đời. |
| Response không đi qua TLS/validator | Điểm ghi nằm phía HEAD của handler bắt buộc. | Thiết kế lại pipeline và test đường outbound. |
| p99 tăng khi nhiều client đồng thời | Blocking EventLoop, không writable, queue backlog hoặc downstream chậm. | Đo event loop lag, pending writes, GC và success throughput. |

## 14. Bài tập thực hành

### 14.1. Bài tập A — dự đoán thứ tự, rồi xác minh

Cho pipeline:

```text
HEAD
  1. A (outbound)
  2. B (inbound)
  3. C (outbound)
  4. D (inbound, phát response)
  5. E (outbound)
TAIL
```

Hãy dự đoán những handler outbound chạy khi D gọi:

1. `ctx.writeAndFlush(msg)`.
2. `ctx.channel().writeAndFlush(msg)`.
3. `ctx.pipeline().writeAndFlush(msg)`.

**Đáp án:** (1) C → A; (2) và (3) E → C → A. B/D là inbound handler nên không tham gia write, nhưng D vẫn tạo điểm bắt đầu cho phương thức qua ctx.

Sửa test ở mục 4 theo pipeline này và kiểm chứng bằng danh sách tên handler.

### 14.2. Bài tập B — encoder và validator

Tạo pipeline cho length-prefixed TCP:

```text
HEAD
  frameDecoder (inbound)
  stringDecoder (inbound)
  frameEncoder (outbound)
  stringEncoder (outbound)
  responseValidator (outbound)
  business (inbound)
  auditTail (outbound)
TAIL
```

Cho business trả một `String` bằng `ctx.writeAndFlush`. Kiểm tra liệu response đi qua `responseValidator` và `auditTail` không. Hãy chuyển `auditTail` về phía HEAD hoặc thay đổi chiến lược ghi nếu yêu cầu audit mọi response. Xác định kiểu dữ liệu tại validator và tại StringEncoder. Không chỉ kiểm tra có nhận được byte; hãy kiểm tra **handler bắt buộc đã được gọi**.

### 14.3. Bài tập C — chứng minh lỗi chuyển tiếp trong outbound handler

Viết một `ChannelOutboundHandlerAdapter` mà phương thức `write(...)` gọi `channel.write(msg)` thay vì `ctx.write(msg, promise)`. Chạy trong `EmbeddedChannel` có giới hạn số lần ghi và ghi lại callback để quan sát lặp. **Không đưa đoạn gây vòng lặp vô hạn vào server production**. Sau đó sửa bằng `ctx.write(msg,promise)`, bổ sung listener và kiểm chứng promise hoàn tất.

### 14.4. Bài tập D — ByteBuf và backpressure

Tạo TCP echo handler dùng `SimpleChannelInboundHandler<ByteBuf>`; echo bằng `ctx.writeAndFlush(msg.retain())`. Dùng `EmbeddedChannel` để đọc outbound và release buffer. Sau đó thêm outbound handler đếm số byte **phía HEAD so với business** và kiểm chứng nó quan sát được write khi gọi qua ctx.

Trong integration test TCP thực, cho một client đọc chậm, đo `isWritable`/pending outbound và thử bounded queue, timeout. Không suy từ `EmbeddedChannel` rằng throughput hoặc backpressure kernel đã được mô phỏng chính xác.

### 14.5. Bài tập E — bảo đảm TLS và audit trên đúng nhánh

Lập sơ đồ handler cho một TCP+TLS server có framing, String codec, business, outbound audit. Đặt `SslHandler` gần HEAD. Viết test xác minh mọi response nghiệp vụ phải đi qua encoder, audit và TLS ở luồng outbound. Phân biệt phần có thể kiểm thử bằng `EmbeddedChannel` (sự kiện handler, codec) với phần cần socket/TLS integration test (bắt tay, certificate, mã hóa trên dây).

## 15. Câu hỏi tự kiểm tra

1. Vì sao `ctx.write(...)` không tương đương hoàn toàn `channel.write(...)` dù cả hai đều là outbound operation?
2. Outbound đi theo hướng HEAD → TAIL hay TAIL → HEAD trong `ChannelPipeline`?
3. Gọi `ctx.writeAndFlush` từ một inbound-only handler có tạo outbound không? Tại sao?
4. Những outbound handler nào bị bỏ qua nếu chúng nằm sau context hiện tại về phía TAIL?
5. Vì sao `ChannelOutboundHandlerAdapter.write` nên dùng `ctx.write(msg,promise)` thay vì `ctx.channel().write(msg)`?
6. `channel.writeAndFlush` được gọi từ business handler có luôn nhanh hơn `ctx.writeAndFlush` không?
7. Nếu `LengthFieldPrepender` nằm phía HEAD của `StringEncoder`, thứ tự nào được thực thi khi business gọi `ctx.writeAndFlush(String)`?
8. Một `StringEncoder` nằm phía TAIL so với business có được gọi khi business dùng `ctx.writeAndFlush(String)` không?
9. Khác biệt giữa `write`, `flush` và `writeAndFlush` là gì?
10. `ChannelFuture` ghi thành công có đảm bảo peer xử lý business request không?
11. Tại sao `SimpleChannelInboundHandler<ByteBuf>` echo input bằng `writeAndFlush(input)` không retain có thể gặp use-after-release?
12. Vì sao `EmbeddedChannel` giúp xác minh thứ tự handler nhưng không chứng minh TCP latency thực tế?
13. Khi một outbound metrics handler bị bỏ qua, bạn nên thay vị trí handler hay thay điểm bắt đầu ghi? Cần dựa vào tiêu chí nào?
14. Vì sao muốn áp dụng TLS/validator bắt buộc phải kiểm tra **mọi điểm gọi write**?
15. Nếu có nhiều producer, một số gọi `ctx.write`, một số gọi `channel.write`, bạn cần chuẩn hóa và kiểm thử những gì để không có nhánh bypass security/metrics/backpressure?

**Kết luận:** `ctx.write` bắt đầu outbound **từ context hiện tại về phía HEAD**; `channel.write` bắt đầu **từ TAIL về phía HEAD**. Do đó hai lời gọi chỉ tương đương về handler được đi qua trong **những pipeline/vị trí cụ thể**, không phải mọi tình huống. Khi thiết kế Netty client/server, luôn xác định **context phát write**, **thứ tự outbound encoder**, **kiểu dữ liệu**, **promise/future**, **reference counting** và **backpressure**; dùng `EmbeddedChannel` để biến sự khác biệt này thành một phép kiểm tra có thể tái hiện.
