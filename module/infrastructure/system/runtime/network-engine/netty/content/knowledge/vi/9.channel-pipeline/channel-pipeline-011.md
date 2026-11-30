# Thiết kế nhánh xử lý lỗi và thứ tự handler bắt lỗi

Trong Netty, việc đặt một `exceptionCaught()` ở đâu trong `ChannelPipeline` quyết định **lỗi nào được quan sát, lỗi nào được chuyển tiếp và lỗi nào được kết thúc tại chỗ**. Một handler bắt lỗi nằm sai vị trí có thể bỏ sót lỗi từ handler phía sau; một handler nuốt lỗi có thể khiến ứng dụng không đóng kết nối hỏng; còn việc chỉ bắt `Exception` mà quên kiểm tra `ChannelFuture` có thể bỏ sót lỗi gửi bất đồng bộ.

Bài thuộc chương **Pipeline** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu là thiết kế **đường đi của lỗi có chủ đích** cho client/server bất đồng bộ: phân biệt lỗi decoder, lỗi giao thức, lỗi nghiệp vụ, lỗi transport/TLS và lỗi ghi; đặt handler theo đúng hướng truyền sự kiện; quản lý `ByteBuf`, không chặn `EventLoop` và kiểm thử nhánh lỗi bằng `EmbeddedChannel`.

## 1. Hai luồng sự kiện của pipeline và nhánh lỗi

`ChannelPipeline` gồm nhiều `ChannelHandler` được sắp xếp theo thứ tự. Với các callback inbound thông thường như `channelRead()`, sự kiện truyền **từ head về tail**. Ngược lại, một thao tác outbound bắt đầu bằng `ctx.writeAndFlush(...)` sẽ đi từ vị trí context gọi **ngược về head** qua những outbound handler thích hợp.

Sự kiện lỗi `exceptionCaught(ctx, cause)` có cơ chế lan truyền **về phía handler đứng sau điểm phát sinh lỗi**, tức về **tail** nếu handler gọi `ctx.fireExceptionCaught(cause)`. Vì vậy không nên tưởng tượng nó hoạt động như một khối `try/catch` bao quanh toàn bộ những handler được khai báo phía sau.

~~~text
                      ChannelPipeline (thứ tự addLast)
HEAD
  |
  v
[FrameDecoder] --> [StringDecoder] --> [StringEncoder] --> [CommandHandler]
                                                              |
                                                lỗi do handler phát sinh
                                                              v
                                                       [ErrorAudit]
                                                              |
                                                   fireExceptionCaught
                                                              v
                                                     [ErrorResponder]
                                                              |
                                                 xử lý hoặc close Channel
                                                              |
                                                             TAIL

Inbound dữ liệu:      HEAD ----------------------------------------> TAIL
Exception event:      điểm xuất hiện ------------------------------> TAIL
Outbound từ responder:                    <---------------------- HEAD
~~~

Sơ đồ cần được đọc theo ba nguyên tắc:

1. **Điểm xuất hiện lỗi matters.** Nếu `FrameDecoder` ném lỗi, sự kiện lỗi xuất phát tại vị trí decoder và có thể đi qua các handler phía sau. Nếu `CommandHandler` ném lỗi, một error handler nằm **trước** `CommandHandler` thường **không** tự động thấy lỗi ấy.
2. **Handler có thể dừng chuỗi lỗi.** Khi `exceptionCaught(...)` xử lý lỗi và **không gọi `ctx.fireExceptionCaught(cause)`**, những handler phía sau sẽ không nhận cùng sự kiện lỗi đó.
3. **Outbound là luồng khác.** `writeAndFlush()` tạo một `ChannelFuture`; lỗi hoàn tất thao tác ghi không phải lúc nào cũng được chuyển thành một lời gọi `exceptionCaught()`. Ứng dụng phải theo dõi future hoặc promise.

Một số lỗi được bắt ở handler hiện tại và gọi `exceptionCaught` của chính handler đó trước khi có thể được chuyển tiếp. Tránh lệ thuộc vào việc “mọi lỗi chắc chắn bắt đầu từ đầu pipeline”; hãy thiết kế theo **vị trí gây lỗi và đường chuyển tiếp thực tế**.

### `ctx.fireExceptionCaught` khác `pipeline.fireExceptionCaught`

- `ctx.fireExceptionCaught(cause)`: chuyển sự kiện lỗi tới **handler phù hợp kế tiếp phía sau context hiện tại**. Dùng trong handler khi cần chuyển quyền xử lý cho lớp lỗi phía sau.
- `ctx.pipeline().fireExceptionCaught(cause)`: khởi phát truyền sự kiện từ **đầu pipeline**. Không dùng nó thay thế tùy tiện cho `ctx.fireExceptionCaught` vì có thể khiến các handler phía trước nhận sự kiện lặp lại hoặc làm quy tắc xử lý không nhất quán.
- **Không forward** sau khi đã xử lý trọn vẹn và có chủ đích: ví dụ đã trả mã lỗi giao thức cho client. Nếu vừa trả lỗi vừa forward, handler cuối có thể lại trả lỗi lần hai hoặc đóng channel quá sớm.

