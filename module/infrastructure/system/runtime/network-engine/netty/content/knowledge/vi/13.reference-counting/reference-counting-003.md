# Xác định bên sở hữu dữ liệu ở mỗi đoạn Pipeline

## 1. Ai phải giải phóng một ByteBuf khi thông điệp đi qua năm handler?

Giả sử một client gửi một frame TCP. Netty đọc byte từ socket và đưa một **ByteBuf** vào **ChannelPipeline** của kết nối. Frame decoder tách payload, một handler quan sát metric, handler kiểm tra tính hợp lệ và handler nghiệp vụ gửi phản hồi.

Ở mỗi bước đều có câu hỏi cần trả lời:

- Handler hiện tại chỉ **mượn dữ liệu để quan sát**, hay nó đã **nhận trách nhiệm sở hữu**?
- Khi gọi **ctx.fireChannelRead(msg)**, nó đã chuyển quyền xử lý cho handler kế tiếp chưa?
- Khi **nuốt một message** không chuyển tiếp, ai phải release nó?
- Khi gửi một **ByteBuf** trở lại qua **ctx.writeAndFlush(...)**, ai giải phóng vùng nhớ nếu ghi thành công hoặc thất bại?
- Nếu một task xử lý dữ liệu **sau khi callback inbound trả về**, phải giữ reference như thế nào?

Trong Netty, câu trả lời không thể chỉ là “handler nào tạo ra thì handler ấy release” hay “handler cuối luôn release”. **Ownership phải được theo dõi qua từng điểm chuyển giao**. Một ByteBuf có thể đã được chuyển cho handler khác, được giữ lại bằng retain, bị thay bằng object mới hoặc được giải phóng bởi codec trước khi business handler nhìn thấy message.

Đây là bài **“Xác định bên sở hữu dữ liệu ở mỗi đoạn Pipeline”**, thuộc chương **Quản lý tham chiếu** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Phạm vi module là xây dựng client/server mạng bất đồng bộ với **EventLoop, Channel, ChannelPipeline, codec, TCP/UDP**; quản lý **ByteBuf, reference counting, backpressure, TLS**, kiểm thử **EmbeddedChannel** và tránh các thao tác chặn EventLoop.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **ownership transfer** khác **retain để giữ thêm một reference** như thế nào.
2. Xác định handler nào phải release khi message được **forward, consume, drop, transform, queue hoặc write**.
3. Phân biệt hợp đồng của **ChannelInboundHandlerAdapter**, **SimpleChannelInboundHandler**, **ByteToMessageDecoder**, **MessageToMessageDecoder** và outbound handler.
4. Viết mã chuyển ByteBuf qua các đoạn pipeline mà không gây **leak**, **double release** hoặc **IllegalReferenceCountException**.
5. Sử dụng đúng **retainedSlice / retainedDuplicate / readRetainedSlice**, và phân biệt object chứa dữ liệu với **ByteBufHolder**.
6. Kiểm thử ownership bằng **EmbeddedChannel** và xây một quy trình chẩn đoán có thể áp dụng khi production bị tăng direct memory.

## 2. Hai khái niệm bắt buộc phải tách: reference count và quyền sở hữu

**Reference count (refCnt)** là cơ chế theo dõi vòng đời của các đối tượng Netty sử dụng **ReferenceCounted**, điển hình là ByteBuf và ByteBufHolder. Với ByteBuf được cấp phát theo cách thông dụng:

~~~text
Allocator tạo ByteBuf:       refCnt ≈ 1
retain():                    refCnt tăng thêm 1
release():                   refCnt giảm 1
Khi refCnt về 0:             tài nguyên nền đủ điều kiện được giải phóng
~~~

**Ownership** là quy ước trách nhiệm trong mã: *ai được dùng object ở thời điểm này, ai phải chuyển tiếp nó, và ai chịu trách nhiệm release khi không cần nữa*. Reference count là cơ chế runtime hỗ trợ quy ước đó; **con số refCnt không tự cho biết tên handler đang sở hữu dữ liệu**.

### Các khái niệm thao tác

| Khái niệm | Ý nghĩa thực hành | Ví dụ |
| --- | --- | --- |
| **Borrow / observe** | Chỉ đọc dữ liệu trong phạm vi đang được phép, không nhận quyền sở hữu dài hạn | Ghi metric từ readableBytes rồi forward |
| **Transfer** | Giao trách nhiệm xử lý/giải phóng hiện tại cho bên nhận | ctx.fireChannelRead(msg), ctx.write(msg, promise) |
| **Retain** | Tạo/giữ thêm một reference hợp lệ cho công việc còn tiếp diễn | msg.retain() trước khi callback auto-release kết thúc |
| **Release** | Trả lại một reference mà bên hiện tại có trách nhiệm quản lý | ReferenceCountUtil.release(msg) khi drop |
| **Copy** | Tạo vùng dữ liệu độc lập, có quyền sở hữu riêng | ByteBuf.copy() hoặc tạo byte[] |
| **Consume** | Kết thúc việc xử lý message tại handler | SimpleChannelInboundHandler auto-release |

Một cách hình dung đúng:

~~~text
                Handler A
                  |
          đã sở hữu ByteBuf
                  |
       +----------+-----------+
       |                      |
  Chuyển tiếp              Tự xử lý xong
       |                      |
       v                      v
 fireChannelRead(msg)       release(msg)
       |
       v
  Handler B nhận trách nhiệm
~~~

**Không release sau khi đã chuyển ownership**, trừ khi bạn vẫn sở hữu **một reference riêng** do mình retain trước đó và giờ cần trả lại reference riêng ấy.

### Công thức cân bằng reference

Với một object reference-counted đang có một ownership hợp lệ:

\[
\text{refCnt cuối} =
\text{refCnt đầu}
+ \text{số lần retain hợp lệ}
- \text{số reference được release}.
\]

Ở cuối vòng đời của một message không còn người sử dụng, các reference phải được trả hết. Đây là mô hình tư duy; các **derived ByteBuf** có thể dùng reference count chung với parent hoặc cơ chế giữ parent riêng, nên không nên giả định **mỗi object Java đều có một bộ đếm độc lập**.

**refCnt = 0** nghĩa là không được tiếp tục truy cập object như thể nó còn sống. Lỗi thường gặp khi vi phạm là **IllegalReferenceCountException**. Với một số thao tác, double release hoặc dùng lại vùng nhớ sau giải phóng còn có thể bộc lộ thành dữ liệu sai hoặc lỗi chỉ xuất hiện dưới tải.

## 3. Điểm bắt đầu: transport đưa ByteBuf vào inbound pipeline

Với TCP server dùng **ServerBootstrap.childHandler(...)**, mỗi accepted SocketChannel có pipeline riêng. Trong một đợt đọc, transport của Netty có thể cấp phát hoặc lấy một ByteBuf từ allocator, điền dữ liệu đọc được và phát sự kiện:

