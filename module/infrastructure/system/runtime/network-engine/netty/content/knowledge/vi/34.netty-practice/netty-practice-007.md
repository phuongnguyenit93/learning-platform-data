# Tái hiện rò rỉ ByteBuf rồi sửa quyền sở hữu

## 1. Mục tiêu bài thực hành

Trong bài này, ta xây dựng một pipeline Netty nhỏ để cố ý làm thất thoát một tham chiếu ByteBuf, quan sát reference count, xác định handler đã làm mất quyền sở hữu ở đâu, rồi sửa bằng quy tắc chuyển giao hoặc giải phóng đúng lúc. Sau đó ta kiểm tra cả trường hợp xử lý đồng bộ, chuyển tiếp qua pipeline và bàn giao công việc sang executor bất đồng bộ.

Kết thúc bài, bạn có thể:

- Giải thích vòng đời của một ByteBuf và ý nghĩa của refCnt.
- Phân biệt lỗi rò rỉ do quên release, lỗi dùng sau khi giải phóng và lỗi giải phóng hai lần.
- Xác định handler nào đang sở hữu message sau mỗi lần gọi fireChannelRead hoặc write.
- Chọn đúng giữa release, retain, retainedSlice, retainedDuplicate và copy.
- Xử lý an toàn ByteBuf khi dùng ChannelInboundHandlerAdapter, SimpleChannelInboundHandler và ByteToMessageDecoder.
- Viết kiểm thử hồi quy bằng EmbeddedChannel để bắt lỗi ownership một cách xác định.
- Dùng ResourceLeakDetector và các dấu vết touch để điều tra rò rỉ trong môi trường phát triển.

Các ví dụ giả định Java 17 trở lên, Netty 4.1 và JUnit 5. Tên API có thể khác đôi chút giữa các bản Netty; hãy đối chiếu với phiên bản đang dùng trong dự án.

## 2. Bối cảnh: một handler nhận dữ liệu rồi đưa vào hàng đợi

Giả sử server nhận một frame nhị phân. Handler cần ghi nhận vài byte đầu, sau đó chuyển dữ liệu sang một tác vụ nền để phân tích hoặc lưu trữ. Nếu handler giữ ByteBuf sau khi phương thức xử lý kết thúc, ta phải quyết định rõ ai sẽ chịu trách nhiệm giải phóng bộ nhớ.

Một lỗi phổ biến trông rất vô hại:

~~~java
public final class CaptureHandler extends ChannelInboundHandlerAdapter {
    private ByteBuf lastMessage;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            lastMessage = (ByteBuf) msg;
            return;
        }

        ctx.fireChannelRead(msg);
    }
}
~~~

Handler đã lấy message khỏi pipeline nhưng không chuyển nó sang handler tiếp theo và cũng không release. Message vẫn có refCnt bằng 1, nên vùng nhớ không được thu hồi. Nếu mỗi kết nối hoặc mỗi request đều giữ thêm một buffer như vậy, lượng bộ nhớ native có thể tăng dần dù heap Java nhìn vẫn khá ổn.

Một lỗi khác có vẻ giống nhưng thực chất khác: handler đưa ByteBuf vào executor, trả về ngay, rồi pipeline giải phóng buffer trước khi tác vụ nền đọc xong. Trường hợp đó là dùng sau khi giải phóng hoặc truy cập vào vùng nhớ đã được tái sử dụng. Ta sẽ tái hiện và sửa riêng hai tình huống này.

## 3. Mô hình vòng đời và reference count

ByteBuf là một abstraction cho vùng dữ liệu byte. Với buffer có reference counting, Netty theo dõi số tham chiếu còn sống thông qua refCnt.

~~~java
ByteBuf buffer = Unpooled.buffer();

assert buffer.refCnt() == 1;

buffer.retain();
assert buffer.refCnt() == 2;

buffer.release();
assert buffer.refCnt() == 1;

boolean deallocated = buffer.release();
assert deallocated;
assert buffer.refCnt() == 0;
~~~

Các điểm cần nhớ:

1. Một buffer mới thường bắt đầu với refCnt bằng 1.
2. retain tăng số tham chiếu. Mỗi lần retain thành công phải có một lần release tương ứng.
3. release giảm số tham chiếu. Khi refCnt về 0, buffer được giải phóng hoặc được trả về allocator để tái sử dụng.
4. Sau khi refCnt bằng 0, không được đọc, ghi, slice hay truyền buffer đó đi nơi khác.
5. release trả về true khi lần gọi đó làm buffer được giải phóng; giá trị false có nghĩa là vẫn còn tham chiếu.

Với pooled allocator, giải phóng không nhất thiết trả bộ nhớ trực tiếp cho hệ điều hành. Bộ nhớ có thể được giữ trong pool để cấp phát lại. Vì vậy, số liệu direct memory của tiến trình không luôn giảm ngay sau khi refCnt về 0. Điều cần bảo đảm trước tiên là không còn tham chiếu logic nào bị bỏ quên.

Có thể hình dung ownership như sau:

~~~mermaid
flowchart TD
    A["Buffer được tạo hoặc nhận"] --> B["Một bên đang sở hữu"]
    B --> C{"Handler làm gì?"}
    C -->|"Tiêu thụ"| D["Đọc xong và release"]
    C -->|"Chuyển tiếp"| E["fireChannelRead / write"]
    C -->|"Giữ thêm tham chiếu"| F["retain / retained view"]
    F --> G["Bên nhận mới có trách nhiệm release"]
    E --> H["Handler hoặc transport kế tiếp sở hữu"]
    D --> I["refCnt về 0 khi hết mọi tham chiếu"]
    G --> I
