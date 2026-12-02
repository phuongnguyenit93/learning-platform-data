# Chuyển tiếp, thay thế hoặc tiêu thụ thông điệp

## 1. Ba quyết định cốt lõi của một ChannelHandler

Trong Netty, một thông điệp đi qua `ChannelPipeline` không bắt buộc phải được mọi handler xử lý giống nhau. Mỗi handler nhận được message phải đưa ra một quyết định rõ ràng:

1. **Chuyển tiếp (forward):** message vẫn hữu ích cho handler tiếp theo, nên chuyển **cùng message** xuống pipeline.
2. **Thay thế/biến đổi (transform/replace):** handler diễn giải message hiện tại, tạo **message khác** (đổi kiểu hoặc nội dung) và chuyển kết quả xuống pipeline.
3. **Tiêu thụ (consume/drop):** handler xử lý xong hoặc chủ động từ chối message; **không** phát message đó tới handler tiếp theo.

Đây là trọng tâm của phần **Thiết kế Handler** trong module **RUNTIME_NETWORK_ENGINE_NETTY**. Khi xây dựng server/client TCP/UDP bất đồng bộ, quyết định này ảnh hưởng trực tiếp đến framing, codec, xác thực, xử lý nghiệp vụ, vòng đời `ByteBuf`, reference counting, backpressure và kiểm thử bằng `EmbeddedChannel`.

Với message sử dụng reference counting, mỗi quyết định còn đi kèm **quyền sở hữu (ownership)**: ai chịu trách nhiệm giải phóng object sau khi xử lý? Nếu chuyển tiếp mà release sớm sẽ phát sinh `IllegalReferenceCountException`; nếu tiêu thụ mà không release có thể gây memory leak.

### Bản đồ tư duy

~~~text
TCP bytes -> FrameDecoder -> MessageDecoder -> Gate -> BusinessHandler
                                               |
                                               +-- Forward:
                                               |       ctx.fireChannelRead(msg)
                                               |
                                               +-- Transform:
                                               |       tạo message mới
                                               |       chuyển message mới
                                               |       xử lý ownership message cũ
                                               |
                                               +-- Consume:
                                                       không chuyển tiếp
                                                       giải phóng nếu cần

                        Outbound phản hồi:
BusinessHandler -> Encoder -> Transport -> Client
~~~

Ví dụ: một pipeline nhận chuỗi `PING\n`, decoder chuyển byte sang `String`, validator xác nhận hợp lệ rồi **forward**, parser biến chuỗi thành `Command` rồi **replace**, handler nghiệp vụ nhận `Command` và **consume** để phát phản hồi `PONG\n`.

**Phân biệt thuật ngữ:** “thay thế thông điệp” là biến đổi *message* đang xử lý, khác với `pipeline.replace(...)` là **thay một handler trong cấu trúc pipeline**. Bài này tập trung vào quyết định xử lý message; ở một số tình huống có thể phải thay handler, nhưng hai thao tác không đồng nghĩa.

## 2. Luồng message và hợp đồng của từng handler

`ChannelPipeline` là chuỗi các `ChannelHandlerContext` liên kết với một `Channel`. Với sự kiện **inbound** như `channelRead`:

~~~text
HEAD -> frame -> stringDecoder -> audit -> parser -> business -> TAIL
          |          |            |        |         |
        ByteBuf     String      String   Command    consume
                   transform    forward  transform   + write
~~~

Từng handler chỉ nên phụ trách một nhiệm vụ có thể kiểm chứng:

| Handler | Input mong đợi | Quyết định | Output inbound |
| --- | --- | --- | --- |
| Frame decoder | Byte stream trong `ByteBuf` | Ghép/định khung | `ByteBuf` chứa frame |
| String decoder | `ByteBuf` của một frame | Transform | `String` UTF-8 |
| Audit/filter nhẹ | `String` | Forward hoặc consume theo quy tắc | Cùng `String` hoặc không có |
| Command parser | `String` | Transform hoặc consume | `Command` hoặc không có |
| Business handler | `Command` | Consume; phát phản hồi outbound | Không forward command |
| String encoder | Outbound `String` | Transform | Outbound `ByteBuf` |

**Một pipeline có hai chiều:** inbound đi từ HEAD tới TAIL, outbound đi ngược từ TAIL về HEAD. Handler nghiệp vụ gọi `ctx.writeAndFlush(response)` tạo **sự kiện outbound**, không phải sự kiện `channelRead` mới.

### ChannelHandlerContext so với ChannelPipeline

- `ctx.fireChannelRead(msg)` bắt đầu ở **handler inbound tiếp theo sau context hiện tại**.
- `pipeline.fireChannelRead(msg)` phát inbound từ **đầu pipeline**. Không dùng để chuyển tiếp thông thường, vì dễ chạy lại decoder hoặc validator không dành cho kiểu message đã biến đổi.
- `ctx.writeAndFlush(msg)` đi ngược về phía HEAD **từ context hiện tại**.
- `channel.writeAndFlush(msg)` khởi phát từ phía TAIL, phù hợp nếu muốn đi qua toàn bộ các outbound handler hiện tại.

Do vậy, khi một handler đã nhận một `String` từ decoder, không nên dùng `pipeline.fireChannelRead(string)` để gửi message cho handler sau: nó có thể trở lại một decoder chờ `ByteBuf` hoặc lặp qua filter đã xử lý.

## 3. Quyết định 1 — chuyển tiếp nguyên message

Một handler dạng quan sát, kiểm tra điều kiện nhẹ hoặc gắn metric có thể không thay đổi message, chỉ làm việc rồi chuyển tiếp nó:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class ForwardingAuditHandler
        extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Quan sát nhẹ: không lưu msg cho worker xử lý về sau.
        countObservedMessage();
        ctx.fireChannelRead(msg); // Chuyển cùng object tới handler kế tiếp.
    }

    private void countObservedMessage() {
        // Triển khai counter nhẹ, không chặn EventLoop.
    }
}
~~~