**Quy tắc thực hành:** mỗi handler bắt lỗi phải có hợp đồng rõ ràng: *quan sát rồi chuyển tiếp*, *dịch thành phản hồi rồi kết thúc*, hoặc *đóng channel và kết thúc*. Không dùng `exceptionCaught` như chỗ ghi log tùy tiện mà không quyết định ai sở hữu lỗi sau đó.

## 2. Thiết kế thứ tự handler để lỗi đến đúng nơi

Một pipeline TCP theo dòng minh họa:

~~~text
HEAD
  |
  +-- [LineBasedFrameDecoder]  # Lỗi khung quá dài
  |
  +-- [StringDecoder]          # Chuyển ByteBuf thành String
  |
  +-- [StringEncoder]          # Mã hóa outbound String
  |
  +-- [CommandHandler]         # Có thể ném lỗi giao thức
  |
  +-- [ErrorAuditHandler]      # Đếm/đánh dấu lỗi, luôn forward
  |
  +-- [ErrorReplyHandler]      # Phân loại; trả lỗi hoặc đóng
  |
TAIL
~~~

**Vì sao `ErrorAuditHandler` và `ErrorReplyHandler` đặt sau `CommandHandler`?** Lỗi được phát ra từ decoder hay business handler có thể truyền về tail qua các `exceptionCaught` mặc định hoặc đã được lập trình để forward. Đặt audit handler ở trước command handler sẽ **không** biến nó thành trình bao `try/catch` cho command handler.

**Vì sao `StringEncoder` đứng trước `ErrorReplyHandler`?** Khi error responder gọi `ctx.writeAndFlush("ERR:...\n")`, outbound event đi ngược từ context của responder, gặp `StringEncoder` trước khi tới transport. Nếu encoder được đặt **sau** responder, lời gọi qua `ctx` có thể bỏ qua encoder và gây lỗi kiểu message khi ghi xuống socket.

**Vì sao error responder không cần là handler đầu tiên?** Nó cần nhận được sự kiện đã được forward từ các bước phát sinh lỗi. Một handler lỗi “cuối pipeline” thường là lưới an toàn (fallback), còn lỗi đặc thù có thể được xử lý ngay tại lớp giao thức khi có đủ ngữ cảnh.

### Khi nào nên đặt nhiều error handler?

Không có số lượng handler bắt lỗi cố định. Hãy tách theo **trách nhiệm**:

| Vị trí/loại handler | Trách nhiệm khuyến nghị | Có forward? |
| --- | --- | --- |
| Decoder hoặc handler nhận byte | Phát lỗi framing/codec; cleanup buffer theo hợp đồng | Thường để lỗi truyền tiếp nếu không tự xử lý |
| Auth/validation handler | Nhận diện lỗi của bước xác thực/kiểm tra và có thể trả lỗi chuyên biệt | Không forward nếu đã xử lý; nếu không, forward |
| Business handler | Ném kiểu lỗi nghiệp vụ có chủ đích; không che lỗi lập trình | Có thể để Netty chuyển sự kiện tới chuỗi xử lý lỗi |
| Error audit/metrics | Đếm, phân loại sơ bộ, thêm ngữ cảnh an toàn | **Có**, gọi `ctx.fireExceptionCaught` |
| Error responder/fallback | Ánh xạ lỗi thành protocol response/close | **Không**, nếu đã quyết định kết thúc |
| Tail mặc định | Quan sát lỗi không có handler nhận phù hợp | Không nên coi là chính sách xử lý production |

Một handler đặt sau decoder nhưng **trước** business handler có thể nhận lỗi decoder; nó không chắc nhận được lỗi phát sinh ở business handler. Nếu cần vừa đo mọi lỗi vừa giữ chính sách thống nhất, đặt audit và responder **sau tất cả các bước có thể phát sinh lỗi**, hoặc bố trí nhiều tầng audit thật sự có chủ đích, tránh đếm trùng.

## 3. Phân loại lỗi trước khi quyết định hành động

Không phải lỗi nào cũng xứng đáng cùng một response hoặc cùng một hành động đóng kết nối.