~~~java
ctx.fireChannelRead(inboundByteBuf);
~~~

Từ thời điểm đó, inbound pipeline phải có một đường xử lý ownership rõ ràng. Transport không chờ handler nghiệp vụ tự gửi lại object để mới dọn vùng nhớ. Một handler:

- **Forward** message cho context inbound tiếp theo; hoặc
- **Consume** message tại chỗ và release theo hợp đồng; hoặc
- **Biến đổi** thành một hoặc nhiều object mới, đồng thời xử lý ownership của input; hoặc
- **Giữ lại có chủ đích** sau callback bằng reference riêng.

### Theo dõi ownership của một request

~~~mermaid
flowchart TD
    T["Transport tạo ByteBuf inbound"] --> M["MetricsHandler chỉ quan sát"]
    M -->|fireChannelRead: chuyển ownership| D["FrameDecoder nhận ByteBuf"]
    D -->|consume/cumulate input| F["Frame ByteBuf mới hoặc derived"]
    F --> V["Validator nhận frame"]
    V -->|Hợp lệ: forward| B["BusinessHandler nhận frame"]
    V -->|Không hợp lệ: drop + release| X["Đã giải phóng message"]
    B -->|Consume / chuyển sang outbound| W["writeAndFlush hoặc release"]
    W --> O["Outbound pipeline / transport"]
    O --> R["Release theo hợp đồng outbound"]
~~~

Sơ đồ nhấn mạnh **trách nhiệm**, không hứa rằng mọi codec luôn cấp phát vùng nhớ mới. Một decoder có thể tạo **derived ByteBuf dùng chung bộ nhớ** hoặc object độc lập; lựa chọn đó quyết định có cần retain và ai release.

## 4. Trường hợp 1 — ChannelInboundHandlerAdapter chỉ quan sát rồi chuyển tiếp

Một handler đo số byte raw được nhận trước khi frame decoder:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class InboundByteMeter extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            int size = ((ByteBuf) msg).readableBytes();
            // Gửi số liệu tới bộ đếm/metric không blocking.
            System.out.println("Inbound bytes: " + size);
        }

        // Chuyển cùng message và quyền xử lý cho inbound handler kế tiếp.
        ctx.fireChannelRead(msg);
        // Không release(msg) sau dòng trên.
    }
}
~~~

**ChannelInboundHandlerAdapter** không tự động release đối tượng inbound cho bạn khi override **channelRead(...)**. Nếu handler chỉ quan sát, nó thường phải gọi **ctx.fireChannelRead(msg)** để tiếp tục pipeline.

### Lỗi double release khi vừa forward vừa release

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    // SAI: ownership đã được giao cho handler kế tiếp.
    ReferenceCountUtil.release(msg);
}
~~~

Tùy handler phía sau chạy đồng bộ hay qua executor khác, message có thể đã bị release một lần, khiến release ở dòng cuối gây lỗi; hoặc handler tiếp theo truy cập vùng nhớ đã bị giải phóng.

### Khi nào có thể release sau forward?

Chỉ khi handler đã **retain một ownership bổ sung riêng** và đang release **đúng ownership ấy**, không phải release thay cho bên nhận. Trường hợp này cần thiết kế rõ, và thường không cần thiết với một observer đồng bộ như InboundByteMeter.

**Quy tắc nhanh:** *Forward một reference hiện có thì không tự release reference đó*.

## 5. Trường hợp 2 — Handler chủ động drop hoặc dừng propagation

Một validator có thể từ chối message theo giới hạn kích thước. Nó **không gọi fireChannelRead**, vì không muốn handler khác nhìn thấy message. Khi đó nó trở thành bên cuối chịu trách nhiệm release message đang sở hữu.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class FrameSizeGuard extends ChannelInboundHandlerAdapter {
    private final int maxBytes;

    FrameSizeGuard(int maxBytes) {
        this.maxBytes = maxBytes;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            // Không chấp nhận message sai loại và đang sở hữu nó.
            ReferenceCountUtil.release(msg);
            ctx.fireExceptionCaught(
                new IllegalArgumentException("Expected ByteBuf"));
            return;
        }

        ByteBuf frame = (ByteBuf) msg;
        if (frame.readableBytes() > maxBytes) {
            int actual = frame.readableBytes(); // Đọc trước release.
            ReferenceCountUtil.release(frame);
            ctx.fireExceptionCaught(new IllegalArgumentException(
                "Frame too large: " + actual));
            return;
        }

        // Hợp lệ: trách nhiệm chuyển sang inbound handler tiếp theo.
        ctx.fireChannelRead(msg);
    }
}
~~~

**ReferenceCountUtil.release(msg)** là cách thuận tiện để giải phóng một object có reference count, bao gồm ByteBuf hoặc ByteBufHolder. Nếu msg không ReferenceCounted, method này thường không làm gì.

### Tại sao lấy thông tin trước release?

Nếu dùng **frame.readableBytes()** sau khi đã release frame về refCnt=0, mã có thể truy cập đối tượng không còn hợp lệ. Một số implementation vẫn trả về được giá trị nào đó, nhưng không được dựa vào hành vi đó. Hãy chụp những metadata cần log hoặc báo lỗi **trước khi release**, không dump payload sau release.

### Drop không phải luôn đóng Channel

Quyết định thả frame, trả thông báo lỗi, đóng kết nối hoặc tiếp tục phải dựa trên giao thức. Với framing TCP đã bị phá vỡ, tiếp tục đọc có thể khiến decoder mất đồng bộ. Với một message đã decode độc lập và chỉ không hợp lệ về nghiệp vụ, có thể trả phản hồi lỗi mà không đóng kết nối. **Ownership** và **error policy** là hai vấn đề khác nhau; cả hai đều phải được xử lý.

## 6. Trường hợp 3 — SimpleChannelInboundHandler tự release sau callback

**SimpleChannelInboundHandler<I>** mặc định sử dụng **autoRelease=true**. Nếu một message thuộc kiểu mà handler nhận, Netty gọi **channelRead0(ctx, msg)** rồi **release message sau khi callback kết thúc**, kể cả khi callback ném exception theo đường xử lý tương ứng.

Ví dụ một handler chỉ đọc ByteBuf rồi phản hồi bằng một String mới:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.nio.charset.StandardCharsets;

final class AckHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        String text = msg.toString(StandardCharsets.UTF_8);
        // String mới không giữ reference tới ByteBuf.
        ctx.writeAndFlush("ACK:" + text + "\n")
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Không release(msg): SimpleChannelInboundHandler sẽ làm việc đó.
    }
}
~~~

Tại cuối **channelRead0**, **ownership inbound được lớp nền trả lại**. Handler chỉ nên giữ **String/byte[] đã copy độc lập** hoặc một reference đã retain hợp lệ nếu muốn tiếp tục dùng sau callback.

### Bẫy: forward message từ SimpleChannelInboundHandler mà không retain