Với `ChannelInboundHandlerAdapter`, handler **không được Netty tự release message hộ** theo cách của `SimpleChannelInboundHandler`. Khi gọi `ctx.fireChannelRead(msg)`, handler thường chuyển trách nhiệm xử lý message cho downstream. **Không** gọi `ReferenceCountUtil.release(msg)` ngay sau đó chỉ vì handler đã “xong việc”.

### Trường hợp forward theo điều kiện

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ctx.fireChannelRead(msg); // Không phải kiểu mình xử lý.
        return;
    }

    ByteBuf buf = (ByteBuf) msg;
    if (!buf.isReadable()) {
        // Chọn tiêu thụ buffer rỗng: tự release vì không forward.
        buf.release();
        return;
    }

    ctx.fireChannelRead(buf); // Chuyển ownership đi tiếp.
}
~~~

Đây là ví dụ lọc `ByteBuf` (cần import Netty tương ứng); trong giao thức thực, **buffer rỗng có thể mang ý nghĩa hợp lệ**, nên chỉ drop khi protocol cho phép.

**Hợp đồng forward:** nếu handler đã chuyển cùng một đối tượng reference-counted tới downstream, không giữ nó để truy cập bất đồng bộ, không release lại một reference đã chuyển và không forward lần thứ hai nếu không chủ đích `retain()` thêm.

### Forward sự kiện khác với forward message

Một handler kế thừa `ChannelInboundHandlerAdapter` có thể dùng các callback mặc định của lớp cha để chuyển tiếp nhiều sự kiện vòng đời. Nhưng nếu override, cần biết mình có phải gọi:

~~~java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    // Thực hiện thao tác ngắn.
    ctx.fireChannelReadComplete();
}

@Override
public void channelActive(ChannelHandlerContext ctx) {
    ctx.fireChannelActive();
}
~~~

Không gọi `ctx.fireChannelReadComplete()` **thay cho** `ctx.fireChannelRead(msg)`. Cái đầu phát sự kiện hoàn tất một đợt đọc, không mang một message. Ngược lại, việc nuốt `channelReadComplete` hoặc sự kiện lifecycle có thể ảnh hưởng downstream nếu handler sau cần sự kiện đó.

## 4. Quyết định 2 — tiêu thụ message

Một handler **consume** khi nó là điểm kết thúc của message ở tầng hiện tại, hoặc một điều kiện giao thức cho phép bỏ/từ chối message đó.

Ví dụ handler nhận request đã parse:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class PingHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) {
        if ("PING".equals(request)) {
            ctx.writeAndFlush("PONG\n");
        } else {
            ctx.writeAndFlush("ERROR\n");
        }
        // Không gọi fireChannelRead(request):
        // request đã được xử lý ở điểm cuối này.
    }
}
~~~

Đây là đoạn mã handler, cần pipeline outbound có `StringEncoder` trước handler nếu phát `String` theo `ctx.writeAndFlush`.

Trong Netty 4.x, `SimpleChannelInboundHandler<I>` có cơ chế **`autoRelease` mặc định bật** cho những inbound message có kiểu `I` mà nó xử lý. Khi message là `String` hoặc object Java thông thường không reference-counted, thao tác release không thay đổi gì. Khi message là `ByteBuf`, nó thực sự ảnh hưởng tới refcount.

### Tiêu thụ không có nghĩa là bỏ qua lỗi

Một validator có thể chủ động không phát message xuống downstream khi phát hiện input không hợp lệ. Nhưng ứng dụng còn phải quyết định:

- Trả mã lỗi hay phản hồi từ chối?
- Có đóng channel không?
- Có cần metric/log an toàn để nhận diện dữ liệu lỗi?
- Có giới hạn số lần vi phạm hoặc kích thước message không?
- Ai giải phóng message inbound đang bị bỏ?

Ví dụ với `ChannelInboundHandlerAdapter`:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isRejected(msg)) {
        ReferenceCountUtil.release(msg); // Không forward => release.
        ctx.writeAndFlush("REJECTED\n");
        return;
    }
    ctx.fireChannelRead(msg);            // Forward => không release thêm.
}
~~~

`isRejected(...)` là hàm của ứng dụng; `ReferenceCountUtil.release` hoạt động an toàn cả với object không reference-counted (không làm gì), còn outbound `String` cần encoder phù hợp. Nên thiết kế logic ngoại lệ rõ ràng để message được xử lý/release đúng ngay cả khi validator hoặc thao tác khác báo lỗi.

### Không tiêu thụ nhầm vì thiếu lời gọi forward

Với `ChannelInboundHandlerAdapter`, override `channelRead` nhưng quên `ctx.fireChannelRead(msg)` có thể khiến message biến mất khỏi pipeline. Nếu `msg` là `ByteBuf` mà bạn cũng quên `release()`, đây đồng thời là lỗi logic và memory leak.

**Quy tắc kiểm tra:** sau khi handler nhận message, phải tồn tại một chủ sở hữu rõ ràng: downstream, handler hiện tại, hoặc worker đã nhận reference hợp lệ. “Không làm gì” không phải chiến lược ownership.

## 5. Quyết định 3 — thay thế/biến đổi message

Handler transform nhận message `A`, tạo message `B` rồi chuyển **`B`** cho downstream. Nó không nhất thiết tự thay đổi cấu trúc pipeline:

~~~text
ByteBuf chứa dòng "ECHO hello"
    |
    v
StringDecoder -> "ECHO hello"
    |
    v
CommandParser -> Command(type=ECHO, payload="hello")
    |
    v
CommandHandler -> outbound "ECHO:hello\n"
~~~