~~~

Quy tắc thực hành: với mỗi đường đi của message, phải chỉ ra được ai đang sở hữu nó và ai sẽ thực hiện release cuối cùng.

## 4. Phân biệt ba nhóm lỗi thường gặp

| Nhóm lỗi | Điều gì xảy ra | Dấu hiệu thường gặp |
|---|---|---|
| Rò rỉ tham chiếu | Handler tiêu thụ message nhưng không release, hoặc retain mà quên release | Bộ nhớ tăng theo thời gian; leak detector báo resource chưa đóng |
| Dùng sau khi giải phóng | Một bên dùng buffer sau khi owner đã release | IllegalReferenceCountException, dữ liệu sai hoặc lỗi khó tái hiện |
| Giải phóng hai lần | Hai bên cùng nghĩ mình là owner cuối cùng | refCnt âm hoặc IllegalReferenceCountException khi decrement |

Không nên gom mọi lỗi ByteBuf thành “memory leak”. Cách sửa phụ thuộc vào loại lỗi:

- Rò rỉ: tìm nơi kết thúc nhánh xử lý mà không release hoặc chuyển giao.
- Dùng sau khi giải phóng: giữ thêm tham chiếu trước khi chuyển sang tác vụ sống lâu hơn, hoặc copy dữ liệu.
- Giải phóng hai lần: xác định một owner duy nhất cho mỗi tham chiếu và bỏ release thừa.

## 5. Quy tắc ownership trong inbound pipeline

Khi một message reference-counted đi vào pipeline, handler nhận quyền xử lý message tại thời điểm callback được gọi. Handler cần chọn một trong ba hướng.

| Ý định của handler | Hành động | Ai chịu trách nhiệm release? |
|---|---|---|
| Đọc xong và bỏ message | Gọi release trong mọi nhánh kết thúc | Handler hiện tại |
| Không tiêu thụ, chuyển message tiếp | Gọi ctx.fireChannelRead(msg) | Handler nhận ở phía sau |
| Giữ message để dùng sau callback | retain hoặc tạo retained view trước khi callback kết thúc | Bên giữ tham chiếu mới |

Một handler chỉ quan sát dữ liệu rồi chuyển tiếp thường có dạng:

~~~java
public final class LoggingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf buffer = (ByteBuf) msg;
            System.out.println("readableBytes=" + buffer.readableBytes());
        }

        // Quyền sở hữu được chuyển sang handler tiếp theo.
        ctx.fireChannelRead(msg);
    }
}
~~~

Không release message sau khi đã chuyển tiếp. Handler phía sau có thể tiêu thụ và release message; release thêm ở handler hiện tại có thể làm refCnt về 0 quá sớm.

Ngược lại, nếu handler quyết định không chuyển tiếp, nó phải release message mà nó đã nhận. Không nên để message “nằm yên” trong field chỉ vì muốn quan sát nó về sau; giữ lại đồng nghĩa với việc phải thiết kế vòng đời và điểm release rõ ràng.

## 6. Tái hiện rò rỉ bằng handler cố ý làm sai

Ta tạo một handler nhận ByteBuf, giữ tham chiếu vào field rồi kết thúc callback mà không forward hoặc release. Đoạn code sau chỉ dùng để tái hiện lỗi trong bài thực hành.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class LeakyCaptureHandler extends ChannelInboundHandlerAdapter {
    private ByteBuf captured;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            captured = (ByteBuf) msg;

            // BUG: handler đã tiêu thụ message nhưng không release.
            // Message cũng không được chuyển tiếp.
            return;
        }

        ctx.fireChannelRead(msg);
    }

    public ByteBuf captured() {
        return captured;
    }

    // Chỉ phục vụ dọn dẹp trong test để không làm rò rỉ chính test.
    public void releaseCaptured() {
        ByteBuf value = captured;
        captured = null;

        if (value != null) {
            value.release();
        }
    }
}
~~~

Ta dùng EmbeddedChannel để gọi pipeline mà không cần mở socket thật:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

class LeakyCaptureHandlerTest {
    @Test
    void swallowedBufferKeepsAnUnreleasedReference() {
        ByteBuf inbound =
                Unpooled.copiedBuffer("hello", StandardCharsets.UTF_8);

        LeakyCaptureHandler handler = new LeakyCaptureHandler();
        EmbeddedChannel channel = new EmbeddedChannel(handler);
        boolean channelFinished = false;

        try {
            channel.writeInbound(inbound);

            assertSame(inbound, handler.captured());
            assertEquals(1, inbound.refCnt());

            channel.finishAndReleaseAll();
            channelFinished = true;
            // Channel đã kết thúc nhưng handler vẫn giữ reference bị bỏ quên.
            assertEquals(1, inbound.refCnt());
        } finally {
            // Cleanup cho test. Đây không phải cách sửa production.
            handler.releaseCaptured();
            if (!channelFinished) {
                channel.finishAndReleaseAll();
            }
        }

        assertEquals(0, inbound.refCnt());
    }
}
~~~

Kết quả quan trọng là refCnt vẫn bằng 1 sau khi handler đã kết thúc callback. EmbeddedChannel không thể tự giải phóng một message mà handler đã lấy khỏi pipeline và giữ trong field. Nếu handler giữ message trong một collection tăng không giới hạn, số tham chiếu chưa giải phóng sẽ tích lũy.

Trong test, ta gọi releaseCaptured ở finally để chính test không tạo ra leak. Nếu bỏ phần cleanup này, test cũng sẽ để lại một tham chiếu chưa được release.

## 7. Sửa lỗi khi handler tiêu thụ message