~~~java
final class BrokenForward
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.fireChannelRead(msg); // SAI nếu autoRelease=true.
    }
}
~~~

Handler đã forward cùng reference cho bước tiếp theo, nhưng **SimpleChannelInboundHandler** sẽ **tự release msg khi channelRead0 trả về**. Khi downstream cần dùng message sau đó, reference có thể đã bị giải phóng.

Một cách đúng khi bắt buộc dùng SimpleChannelInboundHandler để forward:

~~~java
final class RetainingForward
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // retain cho downstream vì lớp nền sẽ release inbound reference.
        ctx.fireChannelRead(msg.retain());
    }
}
~~~

**Dòng thời gian reference count** trong trường hợp thông thường:

~~~text
ByteBuf inbound khi vào handler: refCnt=1
msg.retain():                    refCnt=2
Downstream nhận reference        (có quyền tiêu thụ/release)
SimpleChannelInboundHandler
 auto-release reference inbound  refCnt giảm 1
Downstream release sau cùng       refCnt về 0
~~~

Lưu ý: **ctx.fireChannelRead(...)** có thể gọi downstream ngay trong cùng stack; downstream có thể release message **trước khi** phương thức return. Cộng/trừ refCnt cuối cùng vẫn phải cân bằng, không nên coi trình tự log là bảo đảm tất cả lời gọi xảy ra sau nhau theo một thread hoặc một thời điểm cố định.

### Có nên tắt autoRelease?

**SimpleChannelInboundHandler** có constructor cho phép thay đổi autoRelease trong Netty 4.1. Chỉ dùng khi bạn thật sự muốn tự quản lý lifecycle ở mọi nhánh; nếu không, giữ mặc định autoRelease=true giúp giảm lỗi. Tắt autoRelease rồi quên release sẽ gây leak, còn giữ autoRelease=true rồi release thêm thủ công có thể gây double release.

## 7. Trường hợp 4 — Decoder biến đổi input thành output mới

Trong một pipeline, decoder có thể:

1. **Giữ/cumulate** byte chưa đủ frame.
2. **Tiêu thụ input** và phát một hoặc nhiều message mới.
3. **Chia sẻ vùng nhớ** của input với output thông qua slice hoặc derived buffer.
4. **Tạo object mới** như String, POJO không reference-counted.

Không được áp dụng một quy tắc “decoder luôn trả cùng ByteBuf” hoặc “decoder luôn copy”.

### 7.1. ByteToMessageDecoder: ai sở hữu cumulation?

**ByteToMessageDecoder** là một handler có trạng thái tích lũy byte từ nhiều lần đọc TCP. Khi input chưa đủ để tạo frame, nó giữ các byte đó theo cơ chế nội bộ. Business handler **chưa nhận ownership của frame** vì frame chưa được phát.

Một custom decoder có thể dùng **getInt(readerIndex())** để xem trước chiều dài, rồi khi đủ frame mới consume header và tạo output:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

final class LengthPayloadDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        int length = in.getInt(in.readerIndex());
        if (length < 0 || length > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + length);
        }
        if (in.readableBytes() < Integer.BYTES + length) {
            return; // Không di chuyển readerIndex khi thiếu dữ liệu.
        }

        in.skipBytes(Integer.BYTES);
        // Output là derived buffer có ownership được retain hợp lệ.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

**Tại sao readRetainedSlice?** Output chia sẻ vùng nhớ với phần dữ liệu đã nhận, nhưng có reference giữ hợp lệ để tồn tại sau khi decoder dọn vùng tích lũy. **readSlice(length)** đơn thuần không tăng quyền sở hữu; nếu decoder release cumulation sau đó, output view có thể không còn hợp lệ.

### 7.2. MessageToMessageDecoder tự quản lý input

**MessageToMessageDecoder<I>** thường gọi **decode(...)** rồi tự release message đầu vào. Vì vậy, nếu output vẫn dùng chung ByteBuf với input, phải giữ reference:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

final class PassRetainedView extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(ChannelHandlerContext ctx, ByteBuf msg,
                          List<Object> out) {
        // Input sẽ được decoder framework release sau decode.
        out.add(msg.retainedDuplicate());
    }
}
~~~

Sai lầm:

~~~java
@Override
protected void decode(ChannelHandlerContext ctx, ByteBuf msg,
                      List<Object> out) {
    out.add(msg); // SAI: auto-release input sau decode làm output hỏng.
}
~~~

Nếu decoder tạo một **String** hoàn toàn mới từ ByteBuf, framework có thể release input sau decode mà không ảnh hưởng String. Trách nhiệm thuộc decoder khi **trả một view hoặc object vẫn tham chiếu vùng nhớ nguồn**.

### 7.3. Một input có thể sinh nhiều output

**LengthFieldBasedFrameDecoder** hoặc custom decoder có thể nhận một ByteBuf chứa nhiều frame và phát nhiều output. Mỗi output reference-counted phải có ownership hợp lệ **riêng cho từng message**. Không được để hai downstream handler cùng cho rằng mình sở hữu **cùng một reference duy nhất** nếu mỗi bên đều release nó độc lập.

Với giao thức text, **StringDecoder** là ví dụ biến đổi frame ByteBuf thành String, còn String không cần Netty release. Ở đoạn pipeline sau StringDecoder, trách nhiệm reference counting với **ByteBuf input cũ** đã được giải quyết bởi decoder theo hợp đồng của nó.

## 8. Trường hợp 5 — Handler muốn giữ ByteBuf sau callback

Đây là chỗ ownership hay bị mất nhất. Một handler nhận ByteBuf, lên lịch tác vụ **bất đồng bộ** rồi return. Nếu upstream/framework tự release inbound khi callback kết thúc, task ở thời điểm sau có thể truy cập buffer đã về refCnt=0.

### 8.1. Sai: bắt giữ ByteBuf không retain

~~~java
final class BrokenAsyncHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private final java.util.concurrent.Executor worker;

    BrokenAsyncHandler(java.util.concurrent.Executor worker) {
        this.worker = worker;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        worker.execute(() -> {
            // SAI: msg có thể đã bị auto-release trước khi task chạy.
            useBytes(msg);
        });
    }

    private void useBytes(ByteBuf bytes) {
        System.out.println(bytes.readableBytes());
    }
}
~~~

### 8.2. An toàn hơn nếu payload nhỏ: copy ra dữ liệu độc lập

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        businessPool.execute(() -> {
            String result = doBusiness(snapshot); // Không giữ ByteBuf gốc.
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(result + "\n");
                }
            });
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        ctx.close();
    }
}
~~~

Đây là mảnh code minh họa: **businessPool** là executor có số thread và queue giới hạn, **doBusiness(byte[])** là hàm nghiệp vụ của ứng dụng. Copy có chi phí bộ nhớ/CPU nhưng ownership dễ lý giải: khi callback kết thúc, lớp nền release ByteBuf nguồn; **byte[] snapshot** là dữ liệu độc lập do task quản lý.