Việc transform hữu ích cho thiết kế rõ tầng:

- Framing: byte stream TCP thành từng frame.
- Decoding: frame bytes thành String/DTO.
- Parsing: text hoặc binary payload thành lệnh có ý nghĩa.
- Normalization: chuẩn hóa định dạng và đảm bảo dữ liệu theo schema.
- Routing: message nhiều loại thành những command/event cụ thể.

### MessageToMessageDecoder: cách transform nhất quán

Netty cung cấp `MessageToMessageDecoder<I>`, nơi handler ghi message output vào danh sách `out`. Framework sau đó chuyển tiếp từng output tới handler sau:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

final class CommandParser extends MessageToMessageDecoder<String> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String text,
            List<Object> out) {
        if ("DROP".equals(text)) {
            return; // Consume: không có output.
        }
        if ("PING".equals(text)) {
            out.add(new Command("PING", ""));
            return;
        }
        if (text.startsWith("ECHO ")) {
            out.add(new Command("ECHO", text.substring(5)));
            return;
        }
        out.add(new Command("INVALID", text));
    }
}
~~~

Trong ví dụ, `Command` là value object do ứng dụng định nghĩa. Với `MessageToMessageDecoder`, việc thêm đối tượng vào `out` là cách chuẩn để phát **message mới**. Một input có thể sinh **0, 1 hoặc nhiều** output; 0 output biểu thị consume ở tầng decoder. Những output đó đi tiếp theo luồng inbound từ context hiện tại.

**Lưu ý về tài nguyên:** `MessageToMessageDecoder` mặc định giải phóng inbound message được nó nhận và xử lý theo hợp đồng auto-release của lớp. Với `String` thì không ảnh hưởng; với `ByteBuf` cần cân nhắc reference counting khi output sử dụng lại vùng nhớ input.

### Nếu output là một phần của ByteBuf input

Với một frame đã được tách hoàn chỉnh bởi decoder upstream, có thể dùng `MessageToMessageDecoder<ByteBuf>` để đọc byte loại thông điệp và chuyển phần payload còn lại xuống pipeline:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

final class PayloadSelector
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {
        if (!frame.isReadable()) {
            return; // Input frame rỗng được consume.
        }

        int type = frame.readUnsignedByte();
        if (type == 0) {
            return; // Message có loại được protocol cho phép bỏ qua.
        }
        if (type != 1) {
            throw new CorruptedFrameException("Unknown frame type");
        }

        // Vẫn chia sẻ vùng nhớ với frame; giữ một reference mới cho output.
        ByteBuf payload = frame.readRetainedSlice(frame.readableBytes());
        out.add(payload);
        // Lớp cha sẽ release frame gốc khi decode kết thúc.
        // Downstream nay sở hữu reference của payload.
    }
}
~~~

**Điều kiện tiên quyết:** `frame` phải là **message đã có ranh giới rõ ràng**. Nếu đặt selector này ngay sau TCP transport mà không có framing phù hợp, một lần `channelRead` có thể chỉ chứa một phần frame hoặc gộp nhiều frame; đọc byte đầu làm loại lệnh sẽ sai.

Không dùng `frame.readSlice(...)` (không tăng refcount) rồi đưa trực tiếp vào `out` nếu lớp cha sẽ release input và downstream cần truy cập slice sau đó. `readRetainedSlice(...)` giữ reference thích hợp; downstream có trách nhiệm release khi tiêu thụ.

## 6. Bảng ownership: tiến/lùi một reference có nghĩa gì?

Với `ByteBuf`, `refCnt()` thường biểu thị số reference đang còn sống của vùng dữ liệu. Các view như `slice()` và `duplicate()` có thể chia sẻ bộ nhớ với buffer gốc; những thao tác *retained* tăng reference count phù hợp.

| Handler/API | Khi forward | Khi consume | Khi tạo output mới |
| --- | --- | --- | --- |
| `ChannelInboundHandlerAdapter` | `ctx.fireChannelRead(msg)`, không release lại | `ReferenceCountUtil.release(msg)` nếu còn sở hữu | Tạo B, chuyển B, release A theo ownership |
| `SimpleChannelInboundHandler<ByteBuf>`, autoRelease mặc định | Nếu forward cùng buffer: `ctx.fireChannelRead(msg.retain())` | Không tự release trong `channelRead0` (lớp cha release sau callback) | Tạo B hợp lệ, chuyển B; lớp cha release input |
| `SimpleChannelInboundHandler<String>` | Có thể forward `String` nhưng phải hiểu handler đã nhận kiểu phù hợp | Kết thúc callback, không cần giải phóng String | Forward object mới; không có refcount của String |
| `MessageToMessageDecoder<ByteBuf>` | Muốn phát lại input: `out.add(msg.retain())` | Không thêm output; lớp cha release input | `out.add(newValue)` và để lớp cha release input; với view phải retained |
| `MessageToMessageDecoder<String>` | `out.add(text)` nếu muốn giữ nguyên | Không thêm output | `out.add(new Command(...))` |
| Handler chuyển việc sang worker | Chuyển ownership theo hợp đồng cụ thể | Hủy task phải release phần đang sở hữu | Copy sang immutable hoặc retain/release cân bằng |

**Không sửa refcount theo thói quen.** Cần đọc hợp đồng của đúng lớp handler đang dùng. Hai lỗi đối nghịch:

~~~java
// SAI: Adapter forward rồi release cùng reference.
// Downstream có thể thấy ByteBuf đã bị giải phóng.
ctx.fireChannelRead(buf);
buf.release();
~~~

~~~java
// SAI: SimpleChannelInboundHandler<ByteBuf> autoRelease,
// nhưng forward thẳng mà không retain.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    ctx.fireChannelRead(buf);
    // Lớp cha sẽ release buf sau khi callback trả về.
}
~~~