| Nhóm lỗi | Nguồn phổ biến | Cách xử lý thường phù hợp |
| --- | --- | --- |
| Frame quá lớn | `TooLongFrameException` từ frame decoder | Ghi metric, trả mã lỗi ngắn nếu còn ghi được, rồi đóng để hạn chế lạm dụng |
| Frame sai cấu trúc | `DecoderException` / `CorruptedFrameException` | Từ chối, đóng nếu parser không thể xác định ranh giới phục hồi |
| Lệnh không được hỗ trợ | Exception ứng dụng có kiểu rõ ràng | Trả `ERR:UNKNOWN_COMMAND`, có thể giữ connection nếu trạng thái vẫn hợp lệ |
| Chưa xác thực / không có quyền | Handler auth/authorization | Ánh xạ lỗi theo protocol, không lộ chi tiết bảo mật; đóng theo chính sách |
| Lỗi nghiệp vụ có thể phục hồi | Validation, quota, conflict | Trả mã lỗi ứng dụng có định nghĩa, theo dõi số lần vi phạm |
| Lỗi lập trình hoặc phụ thuộc nội bộ | `NullPointerException`, DB/logic failure | Log có kiểm soát, tránh lộ stack trace; thường đóng hoặc chuyển sang trạng thái an toàn |
| Lỗi TCP I/O | `IOException`, mất kết nối, RST | Cleanup và quan sát; không kỳ vọng còn gửi được response |
| Lỗi ghi outbound | `ChannelFuture` thất bại | Listener kiểm tra nguyên nhân, cleanup/close hoặc retry theo thiết kế |
| TLS handshake thất bại | `SslHandler`, handshake future, event TLS | Đóng kết nối, quan sát an toàn; thường không gửi plaintext response |
| Idle timeout | `IdleStateEvent` hoặc timeout handler khác | Quyết định heartbeat/close; idle event **không phải** exception mặc định |

**Tách hai câu hỏi:** *Lỗi có thể phục hồi trong cùng connection không?* và *Có nên trả phản hồi hay chỉ đóng?* Lỗi protocol làm mất đồng bộ framing thường cần đóng. Một command không được hỗ trợ nhưng đã được tách thành frame hợp lệ có thể trả lỗi rồi tiếp tục nhận lệnh khác. Các chính sách này do ứng dụng xác định, Netty không tự hiểu wire protocol.

Không gửi nguyên văn `cause.getMessage()`, class name, stack trace, đường dẫn file, token hoặc SQL error cho client. Mỗi loại lỗi công khai cần một mã phản hồi được kiểm soát; chẩn đoán chi tiết chỉ nên đến hệ thống log/metric có quyền truy cập phù hợp.

## 4. Ví dụ server Netty: quan sát lỗi → phản hồi → đóng khi cần

Ví dụ Netty 4.x dưới đây dùng giao thức TCP đơn giản: một lệnh UTF-8 trên mỗi dòng, kết thúc bằng `\n`; giới hạn độ dài một dòng, rồi trả về `PONG\n` nếu nhận `PING`. Lệnh khác tạo lỗi nghiệp vụ `UnsupportedCommandException` để nhánh lỗi trả `ERR:UNKNOWN_COMMAND\n` nhưng **không đóng** kết nối. Frame quá dài tạo `TooLongFrameException` và server trả `ERR:FRAME_TOO_LONG\n` rồi **đóng**.

### 4.1. Cấu hình pipeline và chính sách lỗi

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

public final class ErrorFlowServer {
    private static final int MAX_LINE_BYTES = 128;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        LongAdder errorsObserved = new LongAdder();