**Không nên copy vô hạn payload lớn** khi đang quá tải. Kiểm tra frame size, giới hạn outstanding work và quản lý timeout.

### 8.3. Retain khi cần giữ ByteBuf thay vì copy

Khi tránh copy dữ liệu lớn và có nhu cầu giữ ByteBuf, có thể tạo retained view:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf retained = msg.retainedDuplicate();
    try {
        businessPool.execute(() -> {
            try {
                // Chỉ truy cập retained khi reference còn hợp lệ.
                String result = processBytes(retained);
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(result + "\n");
                    }
                });
            } finally {
                retained.release(); // Task trả reference riêng.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        retained.release(); // Task chưa nhận việc, caller trả reference.
        ctx.close();
    }
}
~~~

**Bất biến cần có:** Nếu submit thành công, **task** chịu trách nhiệm release reference nó nhận trong **finally**. Nếu submit bị từ chối **trước khi task nhận quyền sở hữu**, handler phải release reference vừa retain. Không được để cả hai nhánh đều release cùng reference hoặc không nhánh nào release.

Đoạn code giả định **businessPool.execute** có semantics của executor thông thường: một khi chấp nhận nhiệm vụ, executor chịu trách nhiệm chạy nó; khi executor shutdown/huỷ nhiệm vụ tồn đọng, ứng dụng phải có chính sách hoàn tất và trả tài nguyên cho các nhiệm vụ chưa chạy. Nếu cần dừng có kiểm soát, hãy thiết kế task wrapper và cleanup khi hủy queue.

**Một lưu ý:** Không gọi **ByteBuf.release** sau khi một tác vụ đã chuyển chính ByteBuf đó sang outbound pipeline, vì lúc ấy ownership chuyển tiếp lần nữa. Ví dụ ở trên chỉ biến dữ liệu thành **String độc lập** rồi release ByteBuf trong task.

### Async không đồng nghĩa thread-safe

Các derived buffer có thể chia sẻ vùng nhớ vật lý. **Retain chỉ giữ memory sống, không tự tạo bản snapshot bất biến hoặc đồng bộ hóa thread**. Nếu bên nhận và bên gửi cùng sửa một vùng ByteBuf trên các thread khác nhau, vẫn có race dữ liệu. Khi cần kết quả ổn định, chọn copy hoặc áp dụng rõ quy tắc không ghi đồng thời và quyền truy cập độc quyền.

## 9. Trường hợp 6 — Gửi inbound ByteBuf ra outbound

Một TCP echo server muốn trả lại nguyên payload đã nhận. Có hai mẫu phổ biến, tùy loại handler inbound.

### 9.1. SimpleChannelInboundHandler có auto-release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class EchoAutoRelease
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Tạo ownership outbound vì lớp nền sẽ auto-release inbound.
        ctx.writeAndFlush(msg.retainedDuplicate())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

**retainedDuplicate()** tạo view có chỉ mục độc lập theo API và reference giữ hợp lệ cho thao tác gửi. Inbound auto-release reference ban đầu sau callback; outbound pipeline quản lý reference được chuyển qua write. Tất cả nhánh ghi thành công/thất bại phải kết thúc ownership qua cơ chế pipeline/transport.

### 9.2. ChannelInboundHandlerAdapter chuyển ownership trực tiếp

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelFutureListener;

final class EchoTransfer extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Không auto-release ở lớp nền; giao message cho outbound.
        ctx.writeAndFlush(msg)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Không release(msg) sau writeAndFlush.
    }
}
~~~

Ở đây handler nhận và **chuyển ownership của chính object đó sang outbound**, không cần retain chỉ để forward. Mẫu chỉ phù hợp với loại outbound message mà pipeline/transport biết xử lý; ví dụ ByteBuf TCP hợp lệ. Nếu outbound là String cần **StringEncoder** trên đường outbound tương ứng.

### 9.3. Một Future listener có nên release ByteBuf?

Thường **không**. Khi gọi **ctx.writeAndFlush(buf)**, ownership đã giao cho outbound pipeline; pipeline chịu trách nhiệm khi ghi hoặc gặp lỗi theo hợp đồng message. Ví dụ sai:

~~~java
ByteBuf outbound = msg.retainedDuplicate();
ctx.writeAndFlush(outbound).addListener(done -> {
    outbound.release(); // SAI: outbound đã nhận ownership này.
});
~~~

Listener dùng để quan sát **ChannelFuture**, cập nhật metric hoặc xử lý lỗi. Chỉ release trong listener khi bạn thật sự giữ **một reference riêng do retain cho nhu cầu khác**, và có kế hoạch cân bằng rõ ràng cho reference ấy.

## 10. Trường hợp 7 — Outbound handler nhận (msg, promise)

Trên outbound path, một **ChannelOutboundHandlerAdapter** nhận lời gọi:

~~~java
void write(ChannelHandlerContext ctx, Object msg,
           ChannelPromise promise) throws Exception;
~~~

**Promise** thông báo kết quả của một thao tác write gắn với Channel. Ownership và completion phải được xử lý **cùng lúc nhưng không lẫn nhau**.

| Nhánh xử lý | Ownership message | Promise |
| --- | --- | --- |
| **Forward: ctx.write(msg,promise)** | Chuyển tới outbound handler tiếp theo | Chuyển nguyên promise; tầng sau hoàn tất |
| **Reject trước khi forward** | Handler release message nếu reference-counted | Handler tryFailure(cause) |
| **Encode thành object mới** | Codec release input theo hợp đồng; output chuyển tiếp | Completion gắn với output/transport |
| **Thực hiện thao tác riêng** | Tự đảm bảo dọn resources | Chỉ hoàn tất sau khi thao tác thật kết thúc |

Ví dụ guard từ chối ByteBuf lớn hơn giới hạn:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class OutboundSizeGuard extends ChannelOutboundHandlerAdapter {
    private final int maxBytes;

    OutboundSizeGuard(int maxBytes) {
        this.maxBytes = maxBytes;
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) {
        if (!(msg instanceof ByteBuf)) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(new IllegalArgumentException(
                "Expected ByteBuf"));
            return;
        }
        ByteBuf bytes = (ByteBuf) msg;
        int length = bytes.readableBytes(); // Đọc trước release.
        if (length > maxBytes) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(new IllegalArgumentException(
                "Outbound frame too large: " + length));
            return;
        }
        // Hợp lệ: giao message và promise gốc cho phần pipeline phía trước.
        ctx.write(msg, promise);
    }
}
~~~

**Không viết đoạn sau:**

~~~java
ctx.write(msg, promise);
promise.setSuccess(); // SAI: transport chưa chắc đã ghi xong.
ReferenceCountUtil.release(msg); // SAI: đã chuyển ownership.
~~~