Cách hợp lệ trong ví dụ thứ hai là:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    ctx.fireChannelRead(buf.retain());
    // Auto-release giảm reference của handler hiện tại;
    // downstream vẫn giữ một reference hợp lệ.
}
~~~

Nếu downstream lưu message cho xử lý bất đồng bộ, nó phải nhận ownership đúng cách, không chỉ lưu một pointer vào buffer sẽ được release ngay sau callback.

### Không nhân đôi message vô điều kiện

Khi muốn phát cùng `ByteBuf` tới **hai nhánh nhận** (ví dụ audit bất đồng bộ và handler nghiệp vụ), cần tăng reference hoặc copy riêng cho từng bên sở hữu dữ liệu. `ByteBuf` có reader/writer index và thường không an toàn cho hai thread cùng đọc/ghi mutable state một cách không phối hợp. Dùng immutable DTO/copy có thể đơn giản hơn, nhất là với payload nhỏ.

## 7. Ví dụ hoàn chỉnh: forward → transform → consume trong một EmbeddedChannel

Ví dụ Netty 4.x sau gồm một pipeline TCP theo dòng nhưng chạy hoàn toàn trong bộ nhớ bằng `EmbeddedChannel`:

1. `LineBasedFrameDecoder` kết thúc một dòng TCP.
2. `StringDecoder` biến frame thành UTF-8 `String`.
3. `AuditHandler` **forward** nguyên `String` và tăng counter.
4. `CommandParser` **transform** `String` thành `Command`; với `DROP` nó **consume** (không tạo output).
5. `CommandHandler` **consume** `Command` và phát outbound `String` qua `StringEncoder`.
6. Bài test lấy ra `ByteBuf` outbound, kiểm tra giá trị và `release()` nó.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class HandlerDecisionExample {

    // Command là value object không reference-counted.
    static final class Command {
        final String kind;
        final String data;

        Command(String kind, String data) {
            this.kind = kind;
            this.data = data;
        }
    }

    // FORWARD: quan sát nhưng không chiếm quyền xử lý String.
    static final class AuditHandler
            extends ChannelInboundHandlerAdapter {
        private final AtomicInteger observed;

        AuditHandler(AtomicInteger observed) {
            this.observed = observed;
        }

        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            observed.incrementAndGet();
            ctx.fireChannelRead(msg);
        }
    }

    // TRANSFORM: String -> Command, hoặc CONSUME nếu DROP.
    static final class CommandParser
            extends MessageToMessageDecoder<String> {
        @Override
        protected void decode(
                ChannelHandlerContext ctx,
                String text,
                List<Object> out) {

            if ("DROP".equals(text)) {
                return; // Không chuyển tiếp gì.
            }
            if ("PING".equals(text)) {
                out.add(new Command("PING", ""));
            } else if (text.startsWith("ECHO ")) {
                out.add(new Command("ECHO", text.substring(5)));
            } else {
                out.add(new Command("INVALID", ""));
            }
        }
    }

    // CONSUME: Command không đi thêm tới TAIL.
    static final class CommandHandler
            extends SimpleChannelInboundHandler<Command> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, Command command) {
            String response;
            switch (command.kind) {
                case "PING":
                    response = "PONG\n";
                    break;
                case "ECHO":
                    response = "ECHO:" + command.data + "\n";
                    break;
                default:
                    response = "ERROR\n";
                    break;
            }
            ctx.writeAndFlush(response);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    static void install(
            ChannelPipeline pipeline, AtomicInteger observed) {
        pipeline.addLast("frame", new LineBasedFrameDecoder(1024));
        pipeline.addLast("decode",
            new StringDecoder(StandardCharsets.UTF_8));
        pipeline.addLast("encode",
            new StringEncoder(StandardCharsets.UTF_8));
        pipeline.addLast("audit", new AuditHandler(observed));
        pipeline.addLast("parse", new CommandParser());
        pipeline.addLast("business", new CommandHandler());
    }

    static void assertResponse(EmbeddedChannel channel, String expected) {
        ByteBuf buf = channel.readOutbound();
        if (buf == null) {
            throw new AssertionError("Missing response: " + expected);
        }
        try {
            String actual = buf.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected=" + expected + ", actual=" + actual);
            }
        } finally {
            buf.release(); // Test sở hữu ByteBuf sau readOutbound().
        }
    }

    public static void main(String[] args) {
        AtomicInteger observed = new AtomicInteger();
        EmbeddedChannel channel = new EmbeddedChannel();
        install(channel.pipeline(), observed);

        try {
            // Chưa có newline => frame decoder chưa phát message.
            channel.writeInbound(Unpooled.copiedBuffer(
                "PI", StandardCharsets.UTF_8));

            if (channel.readOutbound() != null) {
                throw new AssertionError("Response before complete frame");
            }

            // Một frame bị chia và nhiều frame gộp trong lần nhận sau.
            channel.writeInbound(Unpooled.copiedBuffer(
                "NG\nECHO hello\nDROP\nBOGUS\n",
                StandardCharsets.UTF_8));

            assertResponse(channel, "PONG\n");
            assertResponse(channel, "ECHO:hello\n");
            assertResponse(channel, "ERROR\n");

            if (channel.readOutbound() != null) {
                throw new AssertionError("DROP must produce no response");
            }
            if (observed.get() != 4) {
                throw new AssertionError(
                    "Audit should see four complete text messages");
            }

            System.out.println("PASS: forward / transform / consume");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Vì sao test cần ba phản hồi, không phải bốn?

Các dòng hoàn chỉnh đi qua audit là:

| Input sau decoder | Quyết định của parser | Business handler | Outbound |
| --- | --- | --- | --- |
| `PING` | Transform thành `Command(PING)` | Consume | `PONG\n` |
| `ECHO hello` | Transform thành `Command(ECHO, hello)` | Consume | `ECHO:hello\n` |
| `DROP` | Consume, không đưa gì vào `out` | Không nhận message | Không có |
| `BOGUS` | Transform thành `Command(INVALID)` | Consume | `ERROR\n` |

Như vậy audit quan sát **4 message hoàn chỉnh**, business nhận **3 Command**, và outbound có **3 response**. Việc client gửi `"PI"` trước `"NG\n"` giúp kiểm tra framing không phát một request chưa hoàn thành.

**Giới hạn:** `EmbeddedChannel` không mở socket và không mô phỏng đầy đủ scheduling của I/O `EventLoop`, TCP kernel, TLS handshake, concurrent client hoặc áp lực gửi thực tế. Để xác nhận toàn hệ thống còn cần integration test bằng socket thật.

### Đưa cùng pipeline vào TCP server

Trong một server Netty thông thường, có thể dùng cùng hàm cài pipeline trong `ChannelInitializer`:

~~~java
.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        // Mỗi kết nối có pipeline và handler instance riêng.
        HandlerDecisionExample.install(
            ch.pipeline(), new AtomicInteger());
    }
});
~~~