Nếu handler chỉ đọc dữ liệu rồi bỏ đi, release trong finally để cả đường chạy bình thường và đường có exception đều được dọn dẹp.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ConsumingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            if (msg instanceof ByteBuf) {
                ByteBuf buffer = (ByteBuf) msg;
                inspect(buffer);
            } else {
                processOtherMessage(msg);
            }
        } finally {
            // Handler tiêu thụ message, vì vậy handler giải phóng nó.
            ReferenceCountUtil.release(msg);
        }
    }

    private void inspect(ByteBuf buffer) {
        int length = buffer.readableBytes();
        System.out.println("received " + length + " bytes");
    }

    private void processOtherMessage(Object msg) {
        System.out.println("received " + msg.getClass().getSimpleName());
    }
}
~~~

ReferenceCountUtil.release an toàn với message không triển khai ReferenceCounted: trong trường hợp đó nó không làm gì. Cách này hữu ích khi handler nhận nhiều loại message. Nếu handler chỉ nhận ByteBuf, có thể gọi buffer.release trực tiếp.

Điểm cần kiểm tra khi áp dụng:

- Handler thực sự tiêu thụ message và không gọi fireChannelRead.
- Không có nhánh return trước finally.
- Không release lại ở một nơi khác cho cùng ownership.
- Nếu inspect ném exception, finally vẫn release message.
- Nếu handler chuyển tiếp message, không dùng mẫu release ở trên cho nhánh đã chuyển tiếp.

Không nên đặt một lệnh release chung ở cuối một handler có nhiều nhánh ownership khác nhau. Hãy thể hiện rõ nhánh nào tiêu thụ và nhánh nào chuyển giao.

## 8. Kiểm thử hồi quy cho handler đã sửa

Ta kiểm tra rằng buffer được release ngay sau khi handler tiêu thụ message:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ConsumingHandlerTest {
    @Test
    void consumedBufferIsReleased() {
        ByteBuf inbound =
                Unpooled.copiedBuffer("hello", StandardCharsets.UTF_8);
        EmbeddedChannel channel = new EmbeddedChannel(new ConsumingHandler());

        try {
            channel.writeInbound(inbound);

            assertEquals(0, inbound.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này xác minh hợp đồng ownership ở mức pipeline. Nó không cần kiểm tra lượng direct memory của tiến trình, vì allocator có thể giữ vùng nhớ trong pool sau khi buffer được release.

Một test bổ sung nên đưa vào một message không phải ByteBuf để xác minh handler vẫn xử lý đúng các kiểu message mà nó hỗ trợ. Nếu handler có thể ném exception khi phân tích dữ liệu, thêm test cho nhánh exception để bảo đảm finally vẫn chạy.

## 9. Khi chỉ quan sát rồi chuyển tiếp

Một handler quan sát message và muốn giữ pipeline hoạt động phải chuyển tiếp message đúng một lần:

~~~java
public final class MetricsHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf buffer = (ByteBuf) msg;
            recordSize(buffer.readableBytes());
        }

        // Chuyển quyền sở hữu sang handler kế tiếp.
        ctx.fireChannelRead(msg);
    }

    private void recordSize(int size) {
        System.out.println("payloadBytes=" + size);
    }
}
~~~

Handler này không release message. Handler phía sau sẽ quyết định tiêu thụ, chuyển tiếp hoặc giữ lại.

Một lỗi dễ mắc là vừa gọi ctx.fireChannelRead(msg), vừa gọi ReferenceCountUtil.release(msg) trong finally. Khi đó handler phía sau có thể nhận một buffer đã có refCnt bằng 0. Nếu cần log nội dung sau khi chuyển tiếp, hãy ghi lại các giá trị bất biến cần thiết trước khi chuyển tiếp, chẳng hạn số byte hoặc một bản sao byte[] nhỏ. Không giữ một tham chiếu ByteBuf không được retain để dùng sau callback.

## 10. Bàn giao sang executor bất đồng bộ

Một callback Netty thường chạy trên EventLoop. Nếu handler cần xử lý CPU hoặc I/O chậm ở executor khác, tác vụ nền không được dùng trực tiếp ByteBuf sau khi callback kết thúc.

Có hai lựa chọn:

1. Giữ thêm một tham chiếu bằng retainedDuplicate hoặc retain, rồi để tác vụ nền release khi hoàn tất.
2. Copy phần dữ liệu cần dùng sang bộ nhớ độc lập, rồi để tác vụ nền làm việc với bản copy.

Ví dụ sai sau truyền trực tiếp message vào tác vụ nền:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    executor.execute(() -> process(msg)); // BUG: msg có thể đã bị release
}
~~~