Sau khi forward, handler không còn quyền tự đặt kết quả thành công hay tự release reference đã chuyển. **trySuccess/setSuccess** quá sớm tạo ra trạng thái thành công giả và có thể che lỗi ghi phát sinh sau đó.

### MessageToMessageEncoder có auto-release input

**MessageToMessageEncoder<I>** thường tự release input sau khi encode, tương tự MessageToMessageDecoder. Nếu một encoder muốn phát lại **chính ByteBuf đầu vào** hoặc một view cùng vùng nhớ, nó phải retain một ownership hợp lệ:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageEncoder;
import java.util.List;

final class HeaderEncoder extends MessageToMessageEncoder<ByteBuf> {
    @Override
    protected void encode(ChannelHandlerContext ctx, ByteBuf msg,
                          List<Object> out) {
        ByteBuf header = ctx.alloc().buffer(Integer.BYTES);
        header.writeInt(msg.readableBytes());
        out.add(header);                // Output mới: ownership cho pipeline.
        out.add(msg.retainedDuplicate()); // Output view có retain.
        // Framework tự release input msg sau khi encode.
    }
}
~~~

Encoder minh họa có thể tạo **hai ByteBuf output** cho một request write: một header và một payload. Không mặc nhiên có một ByteBuf duy nhất tương ứng một frame logic. Trong production, cần kiểm soát kích thước, lỗi cấp phát và đường cleanup khi encoder ném exception trong quá trình tạo nhiều output; ưu tiên handler codec đã được Netty cung cấp nếu phù hợp.

## 11. ByteBufHolder: release container hay release content?

Một số message Netty **không trực tiếp là ByteBuf**, mà là **ByteBufHolder** chứa ByteBuf. Ví dụ:

- **DatagramPacket** của UDP.
- Một số message **HTTP** như HttpContent, FullHttpRequest theo loại API cụ thể.
- Những loại application wrapper triển khai ByteBufHolder.

**ByteBufHolder** triển khai ReferenceCounted và thường **ủy quyền vòng đời cho nội dung ByteBuf**. Khi inbound handler sở hữu packet, thông thường phải **release packet (holder)** hoặc để SimpleChannelInboundHandler tự release, **không release thêm packet.content() riêng lần nữa**.

Ví dụ UDP handler trả lại chính payload cho địa chỉ người gửi:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

final class DatagramEcho
        extends SimpleChannelInboundHandler<DatagramPacket> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        ByteBuf payloadForReply = packet.content().retainedDuplicate();
        DatagramPacket response =
            new DatagramPacket(payloadForReply, packet.sender());
        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        // SimpleChannelInboundHandler auto-release inbound packet.
        // Outbound pipeline quản lý ownership response.
    }
}
~~~

Ở đây dữ liệu response **dùng chung bộ nhớ** với content của packet inbound nhưng có reference giữ hợp lệ. Handler không tự release response ngay sau writeAndFlush. Nếu response không còn nhu cầu dùng sau đó, transport sẽ dọn theo semantics của outbound pipeline.

**Một UDP writeFuture success không chứng minh datagram đã đến peer.** Chuyện delivery và ACK ở tầng giao thức tách biệt với ownership của DatagramPacket.

### Quy tắc tránh double release với holder

~~~java
ReferenceCountUtil.release(packet);
// Không gọi thêm packet.content().release() cho cùng ownership.
~~~

Nếu ứng dụng cố tình **retain riêng content** và lưu lại sau khi packet được release, khi xong phải release **reference riêng đã retain**. Không release holder và content như hai tài nguyên hoàn toàn không liên quan.

## 12. derived buffer: shared memory không đồng nghĩa shared ownership đơn giản

Netty có các API tạo view trên cùng dữ liệu:

| API | Di chuyển chỉ mục của buffer nguồn? | Cấp bộ nhớ payload mới? | Ownership cần chú ý |
| --- | --- | --- | --- |
| **slice(index,length)** | Không | Không | Không tự retain |
| **readSlice(length)** | Có, readerIndex tăng | Không | Không tự retain |
| **duplicate()** | Không | Không | Không tự retain |
| **retainedSlice(index,length)** | Không | Không | Giữ reference hợp lệ cho view |
| **readRetainedSlice(length)** | Có, readerIndex tăng | Không | Giữ reference hợp lệ cho view |
| **retainedDuplicate()** | Không | Không | Giữ reference hợp lệ cho view |
| **copy(...)** | Thường không với overload index/length | Có, copy dữ liệu | ByteBuf mới cần release độc lập |

**Không dùng slice hoặc duplicate không retain** để lưu vào queue sẽ xử lý sau khi parent có thể bị release. Ngược lại, không cần retain một view chỉ dùng ngay trong callback khi đã bảo đảm parent còn sống và không chuyển ownership ra ngoài.

### Ví dụ ownership qua retainedSlice

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "HEADERPAYLOAD", StandardCharsets.UTF_8);
ByteBuf payload = null;
try {
    payload = parent.retainedSlice(6, 7);
    // Tại đây payload có reference giữ hợp lệ.
    System.out.println(payload.toString(StandardCharsets.UTF_8));
} finally {
    parent.release();
    if (payload != null) {
        payload.release();
    }
}
~~~

**HEADER** dài 6 byte và **PAYLOAD** dài 7 byte. Cả parent và derived view được release một lần theo ownership riêng của ví dụ. Các implementation khác nhau có thể tổ chức bộ đếm reference qua parent/view khác nhau, vì vậy **không nên dùng refCnt của từng object để đo số người dùng chỉ bằng suy luận về class nội bộ**; hãy theo đúng hợp đồng retain/release.

### clear, readerIndex và release không giống nhau

- **readerIndex(...)**, **writerIndex(...)**, **clear()**, **discardReadBytes()** thay đổi **trạng thái đọc/ghi logic**, không trả quyền sở hữu reference.
- **release()** giảm **reference count**; khi tài nguyên được giải phóng thì object không còn hợp lệ.
- **retainedSlice()** không copy payload; nếu các thread/handler sửa cùng vùng nhớ, dữ liệu vẫn có thể bị thay đổi.

Không dùng **clear()** như một phép giải phóng buffer, và không dùng **release()** như thao tác “đọc xong một frame nhưng còn cần ByteBuf”.

## 13. Pipeline mẫu: đánh dấu ownership ở từng đoạn

Xét server nhận frame TCP có length field 4 byte, xử lý payload là String và trả **ACK**:

~~~text
TCP socket
  |
  v
[1] Transport đưa ByteBuf vào pipeline
  |   owner hiện tại: pipeline inbound
  v
[2] InboundByteMeter
  |   chỉ mượn để đo -> fireChannelRead
  |   ownership chuyển tiếp, không release
  v
[3] LengthPayloadDecoder
  |   giữ/cumulate bytes thô
  |   khi đủ -> readRetainedSlice tạo frame có retain
  |   decoder quản lý buffer gốc
  v