        try {
            Channel listening = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            installPipeline(
                                    ch.pipeline(), errorsObserved, MAX_LINE_BYTES);
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Chỉ chờ trên main thread.
                    .channel();

            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // package-private để có thể cấu hình EmbeddedChannel khi test.
    static void installPipeline(ChannelPipeline pipeline,
            LongAdder errorsObserved, int maxLineBytes) {

        pipeline.addLast("framing",
                new LineBasedFrameDecoder(
                        maxLineBytes, true, true)); // strip delimiter, fail fast
        pipeline.addLast("textDecoder",
                new StringDecoder(StandardCharsets.UTF_8));
        pipeline.addLast("textEncoder",
                new StringEncoder(StandardCharsets.UTF_8));

        pipeline.addLast("command", new CommandHandler());
        pipeline.addLast("auditError",
                new ErrorAuditHandler(errorsObserved));
        pipeline.addLast("replyError", new ErrorReplyHandler());
    }

    static final class UnsupportedCommandException
            extends RuntimeException {
        UnsupportedCommandException() {
            super("unsupported command");
        }
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            if (!"PING".equals(command)) {
                // Protocol lỗi nhưng frame đã hoàn chỉnh và đọc an toàn.
                throw new UnsupportedCommandException();
            }

            // Thành công của write future không phải ACK nghiệp vụ từ peer.
            ctx.writeAndFlush("PONG\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }

    static final class ErrorAuditHandler
            extends ChannelInboundHandlerAdapter {
        private final LongAdder errorCounter;

        ErrorAuditHandler(LongAdder errorCounter) {
            this.errorCounter = errorCounter;
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Không log dữ liệu đầu vào/secret trực tiếp trên EventLoop.
            errorCounter.increment();

            // Chỉ quan sát; dành quyền quyết định phản hồi cho handler sau.
            ctx.fireExceptionCaught(cause);
        }
    }

    static final class ErrorReplyHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {

            if (cause instanceof UnsupportedCommandException) {
                ctx.writeAndFlush("ERR:UNKNOWN_COMMAND\n")
                        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return; // Đã xử lý; không forward lần hai.
            }

            if (causedBy(cause, TooLongFrameException.class)) {
                // Frame vượt giới hạn: không tiếp tục tin tưởng luồng input.
                ctx.writeAndFlush("ERR:FRAME_TOO_LONG\n")
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            // Lỗi I/O, lỗi không nhận diện hoặc bug không có contract
            // response công khai: đóng mà không lộ cause ra mạng.
            ctx.close();
        }

        static boolean causedBy(Throwable error,
                Class<? extends Throwable> expectedType) {
            Throwable current = error;
            for (int i = 0; current != null && i < 16; i++) {
                if (expectedType.isInstance(current)) {
                    return true;
                }
                current = current.getCause();
            }
            return false;
        }
    }
}
~~~

**Những quyết định của ví dụ:**

- `LineBasedFrameDecoder` tách message theo `\n` và giới hạn độ dài. `failFast=true` báo lỗi ngay khi thấy frame dài quá giới hạn; client có thể còn dữ liệu của frame lỗi trong đường truyền, vì vậy chính sách demo là đóng sau phản hồi ngắn.
- `StringDecoder` biến `ByteBuf` hoàn chỉnh thành `String`. Mẫu chỉ tập trung vào độ dài và cú pháp command; `StringDecoder` không tự bảo đảm từ chối mọi chuỗi byte UTF-8 không hợp lệ (Java decoder có thể dùng ký tự thay thế). Giao thức yêu cầu UTF-8 nghiêm ngặt phải thêm kiểm tra encoding thích hợp.
- `CommandHandler` là handler nghiệp vụ; nếu lệnh không hợp lệ, nó **ném một exception có kiểu riêng**. Nó không biết cách ghi log/lỗi transport và không tự trả thông điệp bí mật.
- `ErrorAuditHandler` đếm lỗi và **forward** về handler sau. `LongAdder` được dùng để chia sẻ số đếm giữa nhiều worker `EventLoop` mà không cần khóa đơn giản quanh phép tăng.
- `ErrorReplyHandler` áp dụng **chính sách duy nhất** cho những lỗi đã được forward tới nó. Nó kết thúc nhánh lỗi sau khi phản hồi hoặc đóng, tránh trả lỗi hai lần.
- `StringEncoder` đặt trước `CommandHandler` và `ErrorReplyHandler` nên cả response thành công lẫn lỗi đều được mã hóa đúng khi gọi `ctx.writeAndFlush(String)`.
- Tất cả lời gọi ghi đều bất đồng bộ. Listener `CLOSE_ON_FAILURE` hoặc `CLOSE` xử lý lỗi hoàn tất/đóng mà không phải `sync()` trong `EventLoop`.

Vì đây là ví dụ tập trung nhánh lỗi, nó chưa thực hiện authentication, TLS, giới hạn request in-flight hoặc trả lời có request ID. Production cần bổ sung chúng nếu giao thức và mô hình rủi ro yêu cầu.

### 4.2. Diễn biến của ba request

| Dữ liệu client gửi | Nơi phát sinh | Nhánh xử lý | Kết quả |
| --- | --- | --- | --- |
| `PING\n` | `CommandHandler` thành công | `writeAndFlush("PONG\n")` | `PONG\n`; connection tiếp tục hoạt động |
| `NOPE\n` | `CommandHandler` ném `UnsupportedCommandException` | Audit đếm → responder ghi lỗi | `ERR:UNKNOWN_COMMAND\n`; connection có thể tiếp tục |
| Chuỗi dài hơn giới hạn decoder | `LineBasedFrameDecoder` phát lỗi | Lỗi đi qua các handler cho tới audit/responder | `ERR:FRAME_TOO_LONG\n` rồi đóng |

Lưu ý bảng nói về **logic pipeline**. Tình trạng mạng thực tế có thể khiến write thất bại ngay cả khi server đã tạo response. Nếu `ChannelFuture` ghi lỗi hoặc đóng, không nên tuyên bố phía client chắc chắn nhận được nội dung.

## 5. Kiểm thử đường đi lỗi bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra thứ tự handler và kết quả ghi mà không phải mở socket hoặc phụ thuộc vào lịch trình `Selector` thật. Đặt cùng pipeline của server và đưa vào dữ liệu được chia thành nhiều mảnh để chắc chắn decoder vẫn tách đúng frame.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

import static org.junit.jupiter.api.Assertions.*;

class ErrorFlowServerTest {

    @Test
    void lenhHopLeVaSaiDeuQuaDuongOutboundDung() {
        LongAdder observedErrors = new LongAdder();
        EmbeddedChannel channel = new EmbeddedChannel();
        ErrorFlowServer.installPipeline(
                channel.pipeline(), observedErrors, 128);

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(channel.readOutbound()); // Chưa có delimiter.

            channel.writeInbound(Unpooled.copiedBuffer(
                    "NG\nBAD\n", StandardCharsets.UTF_8));

            assertEquals("PONG\n", takeString(channel));
            assertEquals("ERR:UNKNOWN_COMMAND\n", takeString(channel));
            assertNull(channel.readOutbound());
            assertEquals(1L, observedErrors.sum());
            assertTrue(channel.isOpen()); // Lỗi command có thể phục hồi.
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void frameQuaDaiDuocGhiNhanRoiDong() {
        LongAdder observedErrors = new LongAdder();
        EmbeddedChannel channel = new EmbeddedChannel();
        ErrorFlowServer.installPipeline(
                channel.pipeline(), observedErrors, 8);

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                    "123456789\n", StandardCharsets.UTF_8));
            channel.runPendingTasks();

            assertEquals("ERR:FRAME_TOO_LONG\n", takeString(channel));
            assertTrue(observedErrors.sum() >= 1L);
            assertFalse(channel.isOpen());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static String takeString(EmbeddedChannel channel) {
        ByteBuf out = channel.readOutbound();
        assertNotNull(out);
        try {
            return out.toString(StandardCharsets.UTF_8);
        } finally {
            out.release(); // readOutbound trao ownership cho test.
        }
    }
}
~~~

Test xác nhận một decoder bị phân mảnh **chưa** phát business event cho tới khi đủ `\n`; handler nghiệp vụ trả response đúng; exception có chủ đích đi qua audit rồi đến responder; frame quá dài dẫn tới nhánh đóng. Test cũng giữ `ByteBuf` ownership rõ ràng: mỗi outbound `ByteBuf` lấy từ `readOutbound()` được giải phóng sau khi kiểm tra.

**Giới hạn:** `EmbeddedChannel` không kiểm chứng TCP thật, bind/connect, TLS handshake hay timeout của hệ điều hành. Thêm integration tests để kiểm tra peer đóng bất ngờ, read/write failure, TLS lỗi và các client kết nối đồng thời. Thêm test cho việc một error handler **không forward** để xác nhận handler phía sau sẽ không nhận cùng lỗi, và test khi encoder/transport trả promise thất bại.

## 6. Exception propagation không thay thế kiểm tra lỗi ghi bất đồng bộ

Một lỗi thường gặp là chỉ override `exceptionCaught` rồi mặc định rằng mọi vấn đề I/O sẽ đến đó. Trong Netty, `writeAndFlush(...)` trả về `ChannelFuture`, cho phép quan sát thao tác ghi hoàn tất **thành công hoặc thất bại**; không được cho rằng thất bại của mọi future đều tự động tạo một inbound `exceptionCaught`.

Ví dụ listener cần có cho thông điệp quan trọng:

~~~java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        // Có thể ghi metric/log bất đồng bộ; không log secret.
        recordSendError(ctx.channel(), future.cause());
        ctx.close();
    }
});
~~~