Đoạn trên được đặt trong cấu hình `ServerBootstrap`; cần import `ChannelInitializer`, `SocketChannel` và `AtomicInteger`. Trong production, metric thường được thu tập trung bằng thư viện đo đạc thay vì tự tạo counter không ai đọc. Không dùng `StringDecoder` trực tiếp trên TCP byte stream mà thiếu frame decoder theo đúng giao thức.

## 8. Khác biệt giữa quyết định inbound và outbound

Ba quyết định cũng có ý nghĩa khi xử lý outbound, nhưng API khác nhau.

Inbound:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);     // Forward inbound.
}
~~~

Outbound qua `ChannelOutboundHandlerAdapter`:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg,
        ChannelPromise promise) throws Exception {
    ctx.write(msg, promise);      // Forward outbound với cùng promise.
}
~~~

Với outbound, message đi về phía HEAD để tới transport. Khi forward một thao tác ghi, phải **chuyển tiếp đúng `ChannelPromise`** hoặc hoàn tất promise hợp lệ nếu chủ động chặn/từ chối thao tác ghi. Nếu âm thầm bỏ cả message lẫn promise, caller có thể phải chờ một future không bao giờ hoàn tất.

### Tiêu thụ hoặc từ chối outbound

Ví dụ chặn loại outbound không hợp lệ:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg,
        ChannelPromise promise) {
    if (!isAllowedOutbound(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalArgumentException("Outbound message rejected"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`isAllowedOutbound()` là logic ứng dụng và `ReferenceCountUtil` cần import phù hợp. Đây là ví dụ về việc **không phát một outbound write** và báo thất bại rõ ràng. Không dùng `promise.setSuccess()` để giả báo đã gửi một message bị drop nếu hợp đồng của caller cần biết thao tác bị từ chối.

### Thay thế outbound

Netty có `MessageToMessageEncoder<I>` để chuyển DTO/`String` sang outbound `ByteBuf`. Nếu tự viết `ChannelOutboundHandlerAdapter.write()` và thay `msg` bằng object mới, cần giải phóng message cũ theo ownership và chuyển **message mới cùng promise** xuống handler kế tiếp.

Ví dụ, `StringEncoder` chuyển outbound `String` thành `ByteBuf` trước khi transport ghi. Nếu `CommandHandler` gọi `ctx.writeAndFlush(String)`, encoder phải nằm **về phía HEAD** so với context của business handler. Với `channel.writeAndFlush(String)`, outbound bắt đầu từ TAIL và có thể đi qua các encoder ở trước đó.

**Flush khác write:** `write()` đưa message vào luồng ghi của Netty, `flush()` yêu cầu đẩy các dữ liệu đã write đang chờ. `writeAndFlush()` kết hợp hai thao tác; future ghi thành công không phải bằng chứng peer đã xử lý nghiệp vụ.

## 9. Lớp handler ảnh hưởng trực tiếp đến ownership

| Lớp Netty 4.x | Phạm vi | Mặc định đặc biệt cần nhớ |
| --- | --- | --- |
| `ChannelInboundHandlerAdapter` | Xử lý sự kiện inbound tùy ý | Khi override `channelRead` phải tự forward hoặc release message |
| `SimpleChannelInboundHandler<I>` | Nhận các message đúng kiểu `I` | Mặc định auto-release message được chấp nhận sau `channelRead0` |
| `MessageToMessageDecoder<I>` | Biến input I thành 0..n output | Chuyển các phần tử `out` và thường auto-release input |
| `ByteToMessageDecoder` | Ghép byte từ TCP thành 0..n message | Có cumulation; không tự release inbound `ByteBuf` thủ công ngoài hợp đồng |
| `MessageToMessageEncoder<I>` | Biến outbound I thành message phù hợp | Cần quản lý input/output theo hợp đồng encoder và promise |
| `ChannelOutboundHandlerAdapter` | Chặn/biến đổi các sự kiện outbound | Với `write()` phải forward hoặc kết thúc promise và xử lý ownership |
| `ChannelDuplexHandler` | Vừa inbound, vừa outbound | Phải xét cả hai chiều và từng method override |

### SimpleChannelInboundHandler lọc theo kiểu

`SimpleChannelInboundHandler<I>` chỉ gọi `channelRead0` cho message phù hợp với kiểu mà nó chấp nhận. Với message không khớp, implementation của Netty sẽ chuyển tiếp theo cơ chế của lớp, thay vì buộc bạn cast chúng sang kiểu I. Tuy nhiên, nếu pipeline được tổ chức tốt, mỗi giai đoạn nên nhận đúng kiểu message, tránh tình huống một handler tưởng đang xử lý DTO nhưng thực ra nhận `ByteBuf` không mong đợi và message đi xuống TAIL không ai tiêu thụ.

### MessageToMessageDecoder khác ByteToMessageDecoder

- `MessageToMessageDecoder<ByteBuf>` thường giả định input đã có **đơn vị message** thích hợp, ví dụ một frame do decoder trước tạo.
- `ByteToMessageDecoder` được thiết kế cho byte stream TCP, có khả năng tích lũy khi dữ liệu đến thiếu frame; cần cẩn thận khi thay/gỡ nó giữa lúc có byte dở.
- `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` nên được chọn theo framing của protocol.

Không coi mỗi lần `channelRead()` là một request TCP. Khi decode sai ranh giới, handler downstream có thể consume nhầm một phần message và gây lỗi khó truy tìm.

## 10. Chuyển việc sang worker: ai sở hữu message khi callback đã kết thúc?

Với xử lý mạng bất đồng bộ, pipeline thường chạy trên I/O `EventLoop`. Nếu business cần JDBC đồng bộ, HTTP blocking hoặc tính toán CPU nặng, không giữ event loop trong thời gian chờ. Nhưng chuyển việc sang executor khác làm thay đổi **thời điểm sống của message**.

Đoạn mã không an toàn:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    workerPool.execute(() -> process(buf));
    // SimpleChannelInboundHandler auto-release buf khi trả về.
    // Worker có thể chạy sau khi refCnt đã về 0.
}
~~~

Một cách rõ ràng hơn là sao chép dữ liệu sang cấu trúc bất biến nếu payload nhỏ:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    byte[] payload = new byte[buf.readableBytes()];
    buf.getBytes(buf.readerIndex(), payload);

    try {
        workerPool.execute(() -> {
            String result = processBlocking(payload);
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(result + "\n");
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.writeAndFlush("BUSY\n");
    }
}
~~~

Đây là khung code bên trong `SimpleChannelInboundHandler<ByteBuf>`; `workerPool`, `processBlocking` và lỗi khi executor shutdown do ứng dụng định nghĩa. Vì `payload` là một mảng mới, worker không còn phụ thuộc vòng đời `ByteBuf` gốc. Tuy nhiên, nếu worker có thể ghi sửa mảng rồi chia sẻ cùng thread khác, vẫn cần đồng bộ đúng.

Với payload lớn, có thể dùng `buf.retainedDuplicate()` hoặc `buf.retain()` và để worker `release()` trong `finally`, nhưng phải kiểm soát concurrent access và bộ nhớ.

### Offload không tự giải quyết quá tải

Nếu business executor có hàng đợi không giới hạn, hệ thống có thể xử lý inbound rất nhanh rồi giữ hàng nghìn message chưa xử lý. Cần giới hạn:

- Số request in-flight theo connection/toàn server.
- Dung lượng worker queue và chính sách reject/load shedding.
- Kích thước frame và tổng buffer giữ lại.
- Timeout, hủy task và cleanup nếu channel đã đóng.
- Áp lực outbound bằng `Channel.isWritable()` và write-buffer watermarks.

`ChannelConfig.setAutoRead(false)` có thể tạm ngừng việc Netty tự đọc từ transport khi quá tải, nhưng **không hủy** những frame đã decode hoặc tác vụ đã được xếp hàng. Đây là cơ chế hỗ trợ, không thay thế giới hạn in-flight.

## 11. Xử lý lỗi: đừng làm mất message và đừng che lỗi pipeline

Lỗi trong handler có thể xảy ra trước, trong hoặc sau khi quyết định forward/transform/consume. Cách thiết kế phải rõ ràng về ownership kể cả trong đường đi ngoại lệ.

Ví dụ validator gặp exception trước khi forward:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean transferred = false;
    try {
        validate(msg);
        transferred = true; // Sau dòng này ownership được giao downstream.
        ctx.fireChannelRead(msg);
    } finally {
        if (!transferred) {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

Đây là **mẫu minh họa ownership**: `validate(...)` do ứng dụng định nghĩa. Việc đặt `transferred=true` trước `fireChannelRead` thể hiện chuyển quyền tại thời điểm phát sự kiện; nếu downstream tự xử lý và ném lỗi đồng bộ, upstream không được mù quáng release lại message đã được chuyển. Thiết kế thực tế cần xử lý thêm những ngoại lệ phát sinh và chính sách đóng/trả lỗi cho đúng giao thức.

### Ngoại lệ và phản hồi lỗi

- Nếu message sai schema, có thể transform thành `InvalidCommand` để business handler quyết định mã lỗi, hoặc consume và trả lỗi ngay. Tránh làm **cả hai** cùng phản hồi cho một input.
- Nếu frame quá dài hoặc input không thể tin cậy, có thể đóng channel theo protocol và giới hạn tài nguyên, không phải lúc nào cũng cố parse tiếp.
- Nếu lỗi ghi outbound, theo dõi `ChannelFuture` hoặc listener và quyết định đóng/retry phù hợp; không coi ghi thành công là xử lý nghiệp vụ thành công.
- Khi `exceptionCaught(...)` được override, phải quyết định log/chuyển tiếp ngoại lệ/đóng channel; không để đường lỗi gây nghẽn bởi JDBC hay logging đồng bộ nặng.
- Trong TLS pipeline, `SslHandler` phải xử lý ciphertext trước plaintext codec. Không cho decoder nghiệp vụ nhận dữ liệu TLS chưa giải mã.

### Logging và dữ liệu nhạy cảm

Không ghi toàn bộ message, token hay payload nhạy cảm vào log chỉ để chứng minh handler đã forward. Nên đo counter, tên loại message, số byte, lý do reject và kết nối/trace ID có giới hạn; tránh tạo cardinality metric quá lớn.

## 12. TCP và UDP có cùng cách quyết định message không?

Về **vai trò handler**, forward/transform/consume vẫn áp dụng cho cả TCP và UDP. Nhưng đơn vị dữ liệu đầu vào và trách nhiệm framing khác nhau:

| | TCP | UDP |
| --- | --- | --- |
| Đơn vị nhận từ transport | Byte stream, có thể bị chia/gộp | `DatagramPacket` mang một datagram |
| Bước chuẩn bị thường gặp | Frame decoder rồi message decoder | Giải mã nội dung datagram; kiểm tra sender/recipient |
| Quyết định forward | Chuyển một frame/message đã decode | Chuyển datagram hoặc DTO tương ứng |
| Transform | ByteBuf → String/Command | DatagramPacket/content → DTO + metadata peer |
| Consume | Xử lý lệnh hoặc drop frame | Xử lý hoặc drop datagram |
| Ownership | `ByteBuf` có refcount | `DatagramPacket` và content cũng có trách nhiệm reference counting |
| Bảo đảm truyền | TCP đảm bảo thứ tự byte theo kết nối | UDP không tự bảo đảm đến đích/thứ tự |

Với UDP, không làm mất metadata sender khi transform datagram thành DTO nếu handler sau cần gửi phản hồi tới đúng peer. Có thể tạo kiểu `ReceivedCommand(sender, command)` thay vì chỉ giữ `String` nội dung.

Ví dụ handler UDP:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    // Minh họa: đọc và consume một datagram, sau đó reply tới sender.
    ByteBuf data = packet.content();
    String command = data.toString(StandardCharsets.UTF_8);

    if ("PING".equals(command)) {
        ByteBuf reply = Unpooled.copiedBuffer(
            "PONG", StandardCharsets.UTF_8);
        ctx.writeAndFlush(new DatagramPacket(reply, packet.sender()));
    }
    // SimpleChannelInboundHandler<DatagramPacket> mặc định
    // auto-release packet sau callback.
}
~~~

Đây là đoạn code bên trong `SimpleChannelInboundHandler<DatagramPacket>` với import tương ứng. Nếu message bị drop, không thêm một lần `release()` thủ công khi auto-release còn bật. Nếu chuyển `packet` hoặc `packet.content()` cho worker xử lý sau, cần `retain()`/copy đúng vòng đời.

**Không đồng nhất** việc consume một datagram với việc gửi được response. UDP không cung cấp xác nhận hoàn tất nghiệp vụ; cần xác định yêu cầu về retry, timeout, anti-replay và authentication ở tầng ứng dụng khi phù hợp.

## 13. Kiểm thử những quyết định thường bị bỏ sót

`EmbeddedChannel` là lựa chọn tốt để kiểm tra logic pipeline. Tuy nhiên, một test “PING → PONG” duy nhất chưa chứng minh mọi đường đi ownership.

| Ca kiểm thử | Kết quả cần xác nhận |
| --- | --- |
| Input được chia thành nhiều mảnh trước delimiter | Chưa phát command khi chưa đủ frame |
| Hai message đến trong một lần inbound | Có đúng hai message tương ứng downstream |
| Handler audit forward | Message downstream vẫn được xử lý, không nhân đôi |
| Parser transform | Downstream nhận kiểu `Command`, không nhận lại `String` |
| Parser consume DROP | Không có command và không có response |
| Message không hợp lệ | Có một chính sách lỗi duy nhất, không leak |
| Forward `ByteBuf` từ adapter | Downstream có thể đọc, rồi release đúng |
| Forward `ByteBuf` từ SimpleChannelInboundHandler autoRelease | Có retain phù hợp, không use-after-release |
| MessageToMessageDecoder phát retained slice | Slice còn sống sau khi input bị release |
| Worker pool từ chối task | Buffer không leak; gửi BUSY/close theo chính sách |
| Channel đóng khi worker đang chạy | Callback muộn không ghi vào channel chết; tài nguyên được dọn |
| Outbound bị chặn bởi handler | `ChannelPromise` được đánh dấu failed/canceled phù hợp, message được release |
| Pipeline dùng TLS | Decrypt/encrypt đúng thứ tự, không parse ciphertext thành plaintext |

### Dùng leak detector có kiểm soát

Netty có cơ chế phát hiện rò rỉ tài nguyên cho các object có reference counting. Trong môi trường kiểm thử phù hợp, có thể bật mức leak detection phục vụ điều tra, kết hợp kiểm tra refcount và các đường release. Không coi việc **chưa thấy log leak** là bằng chứng mọi đường đi đều đúng; một số lỗi chỉ lộ dưới tải hoặc khi callback bất đồng bộ kết thúc muộn.

### Giới hạn của EmbeddedChannel

`EmbeddedChannel` có thể kiểm tra frame decoder, handler, outbound message và việc release trong bộ nhớ. Nó **không** thay thế integration test socket thật để kiểm chứng điều kiện TCP chia/gộp theo hệ điều hành, TLS handshake với peer, backpressure thực hoặc hiệu năng event loop.

## 14. Những nhầm lẫn dễ làm hỏng pipeline

| Nhầm lẫn | Hậu quả | Cách đúng |
| --- | --- | --- |
| “Không gọi fireChannelRead nghĩa là Netty tự dọn hết message.” | Leak với adapter nhận ByteBuf | Consume phải release nếu đang sở hữu |
| “Forward rồi release là an toàn.” | Downstream có thể đọc buffer đã bị giải phóng | Chuyển ownership đúng một lần; không release cùng reference |
| “SimpleChannelInboundHandler giống Adapter về auto-release.” | Double release hoặc use-after-release | Hiểu autoRelease mặc định của SimpleChannelInboundHandler |
| “Đưa input ByteBuf vào out của decoder không cần retain.” | Decoder release input trước khi downstream dùng | `out.add(buf.retain())` hoặc output retained slice |
| “Mỗi lần channelRead TCP là một message.” | Parser nhận fragment hoặc nhiều frame gộp | Có framing trước decoder ứng dụng |
| “Transform message và replace handler là một.” | Thay sai cấu trúc pipeline | Phân biệt transform data với `pipeline.replace()` |
| “ctx.writeAndFlush cũng là forward inbound.” | Không có command downstream, sai hướng event | Inbound dùng fireChannelRead; outbound dùng write/flush |
| “Có thể bỏ ChannelPromise khi từ chối outbound.” | Caller chờ future hoặc không biết lỗi | Fail promise rõ ràng, release message |
| “MessageToMessageDecoder chỉ có thể trả một output.” | Thiết kế parser bị bó buộc | `out` có thể chứa 0..n output |
| “Worker giữ ByteBuf không cần retain.” | Buffer hết vòng đời sau callback | Copy hoặc retain/release có ownership rõ ràng |
| “Channel.isWritable đo số request nghiệp vụ đang chờ.” | Backpressure không kiểm soát được worker queue | Đo in-flight, queue và outbound watermark riêng |
| “Một handler có thể forward cùng mutable msg qua nhiều thread.” | Race và refcount không cân bằng | Tách data/ownership, tránh chia sẻ mutable buffer |
| “Dùng async nghĩa là handler có thể gọi join().” | Chặn I/O EventLoop | Dùng callback/composition thật, tránh block |
| “Đã decode String thì không cần giới hạn byte inbound.” | Có thể tích lũy frame rất lớn | Đặt frame length limit trước decode |

## 15. Bài tập suy luận

**Tình huống:** Một server TCP Netty có pipeline `LineBasedFrameDecoder → StringDecoder → AuditHandler → CommandParser → CommandHandler`. Client gửi `"PING\nDROP\nECHO hi\n"`, dữ liệu có thể đến dưới dạng một hoặc nhiều mảnh. Parser tạo `Command` cho `PING` và `ECHO`, nhưng bỏ `DROP`.

1. **AuditHandler nên làm gì để các lệnh vẫn tới parser?** Quan sát nhanh rồi gọi `ctx.fireChannelRead(msg)` đúng một lần. Không release `msg` nếu đã chuyển quyền cho downstream.
2. **Khi parser consume DROP, downstream có nhận `Command(DROP)` không?** Không. Parser không thêm phần tử vào `out`.
3. **Nếu parser nhận `String` nhưng trả về `Command`, có cần thay handler trong pipeline không?** Không. Đó là transform message qua `MessageToMessageDecoder`, không phải `pipeline.replace()`.
4. **Handler cuối cần forward Command sau khi đã xử lý không?** Thông thường không. Nó consume command và tạo outbound response; không phát lại inbound command.
5. **Nếu một SimpleChannelInboundHandler<ByteBuf> trực tiếp gọi `ctx.fireChannelRead(buf)`, lỗi gì có thể xảy ra?** Auto-release của handler có thể làm refcount về 0 khi downstream còn cần dùng. Phải retain phù hợp hoặc dùng mô hình ownership khác.
6. **Nếu TCP client gửi PING thành hai lần write, decoder có được gọi ra hai Command không?** Không. Frame decoder ghép đúng tới newline; một frame `PING` mới trở thành một command.
7. **Nếu OutboundHandler chặn write, nó cần làm gì ngoài không gọi ctx.write?** Release message theo ownership và báo thất bại trên `ChannelPromise` hoặc hoàn tất theo hợp đồng xác định, tránh future treo.
8. **Nếu worker nhận một retained ByteBuf và kết nối đóng trước khi xử lý xong, ai giải phóng?** Worker hoặc chủ sở hữu reference đã retain phải release trong cleanup/finally.
9. **Nếu muốn trả lỗi “DROP không được phép”, nên làm ở đâu?** Có thể validator consume và tạo lỗi, hoặc parser tạo `InvalidCommand` để business handler phản hồi. Chọn một hợp đồng nhất quán để tránh hai phản hồi.
10. **Tại sao cần thêm integration test?** Vì `EmbeddedChannel` không đo đầy đủ transport, TLS, socket scheduling hoặc event-loop lag khi nhiều kết nối thực.

### Checklist cho mỗi handler

- [ ] Tôi biết input type của handler là `ByteBuf`, `String`, `DatagramPacket` hay DTO.
- [ ] Với mỗi nhánh điều kiện, message được **forward, transform hoặc consume** rõ ràng.
- [ ] Không forward một message hai lần hoặc vừa forward vừa giải phóng cùng reference.
- [ ] Đã đọc đúng hợp đồng auto-release của loại handler đang dùng.
- [ ] Khi transform ByteBuf thành view, tôi dùng retain/release đúng ownership.
- [ ] Tạo message outbound đúng vị trí encoder và đảm bảo promise được hoàn tất.
- [ ] Có framing TCP, giới hạn kích thước và xử lý schema không hợp lệ.
- [ ] Không làm việc blocking trên I/O EventLoop; handoff sang worker có giới hạn và cleanup.
- [ ] Có test cho nhánh forward, transform, consume, invalid, timeout và closed channel.
- [ ] Với UDP, tôi không làm mất địa chỉ sender/recipient khi biến đổi datagram.

**Ghi nhớ:** một handler Netty tốt không chỉ “nhận được message” mà còn **quyết định số phận của nó**. Forward là chuyển quyền cho handler sau; transform là tạo message phù hợp với tầng kế tiếp; consume là kết thúc xử lý message ở tầng hiện tại. Trong cả ba trường hợp, cần đảm bảo hướng event đúng, ownership/refcount rõ ràng, không chặn `EventLoop` và có kiểm thử những nhánh thường bị bỏ sót.