[4] StringDecoder
  |   biến frame ByteBuf -> String
  |   decoder quản lý release frame nguồn
  v
[5] BusinessHandler<String>
  |   tiêu thụ String (không có Netty refCnt)
  |   tạo String response mới
  v
[6] StringEncoder (outbound)
  |   String -> ByteBuf mới
  |   message output chuyển sang transport
  v
[7] Transport xử lý write/flush
      hoàn tất ChannelPromise và dọn outbound ByteBuf
~~~

### Một bảng review bắt buộc với code phức tạp

| Đoạn | Input | Ai quản lý input sau bước đó? | Output | Ai quản lý output? |
| --- | --- | --- | --- | --- |
| Transport → observer | ByteBuf raw | Observer chỉ chuyển tiếp; bước kế tiếp chịu trách nhiệm | Cùng ByteBuf | Inbound tiếp theo |
| Observer → frame decoder | ByteBuf raw | Decoder/cumulation | 0..N frame ByteBuf | Downstream nhận từng frame |
| Frame → String decoder | Frame ByteBuf | Decoder giải phóng theo hợp đồng | String | Business handler |
| Business → encoder | String | Không cần Netty refCnt | ByteBuf response | Outbound pipeline |
| Encoder → transport | ByteBuf | Transport/channel xử lý sau write | Byte trên socket | Kernel/mạng; không liên quan refCnt trong JVM |

Trong code review, nên bổ sung các cột **“có autoRelease?”**, **“có retain?”**, **“có async boundary?”**, **“failure path release ở đâu?”** và **“ownership kết thúc thế nào?”**. Đối với một pipeline nhiều codec, đây là công cụ đơn giản để tìm leak trước khi chạy.

### Bẫy khi thay thế một message

Một validator tạo **một ByteBuf mới** để thay cho input rồi forward. Nếu input cũ không được chuyển tiếp và không có handler/framework autoRelease giúp dọn, validator **phải release input cũ**; đồng thời output mới phải được bàn giao ownership đúng:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ReferenceCountUtil.release(msg);
        return;
    }
    ByteBuf input = (ByteBuf) msg;
    ByteBuf normalized = null;
    try {
        normalized = ctx.alloc().buffer(input.readableBytes());
        normalized.writeBytes(
            input, input.readerIndex(), input.readableBytes());
        ByteBuf forwarded = normalized;
        normalized = null; // Đánh dấu chuyển ownership TRƯỚC khi gọi downstream.
        ctx.fireChannelRead(forwarded);
    } finally {
        ReferenceCountUtil.release(input); // Input cũ không forward.
        if (normalized != null) {
            normalized.release(); // Nếu thất bại trước khi transfer.
        }
    }
}
~~~

Ví dụ trên giả định handler này **thật sự sở hữu input**, và lời gọi **ctx.fireChannelRead(forwarded)** chuyển ownership cho downstream. Việc đặt **normalized = null trước lời gọi downstream** rất quan trọng: downstream có thể giải phóng output rồi ném exception ngay trong lời gọi; khi đó finally không được release lại output đã chuyển. Khi triển khai production, cần xử lý đúng các trường hợp lỗi, không làm rơi exception và tránh cấp phát/copy lớn không giới hạn.

## 14. Kiểm thử ownership với EmbeddedChannel

**EmbeddedChannel** thực thi pipeline trong bộ nhớ, cho phép kiểm tra dữ liệu vào/ra và **refCnt** sau các nhánh xử lý. Nó không mở TCP socket thật, nhưng phù hợp để phát hiện **double release, leak và lỗi chuyển giao buffer** ở mức handler.

### 14.1. Test forward và consume

**OwnershipForwardTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

class OwnershipForwardTest {
    @Test
    void forwardedByteBufIsReleasedByFinalConsumer() {
        AtomicInteger count = new AtomicInteger();
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    ctx.fireChannelRead(msg); // Chuyển ownership.
                }
            },
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertEquals("PING",
                        msg.toString(StandardCharsets.UTF_8));
                    count.incrementAndGet();
                    // Lớp nền sẽ auto-release input.
                }
            }
        );
        ByteBuf input = Unpooled.copiedBuffer(
            "PING", StandardCharsets.UTF_8);
        try {
            channel.writeInbound(input);
            assertEquals(1, count.get());
            assertEquals(0, input.refCnt());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Điều test chứng minh:** Handler đầu tiên chỉ forward. Handler cuối consume và auto-release. Nếu handler đầu tiên release thêm sau khi forward, test có thể ném lỗi reference count hoặc gây hành vi không đúng.

### 14.2. Test drop và release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OwnershipDropTest {
    @Test
    void droppedMessageHasNoDownstreamOwner() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    ReferenceCountUtil.release(msg);
                    // Không fireChannelRead: message đã bị drop.
                }
            }
        );
        ByteBuf input = Unpooled.buffer(1, 1).writeByte(42);
        try {
            channel.writeInbound(input);
            assertEquals(0, input.refCnt());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Một test tương tự nên được viết cho **validator reject** và **outbound failure**. Mỗi nhánh không forward phải chứng minh **không còn reference bị bỏ quên**.

### 14.3. Test echo khi inbound auto-release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class OwnershipEchoTest {
    @Test
    void retainedEchoSurvivesInboundAutoRelease() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new EchoAutoRelease());
        ByteBuf inbound = Unpooled.copiedBuffer(
            "ECHO", StandardCharsets.UTF_8);
        ByteBuf outbound = null;
        try {
            channel.writeInbound(inbound);
            outbound = channel.readOutbound();
            assertNotNull(outbound);
            assertEquals("ECHO",
                outbound.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (outbound != null) {
                outbound.release(); // Test sở hữu object đã readOutbound.
            }
            channel.finishAndReleaseAll();
        }
        assertEquals(0, inbound.refCnt());
    }
}
~~~

Trong test này, **EchoAutoRelease** phải tạo retainedDuplicate vì inbound base class tự release message. Test nhận outbound ByteBuf từ **readOutbound()**, nên chính test phải release nó.

### 14.4. Test từ chối outbound và hoàn tất Promise

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OwnershipOutboundTest {
    @Test
    void rejectedWriteReleasesBufferAndFailsFuture() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new OutboundSizeGuard(2));
        ByteBuf outbound = Unpooled.buffer(3, 3);
        outbound.writeBytes(new byte[] {1, 2, 3});
        try {
            ChannelFuture future = channel.writeAndFlush(outbound);
            channel.runPendingTasks();
            assertTrue(future.isDone());
            assertFalse(future.isSuccess());
            assertTrue(future.cause()
                instanceof IllegalArgumentException);
            assertEquals(0, outbound.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void successfulForwardLeavesReleaseToFinalOwner() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new OutboundSizeGuard(4));
        ByteBuf input = Unpooled.buffer(2, 2);
        input.writeBytes(new byte[] {9, 8});
        ByteBuf output = null;
        try {
            ChannelFuture future = channel.writeAndFlush(input);
            channel.runPendingTasks();
            assertTrue(future.isSuccess());
            output = channel.readOutbound();
            assertNotNull(output);
            assertEquals(2, output.readableBytes());
        } finally {
            if (output != null) {
                output.release();
            }
            channel.finishAndReleaseAll();
        }
        assertEquals(0, input.refCnt());
    }
}
~~~