Với SimpleChannelInboundHandler, message inbound được tự động release sau khi channelRead0 kết thúc nếu autoRelease đang bật, đây là mặc định phổ biến. Nếu executor chạy task sau thời điểm đó, task sẽ đọc buffer đã hết vòng đời. Vì vậy, tác vụ nền cần có tham chiếu riêng.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class AsyncByteBufHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor executor;

    public AsyncByteBufHandler(Executor executor) {
        this.executor = executor;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ByteBuf msg) {

        // Tăng refCnt và tạo view có readerIndex/writerIndex riêng.
        // Dữ liệu byte bên dưới vẫn được chia sẻ với msg.
        ByteBuf taskBuffer = msg.retainedDuplicate();

        try {
            executor.execute(() -> {
                try {
                    process(taskBuffer);
                } finally {
                    // Tác vụ nền là owner của retained reference.
                    taskBuffer.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Tác vụ không được nhận vào queue, vì vậy không có ai
            // khác chịu trách nhiệm release tham chiếu này.
            taskBuffer.release();
            ctx.fireExceptionCaught(rejected);
        }

        // Khi channelRead0 kết thúc, SimpleChannelInboundHandler
        // tự release msg gốc. taskBuffer vẫn còn một reference riêng.
    }

    private void process(ByteBuf buffer) {
        int length = buffer.readableBytes();
        System.out.println("background processing " + length + " bytes");
    }
}
~~~

Hợp đồng ownership trong ví dụ:

- Pipeline chuyển message gốc vào SimpleChannelInboundHandler.
- retainedDuplicate tạo thêm một reference cho tác vụ nền.
- Khi channelRead0 kết thúc, SimpleChannelInboundHandler release message gốc.
- Nếu executor nhận tác vụ, tác vụ nền release taskBuffer trong finally.
- Nếu executor từ chối tác vụ, handler release taskBuffer ngay trong nhánh RejectedExecutionException.

Nếu bỏ retainedDuplicate và truyền msg vào lambda, SimpleChannelInboundHandler có thể release msg ngay khi callback kết thúc. Tác vụ nền sau đó sẽ đọc một buffer đã hết vòng đời.

Nếu dùng ChannelInboundHandlerAdapter thay cho SimpleChannelInboundHandler, handler không tự động release message. Khi đó phải xác định riêng message gốc sẽ được forward hay release. Không sao chép nguyên mẫu ownership giữa hai loại handler mà không xét cơ chế auto-release.

### 10.1. Executor phải có giới hạn

Chuyển việc sang executor không tự động giải quyết backpressure. Một hàng đợi không giới hạn có thể giữ hàng nghìn ByteBuf đã retain, khiến bộ nhớ tăng mạnh khi tốc độ nhận dữ liệu lớn hơn tốc độ xử lý.

Ví dụ cấu hình executor có queue hữu hạn:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        2,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

Khi queue đầy, AbortPolicy ném RejectedExecutionException. Handler phải xử lý nhánh từ chối và release tham chiếu đã retain, như ví dụ ở trên. Có thể thay đổi chính sách từ chối theo yêu cầu hệ thống, nhưng không được để buffer bị bỏ quên khi tác vụ không được nhận.

Khi shutdown executor, cần chú ý cả những tác vụ đã nằm trong queue nhưng chưa chạy. Nếu ứng dụng hủy các tác vụ đó, mỗi tác vụ bị hủy vẫn phải giải phóng ByteBuf mà nó đang sở hữu. Một cách triển khai an toàn là đóng gói buffer trong một Runnable có phương thức cleanup idempotent, đồng thời bảo đảm chỉ một đường chạy được quyền release. Không xóa queue rồi bỏ các Runnable mà không dọn tài nguyên của chúng.

Không tạo một executor mới cho từng message hoặc từng channel nếu không có lý do rõ ràng. Hãy quản lý executor theo vòng đời service và theo dõi queue depth, số tác vụ bị từ chối cùng thời gian xử lý.

## 11. retainedDuplicate, retainedSlice và copy khác nhau thế nào?

Các API tạo view của ByteBuf rất dễ gây nhầm lẫn. Một view có thể chia sẻ vùng nhớ với buffer gốc mà không tăng reference count.

| API | Chia sẻ vùng nhớ? | Tăng refCnt? | Chỉ số đọc/ghi |
|---|---|---|---|
| duplicate() | Có | Không | Riêng |
| retainedDuplicate() | Có | Có | Riêng |
| slice() | Có | Không | View theo vùng đã chọn |
| retainedSlice() | Có | Có | View theo vùng đã chọn |
| readSlice(length) | Có | Không | Tiến readerIndex của buffer gốc |
| readRetainedSlice(length) | Có | Có | Tiến readerIndex của buffer gốc |
| copy() | Không | Buffer mới có refCnt riêng | Độc lập |

Ví dụ:

~~~java
ByteBuf original = Unpooled.copiedBuffer(
        "abcdef",
        StandardCharsets.UTF_8
);

ByteBuf plainView = original.slice(0, 3);
ByteBuf retainedView = original.retainedSlice(0, 3);
ByteBuf independentCopy = original.copy();

assert original.refCnt() == 2; // original + retainedView
assert plainView.refCnt() == 2;
assert retainedView.refCnt() == 2;
assert independentCopy.refCnt() == 1;

retainedView.release();
assert original.refCnt() == 1;

original.release();
assert independentCopy.refCnt() == 1;

independentCopy.release();
~~~

plainView không có reference count độc lập. Nó chỉ hợp lệ khi vùng nhớ gốc vẫn còn sống. Nếu buffer gốc được release trước khi bên nhận dùng plainView, view cũng không còn an toàn.

retainedView giữ thêm một reference. Bên nhận có thể dùng nó sau khi owner ban đầu release buffer gốc, nhưng phải release retainedView khi xong.

copy tạo vùng dữ liệu riêng. Nó tốn chi phí sao chép nhưng phù hợp khi tác vụ nền có thể chạy lâu, khi dữ liệu gốc có thể bị thay đổi, hoặc khi cần tách vòng đời của hai bên.

### 11.1. Chọn retainedDuplicate hay copy

Dùng retainedDuplicate khi:

- Dữ liệu gốc không bị sửa trong thời gian bên nhận đọc.
- Muốn tránh sao chép payload lớn.
- Có thể quản lý rõ lúc tác vụ nền hoàn tất và release.
- Tác vụ nền chỉ cần một view với readerIndex/writerIndex riêng.

Dùng copy khi:

- Bên nhận có thể sửa byte.
- Buffer gốc có thể được tái sử dụng hoặc thay đổi đồng thời.
- Dữ liệu phải sống độc lập với pipeline.
- Thời gian xử lý không xác định và muốn tách ownership rõ ràng, chấp nhận chi phí bộ nhớ.

retainedDuplicate không tạo snapshot bất biến. Nó chỉ giữ vùng nhớ sống lâu hơn và tạo chỉ số riêng. Nếu một handler khác ghi vào cùng vùng nhớ, tác vụ nền vẫn có thể nhìn thấy thay đổi đó. Không dùng retainedDuplicate như một cơ chế đồng bộ dữ liệu.

## 12. SimpleChannelInboundHandler và auto-release

SimpleChannelInboundHandler giải phóng inbound message sau khi channelRead0 kết thúc khi autoRelease bật. Điều này thuận tiện cho handler tiêu thụ message:

~~~java
public final class DigestHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ByteBuf msg) {

        calculateDigest(msg);
        // Không cần release msg thủ công.
        // Base class sẽ release sau khi phương thức kết thúc.
    }

    private void calculateDigest(ByteBuf msg) {
        System.out.println(msg.readableBytes());
    }
}
~~~