`response` là message đã được mã hóa phù hợp với pipeline; `recordSendError` là hàm quan sát do ứng dụng tự triển khai. Thông thường listener của `ChannelFuture` được gọi trong context điều phối của Netty, nên **không** chạy công việc chặn hoặc xử lý CPU nặng ngay trong listener. Muốn giao lại sự kiện cho error responder, bạn có thể chủ động phát `ctx.fireExceptionCaught(future.cause())`, nhưng phải chọn cẩn thận để tránh xử lý hai lần và không lặp lại thao tác ghi đã thất bại.

Khi một outbound handler cần phản hồi lỗi của chính thao tác `write`, nó có thể hoàn tất `ChannelPromise` với trạng thái thất bại; caller vẫn phải theo dõi `ChannelFuture`. Không nên “nuốt” lời gọi `write` rồi quên complete/fail promise vì sẽ khiến caller đợi vô hạn.

**Một lỗi khác:** gửi phản hồi lỗi rồi gọi `ctx.close()` ngay lập tức, trước khi thao tác flush hoàn thành. Với lỗi cho phép gửi response, dùng `ctx.writeAndFlush(message).addListener(ChannelFutureListener.CLOSE)` để kết thúc connection **sau khi** ghi đã hoàn tất ở phạm vi Netty. Thành công của future vẫn không đảm bảo peer đã xử lý response; nếu cần xác nhận nghiệp vụ phải có ACK ở tầng ứng dụng.