**Lưu ý khi đọc kết quả:** Future của EmbeddedChannel có thể hoàn tất ngay trong bộ nhớ. Test chứng minh hợp đồng ownership và completion của handler, **không chứng minh peer đã nhận byte qua TCP/UDP**. Một bài kiểm thử tích hợp phải dùng socket thật khi cần xác minh transport, TLS, close hoặc backpressure.

## 15. Leak detection: giúp phát hiện, không thay thế ownership review

Netty cung cấp cơ chế **ResourceLeakDetector** để giúp phát hiện **ByteBuf không được release đúng**. Khi bật mức giám sát phù hợp trong môi trường kiểm thử, Netty có thể ghi cảnh báo dạng **LEAK: ByteBuf.release() was not called before it's garbage-collected**.

Điều cần hiểu:

- Leak detector **có thể sampling**, không phải mọi leak đều hiện ra ngay.
- Một object vẫn được tham chiếu trong queue không trở thành đối tượng GC, nhưng vẫn có thể là **retention/memory leak về mặt hệ thống**.
- Stack trace trong cảnh báo là chỉ dẫn tìm đường cấp phát/sử dụng; không tự chứng minh handler nào cuối cùng sở hữu message.
- Mức theo dõi chi tiết có **overhead**, không bật vô điều kiện ở production tải cao.

Ví dụ tùy chọn JVM thường dùng khi chạy test:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

**paranoid** phù hợp để tìm leak trong bài test có kiểm soát; không phải mặc định khuyến nghị cho hệ thống tải lớn. Nên chạy test với dữ liệu nhiều nhánh (success, reject, timeout, exception, close), kết hợp metric **direct memory, allocator, pending queue và số Channel**.

### Một quy trình điều tra leak có hệ thống

1. Xác định **loại message** bị giữ: ByteBuf raw, frame derived, DatagramPacket, HttpContent hay outbound buffer.
2. Vẽ **đường handler thực tế** cho message đó; lưu ý **ctx.writeAndFlush** đi từ context hiện tại ngược về HeadContext.
3. Ghi nhận **mỗi nơi retain** và **mỗi nơi release**; có nhánh exception, timeout, task bị reject hay Channel đóng giữa chừng không?
4. Kiểm tra decoder có tạo **slice** rồi xuất ra downstream khi input đã bị auto-release hay không.
5. Dùng EmbeddedChannel để cô lập handler và assert **refCnt=0 khi vòng đời đã kết thúc**.
6. Khi unit test đạt, chạy integration test với socket thật, client chậm, nhiều kết nối, TLS và tình huống shutdown.

**Không “vá leak” bằng cách gọi release ở nhiều nơi hơn một cách ngẫu nhiên.** Một release đặt sai có thể biến memory leak thành use-after-release hoặc double release nguy hiểm hơn.

## 16. Backpressure, EventLoop và lifecycle ảnh hưởng ownership như thế nào?

### Khi peer đọc chậm

Một TCP Channel có thể sinh response nhanh hơn peer nhận. Khi đó outbound pending queue giữ nhiều ByteBuf, ChannelPromise và listener. Về mặt reference counting, message **chưa được giải phóng vì vẫn đang được pipeline/queue sở hữu**. Đây có thể là hành vi hợp lệ trong thời gian ngắn, nhưng trở thành vấn đề tài nguyên nếu queue tăng không giới hạn.

Vì vậy cần:

- Giới hạn **số message và tổng byte pending** ở tầng ứng dụng.
- Quan sát **Channel.isWritable()**, **WriteBufferWaterMark** và **channelWritabilityChanged(...)**.
- Giảm nguồn phát, từ chối hoặc đóng Channel quá tải theo policy.
- Có timeout/deadline, xử lý write failure và giải phóng task/queue do ứng dụng tự quản lý.

**Thêm release cho ByteBuf đang thuộc outbound queue** không phải giải pháp backpressure: bạn sẽ làm invalid memory của một thao tác chưa hoàn tất.

### Khi handler offload công việc

Nếu handler muốn giữ ByteBuf đến khi task trong business executor chạy xong, nó phải **retain/copy** hợp lệ trước khi callback inbound kết thúc. Nếu task bị từ chối, timeout hoặc canceled, phải có cơ chế cleanup. Tăng số EventLoop không giải quyết được queue công việc không giới hạn.

### Khi Channel đóng

Đóng Channel có thể làm những write pending thất bại và dẫn đến cleanup theo hợp đồng transport. Nhưng application có thể vẫn giữ **ByteBuf trong Map, List, queue hoặc future nghiệp vụ**. Netty không thể giải phóng reference riêng mà ứng dụng đã retain rồi quên release.

Thiết kế shutdown cần xét:

1. Ngừng nhận request mới/stop reads theo policy.
2. Drain hoặc reject công việc đang chờ với deadline.
3. Hoàn tất các promise/future nghiệp vụ cần thiết.
4. Release **mọi ByteBuf do application sở hữu** còn nằm trong queue/cache.
5. Đóng Channel và shutdown EventLoopGroup/business executor đúng thứ tự.

### Khi có TLS

**SslHandler** nằm trong child pipeline để giải mã ciphertext và mã hóa plaintext. Handler này quản lý các ByteBuf nội bộ theo hợp đồng của nó. Business handler thường thấy dữ liệu plaintext **sau SslHandler**, nhưng ownership vẫn theo quy tắc: forward thì không release, consume thì release hoặc để base class auto-release, offload thì retain/copy.

**TCP connectFuture success** không có nghĩa **TLS handshake success**. ChannelFuture chỉ phản ánh thao tác tương ứng, không liên quan việc quyết định handler nào release ByteBuf.

## 17. Checklist review ownership theo từng đoạn Pipeline

Trước khi merge code, với **mỗi handler nhận ByteBuf/ByteBufHolder**, trả lời:

| Câu hỏi | Nếu câu trả lời là “có” | Việc cần kiểm tra |
| --- | --- | --- |
| Handler chỉ quan sát? | Có | Có gọi fireChannelRead và **không release** không? |
| Handler tiêu thụ/drop? | Có | Có **release** ownership hiện tại (hoặc auto-release) ở mọi nhánh không? |
| Handler tạo output mới? | Có | Input cũ được dọn, output mới có owner rõ ràng không? |
| Output là slice/duplicate? | Có | Có cần retained view để tồn tại sau input release không? |
| Handler thuộc SimpleChannelInboundHandler? | Có | Có tính autoRelease=true vào phép cân bằng refCnt không? |
| Handler thuộc MessageToMessageDecoder/Encoder? | Có | Có tính auto-release input khi xuất output dùng chung memory không? |
| Có async boundary? | Có | Có retain/copy trước callback return và release khi task kết thúc/rejected không? |
| Có outbound write? | Có | Có chuyển ownership và promise, tránh release/setSuccess sớm không? |
| Có ByteBufHolder? | Có | Đã release holder đúng một lần, tránh release content thêm không? |
| Có nhánh lỗi/timeout/shutdown? | Có | Queue/task/cache còn giữ reference nào chưa được trả không? |