Đừng gọi msg.release trong ví dụ này nếu autoRelease vẫn bật. Làm vậy có thể release hai lần.

Nếu muốn chuyển message nguyên vẹn từ một SimpleChannelInboundHandler sang handler kế tiếp, cần retain trước khi forward vì base class sẽ release message gốc khi callback kết thúc:

~~~java
public final class RetainingForwarder
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ByteBuf msg) {

        ctx.fireChannelRead(msg.retain());
    }
}
~~~

Lệnh retain tạo thêm một reference cho handler phía sau. Khi channelRead0 kết thúc, base class release reference ban đầu; handler phía sau nhận reference còn lại và chịu trách nhiệm xử lý nó.

Một lựa chọn khác là cấu hình autoRelease=false qua constructor phù hợp của SimpleChannelInboundHandler. Khi đó handler tự chịu trách nhiệm release message. Chỉ nên dùng cách này khi ownership được thể hiện rõ trong mọi nhánh và được kiểm thử đầy đủ.

## 13. ByteToMessageDecoder có quy tắc riêng với cumulation

ByteToMessageDecoder giữ dữ liệu inbound chưa xử lý trong một cumulation buffer. Netty quản lý vòng đời của cumulation. Trong phương thức decode, không tự release tham số in.

Nếu decoder cần phát ra một frame là view của cumulation, hãy dùng retained view để frame có reference riêng sau khi decoder tiếp tục quản lý hoặc giải phóng cumulation.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class LengthFieldDecoder extends ByteToMessageDecoder {
    private static final int MAX_FRAME_LENGTH = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        in.markReaderIndex();
        int frameLength = in.readInt();

        if (frameLength <= 0 || frameLength > MAX_FRAME_LENGTH) {
            throw new CorruptedFrameException(
                    "Invalid frame length: " + frameLength
            );
        }

        if (in.readableBytes() < frameLength) {
            in.resetReaderIndex();
            return;
        }

        // Frame được chuyển ra pipeline và có reference riêng.
        out.add(in.readRetainedSlice(frameLength));
    }
}
~~~

Ví dụ này quy ước frame phải có payload lớn hơn 0. Nếu giao thức cho phép frame rỗng, hãy xử lý trường hợp độ dài bằng 0 riêng và bảo đảm decoder vẫn tiến readerIndex; không phát lặp một retained slice có độ dài 0.

Ở đây:

- Decoder không release in vì ByteToMessageDecoder quản lý cumulation.
- Khi chưa đủ header hoặc payload, decoder giữ lại dữ liệu để lần đọc sau tiếp tục.
- readRetainedSlice tăng refCnt cho frame được đưa vào out.
- Handler phía sau nhận frame và phải tuân theo quy tắc ownership inbound bình thường.

Nếu thay readRetainedSlice bằng readSlice, frame output không có reference riêng. Khi cumulation được compact hoặc release, frame có thể mất vùng nhớ hợp lệ. Nếu dùng readBytes để tạo buffer mới, cần hiểu API đang cấp phát bản copy nào và ai sở hữu buffer mới.

Không lưu tham số in vào field để xử lý sau khi decode kết thúc. Nếu cần giữ dữ liệu, hãy tạo retained view hoặc copy một cách có chủ đích.

## 14. Ownership ở outbound pipeline

Quy tắc ownership cũng áp dụng cho outbound message. Khi gọi write hoặc writeAndFlush, message được chuyển cho outbound pipeline. Sau khi chuyển, caller không được tiếp tục đọc hoặc release message như thể vẫn còn sở hữu nó.

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeInt(200);
response.writeBytes(payload);

// Quyền sở hữu response được chuyển vào outbound pipeline.
ctx.writeAndFlush(response);
~~~

Nếu custom outbound handler chuyển tiếp message, nó gọi ctx.write(msg, promise) và để handler kế tiếp quản lý. Nếu handler quyết định bỏ message, handler phải release message đó và hoàn tất promise phù hợp. Nếu tạo một bản sao hoặc retained view để giữ lại, phải quản lý reference tương ứng.

~~~java
public final class OutboundAuditHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) {

        if (msg instanceof ByteBuf) {
            ByteBuf buffer = (ByteBuf) msg;
            System.out.println("outboundBytes=" + buffer.readableBytes());
        }

        // Chuyển ownership về outbound handler tiếp theo.
        ctx.write(msg, promise);
    }
}
~~~