### Lỗi một phần và retry

Giả sử application gửi sự kiện tới nhiều connection thông qua `ChannelGroup`. `ChannelGroupFuture` có thể báo thành công một phần; đó là tập nhiều kết quả ghi, không phải một `exceptionCaught` đơn lẻ. Ứng dụng cần xem kết quả từng recipient, xác định chính sách retry/idempotency và không suy luận “đã giao thành công” chỉ từ lời gọi broadcast.

Đối với request-response, lỗi ghi có thể xảy ra **sau khi** nghiệp vụ đã thực thi. Retry không có request ID hoặc idempotency key có thể làm lặp thao tác nghiệp vụ; mã lỗi pipeline không giải quyết được vấn đề này.

## 7. TLS, idle và các sự kiện không nên giả vờ là exception

Không phải mọi tình huống bất thường trong vòng đời Channel đều đi vào `exceptionCaught`. Netty còn có `userEventTriggered`, `channelInactive` và các future chuyên biệt.

| Tín hiệu | Thường phát ở đâu? | Cách phản ứng |
| --- | --- | --- |
| `SslHandshakeCompletionEvent` | `SslHandler`, theo `userEventTriggered` | Xem thành công/thất bại; chỉ cho phép nghiệp vụ sau xác thực cần thiết |
| `SslHandler.handshakeFuture()` | Kết quả TLS handshake bất đồng bộ | Đăng ký listener, xử lý lỗi/cancel/timeout theo chính sách |
| `IdleStateEvent` | `IdleStateHandler` | Phát heartbeat, ghi metric hoặc đóng theo protocol; không tự là lỗi |
| `channelInactive()` | Transport/Channel đã inactive | Dọn trạng thái phiên và task đang chờ; clean close vẫn đi qua đây |
| `ChannelInputShutdownEvent` | Half-closure khi transport hỗ trợ và được cấu hình | Peer đã kết thúc chiều gửi; có thể vẫn cho phép chiều gửi phản hồi |
| `exceptionCaught()` | Handler/codec/transport phát exception event | Ánh xạ lỗi theo nguyên nhân và độ an toàn của connection |

Ví dụ bắt TLS handshake failure như một **user event**:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

final class TlsHandshakeObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof SslHandshakeCompletionEvent handshake) {
            if (!handshake.isSuccess()) {
                // Không trả plaintext error khi TLS chưa thiết lập.
                ctx.close();
                return;
            }
            // TLS đã sẵn sàng; application auth vẫn là bước riêng.
        }

        ctx.fireUserEventTriggered(event);
    }
}
~~~

Với TLS, pipeline inbound thường là **`SslHandler` → frame decoder → codec → auth → business → error responder**. TLS handshake có thể thất bại trước khi decoder hoạt động; ứng dụng phải xử lý handshake future/event và bảo đảm closing/cleanup idempotent, thay vì đợi một command handler nhận được request.

`IdleStateHandler` phát `IdleStateEvent` khi đạt thời gian rảnh được cấu hình; handler cần quyết định có gửi ping hay đóng. Sự kiện `channelInactive()` xảy ra cả khi peer đóng bình thường, do vậy không nên mặc định mọi disconnect là một `Exception`.

## 8. Tránh mất quyền sở hữu ByteBuf trên nhánh lỗi

Các lỗi decoder và handler có thể xảy ra **sau khi buffer đã được đọc một phần**. Ngoài việc đóng connection đúng lúc, phải tránh memory leak và double-release:

- `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release inbound `ByteBuf` sau `channelRead0()`, kể cả khi callback ném lỗi. Nếu chuyển buffer sang tác vụ async, phải `retain()` hoặc copy trước khi callback kết thúc.
- `ChannelInboundHandlerAdapter` nhận và **tiêu thụ** message `ByteBuf` (không gọi `ctx.fireChannelRead(msg)`) có trách nhiệm `release` khi xong, kể cả khi parsing thất bại.
- Nếu handler chỉ chuyển tiếp `ctx.fireChannelRead(msg)`, ownership chuyển tới handler sau; không đồng thời release cùng message.
- Khi `ctx.writeAndFlush(ByteBuf)` đã nhận ownership, không tự gọi `release()` cho buffer vừa gửi; future listener dùng để theo dõi lỗi hoàn tất.
- `ByteToMessageDecoder` và các codec của Netty quản lý buffer nội bộ theo hợp đồng của chúng. Không cố tự release các buffer mà decoder đã sở hữu hoặc đã giải phóng.

Ví dụ tiêu thụ `ByteBuf` an toàn khi thao tác có thể ném exception:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class ConsumeHeaderHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        try {
            ByteBuf bytes = (ByteBuf) message;
            if (!bytes.isReadable()) {
                throw new IllegalArgumentException("missing message type");
            }
            int kind = bytes.getUnsignedByte(bytes.readerIndex());
            if (kind != 1) {
                throw new IllegalArgumentException("unknown message type");
            }
            // Ví dụ chỉ kiểm tra header rồi tiêu thụ message.
        } finally {
            ReferenceCountUtil.release(message);
        }
    }
}
~~~

Nếu `ConsumeHeaderHandler` phát exception và không tự xử lý, Netty có thể phát exception event qua pipeline. Vì `finally` đã release buffer đầu vào, error responder **không được** giữ/đọc lại message đã hết vòng đời. Nếu cần thông tin về payload phục vụ log/metric, hãy trích xuất **metadata an toàn** trước khi release, không đính kèm nguyên buffer vào exception sống lâu.

## 9. Chính sách lỗi dưới tải: backpressure, quota và chống lạm dụng

Một nhánh lỗi tốt không được trở thành điểm nghẽn mới:

1. **Giới hạn số response lỗi:** client gửi hàng nghìn command vô nghĩa có thể ép server tạo hàng nghìn outbound response. Áp dụng quota/rate limit, ngắt kết nối khi vượt ngưỡng.
2. **Theo dõi `Channel.isWritable()`:** với peer nhận chậm, trả response lỗi liên tục có thể làm pending outbound tăng. `WriteBufferWaterMark` chỉ phát tín hiệu; ứng dụng phải quyết định drop/reject/close.
3. **Không log mỗi lỗi quá chi tiết trong EventLoop:** console, disk hoặc remote logging đồng bộ có thể giữ worker thread, làm chậm các Channel khác.
4. **Không chờ đồng bộ:** tránh `Future.sync()`, `await()`, JDBC blocking hoặc `Thread.sleep()` trong `exceptionCaught`, write listener và các handler khác.
5. **Tách lỗi có thể phục hồi và lỗi phá trạng thái giao thức:** với decoder mất đồng bộ, đóng connection an toàn hơn cố đoán frame tiếp theo.
6. **Giữ cardinality metric hữu hạn:** không dùng nội dung payload hoặc user ID tùy ý làm label metric vì có thể gây bùng nổ series.
7. **Báo trạng thái chính xác:** lỗi TCP/write future không chứng minh client đã nhìn thấy một response lỗi; tránh ghi “error delivered” khi chỉ mới xếp hàng gửi.

Ví dụ khi chọn phản hồi lỗi một lần và đóng:

~~~java
// Gửi thông điệp lỗi có giới hạn và kết thúc.
ctx.writeAndFlush("ERR:BAD_FRAME\n")
        .addListener(ChannelFutureListener.CLOSE);
~~~

Dùng mẫu này khi pipeline trước `ctx` có `StringEncoder` và kết nối còn đủ an toàn để ghi. Nếu transport đã hỏng hoặc TLS chưa thành công, việc gửi response thường không còn ý nghĩa; đóng trực tiếp và dọn tài nguyên.

## 10. Anti-pattern về thứ tự handler và cách khắc phục

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Đặt `ErrorHandler` trước `CommandHandler` rồi kỳ vọng bắt mọi lỗi của command | Exception không tự chạy ngược về các handler trước nguồn lỗi | Đặt fallback sau business hoặc forward lỗi có chủ đích |
| Handler đo lỗi gọi `ctx.fireExceptionCaught` rồi tự trả lỗi | Dễ có hai nơi cùng trả response hoặc đóng connection | Audit chỉ forward; responder cuối quyết định |
| Handler bắt lỗi nuốt mọi exception và không dọn gì | Connection hỏng tiếp tục hoạt động, dữ liệu/phiên rò rỉ | Định nghĩa close/cleanup/response và sở hữu lỗi rõ ràng |
| Responder trả nguyên `cause.toString()` cho client | Lộ class name, đường dẫn, dữ liệu nội bộ hoặc secret | Chỉ trả error code công khai |
| Đặt `StringEncoder` sau error responder | `ctx.writeAndFlush(String)` có thể bỏ qua encoder trên outbound path | Đặt encoder trước vị trí gọi outbound |
| Bắt `TooLongFrameException` rồi vẫn tiếp tục nhận vô hạn | Peer có thể tiếp tục đẩy dữ liệu xấu/giữ tài nguyên | Đặt frame limit, reject và close theo chính sách |
| Dựa hết vào `exceptionCaught` cho lỗi `writeAndFlush` | Lỗi ghi nằm trong `ChannelFuture` và không luôn thành exception event | Kiểm tra success/failure trong listener |
| Gửi response rồi `ctx.close()` lập tức | Có thể cắt đường gửi trước khi flush xử lý hết | Dùng `ChannelFutureListener.CLOSE` |
| Tự `release` buffer mà decoder/Netty đã sở hữu | Double-release hoặc use-after-release | Làm rõ ownership từng pipeline stage |
| Chạy blocking log/DB trong error handler | Giữ EventLoop khiến nhiều connection cùng chậm | Quan sát không chặn, offload có giới hạn |

## 11. Checklist thiết kế và tình huống áp dụng

Giả sử server Netty nhận các bản tin nhị phân có length-prefix và cần kiểm tra quyền trước khi thực hiện lệnh. Hãy thiết kế thứ tự:

~~~text
TCP socket
  → SslHandler (nếu TLS)
  → LengthFieldBasedFrameDecoder (giới hạn frame)
  → MessageDecoder (kiểm tra schema/version)
  → Authentication/Authorization
  → BusinessHandler
  → ErrorMetricsHandler (forward)
  → ProtocolErrorResponder (handle + close/recover)
~~~

Outbound từ `ProtocolErrorResponder` cần đi qua **encoder và `SslHandler`** phù hợp; khi gọi `ctx.writeAndFlush(response)`, các outbound handler cần đặt **trước context responder**. Nếu một bước authentication tự xử lý lỗi rồi không forward, audit cuối sẽ không nhận sự kiện ấy: ứng dụng nên có cơ chế thống kê tại nơi xử lý hoặc quy ước forward thống nhất mà không sinh response trùng.

Trước khi đưa pipeline vào production, kiểm tra:

- Xác định **nguồn phát lỗi** và vị trí handler nào sẽ nhận sự kiện đầu tiên.
- Mỗi handler lỗi có quy tắc **handle hoặc forward** rõ ràng; không xử lý cùng lỗi hai lần.
- Lỗi decoder có **giới hạn kích thước**, thông điệp lỗi an toàn và quy tắc close hợp lý.
- Các response outbound đi qua **encoder/TLS** theo đúng thứ tự.
- Mọi `writeAndFlush` quan trọng có listener hoặc cơ chế theo dõi thất bại.
- Các tín hiệu `channelInactive`, idle, TLS event và half-close được xử lý theo vòng đời tương ứng.
- Không chặn EventLoop trong error callback, listener hoặc bước logging.
- `ByteBuf` được release/retain đúng khi parser lỗi, forward, gửi lại hoặc xử lý bất đồng bộ.
- Có kiểm thử `EmbeddedChannel` cho frame phân mảnh, frame quá dài, command lỗi, lỗi ghi và đóng đúng thời điểm.
- Có integration test riêng cho TCP thật, TLS, peer disconnect, backpressure và shutdown.

### Câu hỏi tự kiểm tra

1. **Nếu `ErrorAuditHandler` đứng trước `BusinessHandler`, nó có tự động bắt mọi exception từ business không?** Không. Exception event thông thường truyền về phía tail từ điểm phát sinh; hãy đặt audit sau business hoặc chủ động chuyển lỗi bằng hợp đồng rõ ràng.
2. **Vì sao `ctx.fireExceptionCaught(cause)` quan trọng với handler chỉ ghi metric?** Để handler quyết định lỗi ở phía sau có cơ hội nhận và xử lý.
3. **Vì sao không luôn trả lỗi rồi tiếp tục connection sau `TooLongFrameException`?** Frame có thể bị tấn công hoặc parser cần loại bỏ phần dữ liệu dở; close theo chính sách giúp không tiếp tục tin tưởng trạng thái chưa rõ.
4. **`ChannelFuture.isSuccess()` có xác nhận peer đã thực thi command không?** Không. Đó là kết quả I/O của Netty; cần response/ACK nghiệp vụ để xác nhận xử lý.
5. **Lỗi TLS handshake có luôn là một command exception?** Không. Có handshake future và `SslHandshakeCompletionEvent`; thường phải đóng mà không gửi plaintext error.
6. **Tại sao `StringEncoder` nên đứng trước `ErrorReplyHandler`?** Vì outbound phát ra từ `ctx` của responder đi ngược về head, cần gặp encoder để biến chuỗi thành byte.
7. **Khi `SimpleChannelInboundHandler<ByteBuf>` ném lỗi, có cần release inbound buffer ở error responder?** Không. Handler nhận đã có hợp đồng auto-release; cố release lại có thể gây lỗi reference count.
8. **Handler nào nên đóng connection nếu đã gửi error frame cuối cùng?** Handler sở hữu chính sách lỗi có thể gắn `ChannelFutureListener.CLOSE` với future ghi, thay vì đóng lập tức.

**Ghi nhớ:** `exceptionCaught` là **một luồng sự kiện có hướng**, không phải vòng `catch` bao quanh mọi handler. Thiết kế nhánh lỗi đúng phải có **thứ tự handler phù hợp, nguyên tắc forward/handle rõ ràng, phân loại lỗi theo giao thức và vòng đời, theo dõi write future, kiểm soát ByteBuf ownership, và hành động close/recover không chặn EventLoop**.