**Một quy tắc dễ nhớ:** *Tại mỗi bước, hoặc chuyển trách nhiệm đi, hoặc giữ một reference có thể giải phóng về sau, hoặc kết thúc ownership ngay tại đó. Không được bỏ trống người chịu trách nhiệm.*

## 18. Bài tập thực hành

### Bài tập A — Vẽ ownership qua pipeline

Cho pipeline:

~~~text
Head -> RawLogger -> LengthFieldBasedFrameDecoder
  -> AuthValidator -> BusinessHandler -> Tail
~~~

RawLogger gọi fireChannelRead, decoder trả ByteBuf frame, AuthValidator có hai nhánh valid/reject, BusinessHandler là SimpleChannelInboundHandler<ByteBuf>. Hãy lập bảng **owner trước/owner sau** tại từng bước. Nhánh reject phải giải phóng ở đâu? BusinessHandler có cần tự release inbound không?

### Bài tập B — Sửa lỗi vừa forward vừa release

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg);
}
~~~

Chỉ ra đường ownership nào bị vi phạm. Sửa code và viết EmbeddedChannel test với một SimpleChannelInboundHandler downstream, xác minh ByteBuf về refCnt=0 đúng một lần sau khi tiêu thụ.

### Bài tập C — SimpleChannelInboundHandler forward dữ liệu

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg);
}
~~~

Vì sao đoạn này nguy hiểm khi autoRelease=true? Sửa bằng retained ownership, sau đó viết test để downstream có thể đọc message và giải phóng hợp lệ.

### Bài tập D — Queue xử lý bất đồng bộ

Một handler nhận ByteBuf rồi submit sang executor có giới hạn. Hãy viết ba đường cleanup:

1. Task được chấp nhận và xử lý thành công.
2. Executor từ chối task vì queue đầy.
3. Channel đóng và nhiệm vụ trong queue bị hủy trước khi chạy.

Mỗi nhánh phải có một bên trả reference giữ lại. Giải thích khi nào copy sang byte[] dễ an toàn hơn retainedDuplicate.

### Bài tập E — UDP DatagramPacket

Viết một SimpleChannelInboundHandler<DatagramPacket> trả lại payload cho sender. Cho biết vì sao phải retain content khi tạo packet outbound, vì sao inbound packet auto-release và vì sao **không release cả packet và packet.content()** cho cùng reference.

### Bài tập F — Encoder sinh nhiều output

Một MessageToMessageEncoder<ByteBuf> muốn thêm header 4 byte rồi gửi payload mà không copy. Hãy tạo hai output: header mới và payload.retainedDuplicate(). Giải thích vì sao không được **out.add(msg)** trần khi framework auto-release input, và vì sao một frame logic có thể sinh hai outbound ByteBuf.

### Bài tập G — Leak dưới backpressure

Một TCP server có 10.000 Channel, một số client ngừng đọc; outbound buffer và số pending write tăng. Hãy phân biệt:

- ByteBuf đang được Netty queue sở hữu hợp lệ.
- ByteBuf do ứng dụng retain rồi bỏ quên trong business queue.
- ByteBuf đã bị release nhưng callback còn giữ tham chiếu cũ.

Thiết kế metric và giới hạn queue để giảm memory, thay vì release trực tiếp vùng nhớ của các write chưa hoàn tất.

### Câu hỏi tự kiểm tra

1. Reference count có tự cho biết handler nào đang sở hữu ByteBuf không?
2. Sau **ctx.fireChannelRead(msg)**, handler hiện tại có nên release cùng reference không?
3. Handler drop ByteBuf mà không forward phải làm gì?
4. SimpleChannelInboundHandler có autoRelease mặc định như thế nào?
5. Vì sao một SimpleChannelInboundHandler forward ByteBuf cần retain khi autoRelease=true?
6. Khi MessageToMessageDecoder trả lại chính ByteBuf input, nguy cơ gì xuất hiện?
7. readRetainedSlice khác readSlice ở điểm nào về ownership?
8. Khi offload sang worker pool, lúc nào retain, lúc nào release?
9. Khi pool từ chối task sau khi handler retain ByteBuf, ai release reference?
10. Inbound ByteBuf được chuyển sang outbound bằng writeAndFlush có nên release trong listener không?
11. Outbound handler reject message phải xử lý ByteBuf và ChannelPromise ra sao?
12. Vì sao DatagramPacket.content() không nên release thêm sau khi release holder cho cùng ownership?
13. EmbeddedChannel test phải release ByteBuf được readOutbound() trả về không?
14. clear()/readerIndex() có phải là thao tác giải phóng reference count không?
15. Vì sao client đọc chậm gây memory retention dù chương trình không bị lỗi reference counting?

**Tiêu chí hoàn thành:** Người học có thể chỉ ra **ai đang sở hữu message tại mỗi điểm trong pipeline**, nhận diện được các ranh giới chuyển ownership/retain/release, viết được handler forward, drop, transform, offload và outbound đúng nguyên tắc, và kiểm tra bằng EmbeddedChannel để tránh cả **leak** lẫn **double release**.

## 19. Tài liệu tham khảo

- **Netty 4.1 — ReferenceCounted:** https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html — hợp đồng retain/release và refCnt.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — slice, retainedSlice, retainedDuplicate và buffer ownership.
- **Netty 4.1 — ByteBufHolder:** https://netty.io/4.1/api/io/netty/buffer/ByteBufHolder.html — holder chứa ByteBuf và reference counting.
- **Netty 4.1 — ReferenceCountUtil:** https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html — release/retain cho message tổng quát.
- **Netty 4.1 — SimpleChannelInboundHandler:** https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html — autoRelease sau channelRead0.
- **Netty 4.1 — ByteToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html — cumulation và readRetainedSlice.
- **Netty 4.1 — MessageToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageDecoder.html — chuyển đổi và auto-release input.
- **Netty 4.1 — MessageToMessageEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html — encode với ownership của output.
- **Netty 4.1 — ChannelOutboundHandlerAdapter:** https://netty.io/4.1/api/io/netty/channel/ChannelOutboundHandlerAdapter.html — forwarding write và ChannelPromise.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử lifecycle của message không cần socket.
- **Netty Reference counted objects guide:** https://netty.io/wiki/reference-counted-objects.html — quy tắc owner, forward, release và derived buffers.