Với MessageToByteEncoder, encoder quản lý message đầu vào mà nó chấp nhận theo hợp đồng của lớp encoder và giải phóng message đầu vào sau khi encode. Không release thêm message đầu vào ở caller chỉ vì encode đã hoàn tất. Hãy đọc tài liệu của encoder tùy chỉnh nếu lớp đó có cơ chế ownership riêng.

## 15. Dọn dẹp khi có exception và khi từ chối tác vụ

Rò rỉ thường xuất hiện ở nhánh lỗi hơn là nhánh thành công. Hãy kiểm tra các điểm sau:

- Phân tích payload thất bại trước khi chuyển tiếp.
- Executor từ chối tác vụ do queue đầy hoặc đã shutdown.
- Channel đóng trong lúc tác vụ đang chờ.
- Tác vụ bị hủy khi service shutdown.
- Ghi outbound thất bại hoặc handler quyết định bỏ message.
- Một nhánh return sớm bỏ qua lệnh release.

Với handler tiêu thụ message đồng bộ, finally là cách đơn giản để bảo đảm release:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        validateAndConsume(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

Chỉ dùng mẫu này khi handler luôn tiêu thụ message. Nếu một nhánh gọi ctx.fireChannelRead(msg), nhánh đó đã chuyển ownership; không release ở finally.

Với tác vụ nền, mỗi lần retain cần một đường release tương ứng. Hãy xem việc submit task như một điểm chuyển giao có thể thất bại: nếu submit thất bại, bên hiện tại vẫn phải release; nếu submit thành công, task trở thành owner và phải release khi hoàn thành hoặc bị hủy.

ReferenceCountUtil.safeRelease đôi khi hữu ích trong cleanup best-effort khi đang xử lý một lỗi khác. Không nên dùng safeRelease để che lỗi ownership thông thường. Nó có thể làm mất dấu một lần release thừa mà lẽ ra cần được phát hiện trong test.

## 16. Dùng EmbeddedChannel kiểm tra các nhánh ownership

EmbeddedChannel cho phép kiểm tra handler mà không cần socket. Nó đặc biệt phù hợp để xác minh:

- Handler tiêu thụ message có release.
- Handler chuyển tiếp message không release sớm.
- Handler giữ retained view để xử lý bất đồng bộ.
- Decoder phát frame có reference riêng.
- Exception path và rejection path không để sót reference.

Ví dụ kiểm thử bàn giao bất đồng bộ với executor giả chạy task theo yêu cầu:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AsyncByteBufHandlerTest {
    @Test
    void retainedBufferLivesUntilBackgroundTaskCompletes() {
        Queue<Runnable> pending = new ArrayDeque<>();
        Executor manualExecutor = pending::add;

        ByteBuf inbound =
                Unpooled.copiedBuffer("hello", StandardCharsets.UTF_8);
        EmbeddedChannel channel =
                new EmbeddedChannel(new AsyncByteBufHandler(manualExecutor));

        try {
            channel.writeInbound(inbound);

            // SimpleChannelInboundHandler đã release reference gốc.
            // Reference của retainedDuplicate vẫn do task giữ.
            assertEquals(1, inbound.refCnt());
            assertEquals(1, pending.size());

            pending.remove().run();

            // Task release retained reference trong finally.
            assertEquals(0, inbound.refCnt());
        } finally {
            // Nếu test thất bại trước khi task chạy, phải dọn task và buffer.
            while (!pending.isEmpty()) {
                pending.remove().run();
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Executor giả giúp test không cần sleep hoặc phụ thuộc timing của thread thật. Ta chủ động chạy task để xác minh reference còn sống trước khi xử lý và về 0 sau khi xử lý.

Nếu kiểm tra nhánh từ chối, tạo một Executor luôn ném RejectedExecutionException. Sau khi ghi inbound, xác minh retained reference đã được release và exception được chuyển theo chính sách của pipeline. Khi test exception được lưu trong EmbeddedChannel, hãy đọc exception bằng cơ chế của EmbeddedChannel và kết thúc test bằng cleanup trong finally.

Đối với pipeline có nhiều handler, nên có test cho cả thứ tự handler. Một handler phía trước có thể đã retain hoặc release trước khi handler đang kiểm tra nhận message.

## 17. Chẩn đoán bằng ResourceLeakDetector

Netty có ResourceLeakDetector để phát hiện resource được cấp phát nhưng không được đóng đúng cách. Có thể bật mức kiểm tra cao trong test hoặc môi trường phát triển:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

Các mức thường gặp:

| Mức | Hành vi | Khi sử dụng |
|---|---|---|
| DISABLED | Tắt kiểm tra | Chỉ dùng khi đã đánh giá rõ tác động |
| SIMPLE | Kiểm tra lấy mẫu với chi phí thấp | Môi trường chạy thông thường |
| ADVANCED | Lưu thêm dấu vết truy cập gần đây | Điều tra có kiểm soát |
| PARANOID | Theo dõi mọi allocation với chi phí cao | Test hoặc môi trường debug ngắn hạn |

Có thể đặt mức bằng ResourceLeakDetector.setLevel trước khi tạo các buffer cần theo dõi. Khi cấu hình qua system property, hãy đặt thuộc tính từ lúc khởi động JVM để tránh phụ thuộc thứ tự khởi tạo class.

Để bổ sung dấu vết về nơi buffer được chuyển giao, có thể gọi touch:

~~~java
ByteBuf retained = msg.retainedDuplicate();
retained.touch("queued for background persistence");
~~~

Dấu vết touch giúp leak report dễ hiểu hơn, nhưng không thay thế release. Leak detector cũng không thay thế test refCnt. Việc phát hiện leak dựa vào cơ chế theo dõi resource và thời điểm object trở nên không còn được tham chiếu; do đó log có thể xuất hiện muộn hơn thao tác gây lỗi.

Khi nhận leak report:

1. Đọc allocation trace để tìm nơi ByteBuf được tạo.
2. Đọc access record để tìm nơi buffer được sử dụng hoặc touch gần nhất.
3. Lần theo pipeline và các nhánh async từ điểm allocation.
4. Ghi lại owner hiện tại tại từng điểm chuyển giao.
5. Xác minh mọi nhánh kết thúc đều release hoặc chuyển ownership.
6. Tạo test hồi quy bằng EmbeddedChannel để giữ lỗi không quay lại.

Không gọi System.gc trong test để cố ép leak detector báo lỗi. Test dựa vào GC thường không ổn định và dễ tạo kết quả khác nhau giữa máy chạy CI và máy phát triển.

## 18. Bản đồ ownership cho một pipeline thực tế

Xem pipeline sau:

~~~mermaid
flowchart LR
    A["Socket / transport"] --> B["Frame decoder"]
    B --> C["Metrics handler"]
    C --> D["Async persistence handler"]
    D --> E["Business handler"]
    E --> F["Response encoder"]
    F --> G["Outbound transport"]
~~~

Ownership được chuyển như sau:

| Bước | Handler | Hành động | Trạng thái ownership |
|---|---|---|---|
| 1 | Frame decoder | readRetainedSlice và phát frame | Frame có reference được chuyển ra pipeline |
| 2 | Metrics handler | Đọc kích thước, fireChannelRead | Chuyển nguyên message, không release |
| 3 | Async persistence handler | retainedDuplicate rồi submit task | Task giữ một reference; message gốc vẫn tiếp tục |
| 4 | Business handler | Tiêu thụ message bằng SimpleChannelInboundHandler | Base class release message gốc sau callback |
| 5 | Persistence task | Đọc retained view rồi release trong finally | Task kết thúc ownership của reference riêng |
| 6 | Response encoder | Tạo outbound ByteBuf và chuyển qua write | Outbound pipeline sở hữu response |

Một frame có thể có nhiều reference cùng tồn tại, nhưng mỗi reference phải có owner rõ ràng. Không nên chỉ ghi chú “Netty sẽ tự release” hoặc “handler sau sẽ lo”. Hãy xác định chính xác handler nào, task nào hoặc encoder nào thực hiện thao tác đó.

## 19. Các anti-pattern cần loại bỏ

**Giữ ByteBuf trong field mà không có quy trình release**

Nếu phải lưu buffer trong field hoặc collection, hãy có chính sách giới hạn số phần tử, thời gian sống, xử lý khi channel đóng và cleanup khi service shutdown. Thông thường, copy sang byte[] hoặc đối tượng dữ liệu bất biến sẽ đơn giản hơn.

**Gửi ByteBuf thô vào executor**

Nếu handler tự động release message khi callback kết thúc, tác vụ nền sẽ nhận một tham chiếu không còn hợp lệ. Hãy retain hoặc copy trước khi submit.

**Dùng slice như thể đó là bản copy**

slice và duplicate chia sẻ vùng nhớ, không tự tăng refCnt. Nếu view phải sống lâu hơn owner gốc, dùng retainedSlice/retainedDuplicate hoặc copy.

**Release sau khi đã forward**

Sau fireChannelRead hoặc write, message đã được chuyển giao. Release thêm ở handler cũ có thể làm hỏng handler mới.

**Release message của SimpleChannelInboundHandler hai lần**

Với autoRelease mặc định, base class đã release sau channelRead0. Chỉ tự release nếu cấu hình và ownership của handler yêu cầu điều đó.

**Bỏ qua nhánh từ chối của executor**

Nếu đã retain trước khi submit, nhưng executor từ chối và không ai release, buffer sẽ bị rò rỉ. Xử lý RejectedExecutionException là một phần của hợp đồng ownership.

**Dùng queue không giới hạn để giữ buffer**

Mỗi phần tử queue có thể giữ một vùng nhớ lớn. Hàng đợi không giới hạn biến tốc độ xử lý chậm thành tăng bộ nhớ không giới hạn. Dùng queue hữu hạn, đo queue depth và có chính sách từ chối hoặc backpressure.

**Dùng safeRelease để che lỗi**

Nếu refCnt đã bằng 0 mà code vẫn release, đó là lỗi logic cần tìm. Bỏ qua exception chỉ làm lỗi khó phát hiện hơn.

## 20. Quy trình điều tra khi bộ nhớ tăng bất thường

Khi thấy direct memory tăng, hãy điều tra theo trình tự:

1. Xác nhận đó là xu hướng tăng liên tục hay chỉ là allocator giữ memory trong pool.
2. Theo dõi số connection, số request đang xử lý, queue depth và kích thước payload.
3. Bật leak detection ở mức phù hợp trong môi trường có thể chịu overhead.
4. Gắn touch ở các điểm ownership chuyển sang queue hoặc task nền.
5. Kiểm tra handler nào tiêu thụ message mà không release.
6. Kiểm tra retain, retainedSlice và retainedDuplicate có cặp release tương ứng không.
7. Kiểm tra queue bị hủy khi timeout, channel close hoặc shutdown.
8. Dùng EmbeddedChannel tạo test cho từng nhánh lỗi.
9. Chạy tải có giới hạn và quan sát xu hướng sau khi số request đang xử lý trở về mức thấp.

Một dấu hiệu hữu ích là so sánh lượng buffer đang được giữ với số tác vụ thực sự còn chạy. Nếu task đã kết thúc nhưng refCnt vẫn lớn hơn 0, có thể còn một owner bị bỏ quên. Nếu queue tăng cùng direct memory, vấn đề có thể là backpressure hoặc tác vụ nền xử lý chậm, ngay cả khi mọi reference cuối cùng vẫn được release.

## 21. Checklist trước khi merge handler xử lý ByteBuf

- [ ] Mỗi nhánh inbound xác định rõ tiêu thụ hay chuyển tiếp message.
- [ ] Handler tiêu thụ message có release trong cả nhánh thành công và exception.
- [ ] Handler chuyển tiếp gọi fireChannelRead đúng một lần và không release message đó.
- [ ] SimpleChannelInboundHandler được kiểm tra theo cấu hình autoRelease.
- [ ] Mọi retain đều có một release tương ứng.
- [ ] Mọi retained view được release sau khi dùng.
- [ ] Không dùng slice hoặc duplicate không retain vượt quá vòng đời buffer gốc.
- [ ] Dữ liệu chia sẻ giữa các thread không bị sửa đồng thời ngoài dự kiến.
- [ ] Executor có queue hữu hạn và xử lý rejection.
- [ ] Task bị hủy trong shutdown vẫn dọn ByteBuf đã nhận.
- [ ] Outbound message được chuyển giao đúng một lần.
- [ ] EmbeddedChannel test xác minh refCnt ở các điểm quan trọng.
- [ ] Leak detector được bật khi debug leak trong môi trường phát triển.

## 22. Bài tập tự thực hành

### Bài 1: Tìm leak trong handler tiêu thụ

Tạo một ChannelInboundHandlerAdapter nhận ByteBuf, đọc một số byte rồi return. Viết test kiểm tra refCnt sau khi writeInbound. Sửa handler để release đúng cả khi phương thức đọc dữ liệu ném exception.

**Tiêu chí hoàn thành:** test ban đầu chứng minh refCnt còn dương; test sau sửa xác minh refCnt về 0.

### Bài 2: Tạo lỗi dùng sau khi giải phóng

Dùng SimpleChannelInboundHandler<ByteBuf>, submit một Runnable đọc msg trực tiếp rồi trả về khỏi channelRead0. Điều khiển executor để task chạy sau callback. Quan sát lỗi khi task truy cập buffer đã được auto-release.

Sửa bằng retainedDuplicate và release trong finally của task. Sau đó thử thay retainedDuplicate bằng copy và so sánh chi phí cùng ownership.

**Tiêu chí hoàn thành:** task chỉ đọc buffer khi reference còn sống; mọi nhánh accepted/rejected đều giải phóng đúng.

### Bài 3: Phân tích retainedSlice trong decoder

Viết decoder đọc frame theo length field. Thử phát frame bằng readSlice, sau đó thay bằng readRetainedSlice. Kiểm tra ownership của frame sau khi decoder tiếp tục nhận dữ liệu hoặc cumulation được giải phóng.

**Tiêu chí hoàn thành:** frame được phát ra có thể được handler sau sử dụng an toàn; không release tham số cumulation trong decode.

### Bài 4: Kiểm tra shutdown

Tạo executor có queue hữu hạn, submit nhiều ByteBuf retained rồi shutdown khi vẫn còn task chờ. Thiết kế cơ chế dọn những task chưa chạy và xác minh không có reference bị bỏ quên.

**Tiêu chí hoàn thành:** sau khi hoàn tất hoặc hủy mọi task, refCnt của từng buffer trở về 0.

## 23. Câu hỏi tự đánh giá

1. Vì sao handler giữ ByteBuf trong field rồi return có thể làm rò rỉ bộ nhớ?
2. Điều gì xảy ra nếu gọi fireChannelRead(msg) rồi release msg ngay sau đó?
3. Vì sao SimpleChannelInboundHandler có thể gây use-after-free khi submit msg trực tiếp vào executor?
4. retainedDuplicate khác duplicate ở điểm nào?
5. Khi nào copy an toàn hơn retainedDuplicate?
6. Vì sao readRetainedSlice thường phù hợp khi decoder phát frame dựa trên cumulation?
7. Nếu executor từ chối task sau khi buffer đã retain, ai phải release?
8. Vì sao leak detector không thay thế kiểm thử refCnt?
9. Vì sao direct memory có thể vẫn cao sau khi mọi ByteBuf đã được release?
10. Làm thế nào để bảo đảm task bị hủy khi shutdown vẫn giải phóng buffer?

## 24. Kết luận thực hành

Một ByteBuf không tự biến mất khi handler kết thúc. Vòng đời của nó phụ thuộc vào reference count và các lần chuyển giao ownership. Khi handler tiêu thụ message, handler release. Khi handler chuyển tiếp, nó chuyển ownership và không release. Khi giữ dữ liệu qua callback hoặc qua thread khác, nó retain hoặc copy, rồi giải phóng đúng lúc bên nhận hoàn thành.

Hãy dùng refCnt và EmbeddedChannel để kiểm chứng các hợp đồng đó trong test. Khi cần điều tra môi trường chạy, kết hợp ResourceLeakDetector, touch, queue metrics và dấu vết pipeline để tìm đúng điểm ownership bị bỏ quên.

## Tài liệu API nên tra cứu

- Netty API: ByteBuf — các thao tác đọc/ghi, slice, duplicate, retain và release.
- Netty API: ReferenceCounted và ReferenceCountUtil — hợp đồng reference counting.
- Netty API: SimpleChannelInboundHandler — hành vi auto-release.
- Netty API: ByteToMessageDecoder — quản lý cumulation và phát decoded message.
- Netty API: EmbeddedChannel — kiểm thử pipeline trong bộ nhớ.
- Netty API: ResourceLeakDetector — cấu hình và điều tra resource leak.
