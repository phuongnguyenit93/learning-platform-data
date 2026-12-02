# Leak detector và kiểm soát chi phí chẩn đoán

## 1. Vì sao Netty cần một cơ chế phát hiện rò rỉ riêng?

Trong chương **Quan sát hệ thống** của module **RUNTIME_NETWORK_ENGINE_NETTY**, việc đo độ trễ EventLoop, số kết nối, throughput và backlog mới phản ánh một phần sức khỏe của client/server bất đồng bộ. Netty còn sử dụng **ByteBuf** với cơ chế **reference counting** để quản lý bộ nhớ hiệu quả, đặc biệt với direct buffer và pooled allocator. Khi mã ứng dụng quên giải phóng một tham chiếu, bộ đệm có thể không được trả lại cho allocator như mong đợi, khiến bộ nhớ tăng dần trong khi request vẫn hoàn tất bình thường.

Một vài tình huống điển hình:

- Handler đọc một ByteBuf rồi không gọi release() và cũng không chuyển quyền sở hữu cho handler tiếp theo.
- Worker nhận ByteBuf đã retain(), nhưng gặp exception hoặc bị hủy trước khi release().
- Handler outbound tạo ByteBuf phản hồi rồi bỏ qua do Channel đóng, nhưng không xử lý ownership.
- Pipeline có nhiều nhánh lỗi hoặc timeout; nhánh thành công release đúng, nhánh lỗi thì không.
- Trong test, code lấy một ByteBuf từ EmbeddedChannel.readOutbound() nhưng không release sau khi kiểm tra.

**ResourceLeakDetector** của Netty giúp tìm dấu hiệu những đối tượng tham chiếu được cấp phát nhưng chưa được release đúng cách. Tuy nhiên, chẩn đoán chi tiết có chi phí: thu thập stack trace, ghi dấu lần truy cập, phát log và kiểm tra nhiều allocation hơn sẽ làm tăng CPU, bộ nhớ và độ trễ. Nhiệm vụ vận hành là **tìm lỗi mà không biến chẩn đoán thành nguồn quá tải mới**.

Kết thúc bài, người học có thể giải thích từng mức leak detection, bật chúng có kiểm soát, đọc log và lần theo nơi sở hữu ByteBuf; viết handler không rò rỉ; kiểm chứng với EmbeddedChannel; đồng thời đo chi phí của việc chẩn đoán trong hệ thống Netty.

## 2. Ôn lại vòng đời ByteBuf và quy tắc ownership

Mỗi ByteBuf có **refCnt()**. Một buffer mới thường bắt đầu với refCnt bằng 1. retain() tăng bộ đếm, release() giảm bộ đếm; khi tham chiếu cuối cùng được giải phóng, Netty có thể thu hồi vùng nhớ. Đọc/ghi khi refCnt đã về 0 có thể gây IllegalReferenceCountException.

~~~text
Allocator cấp ByteBuf (refCnt = 1)
        |
        +--> Handler A dùng xong và sở hữu cuối cùng
        |        -> release() -> refCnt = 0
        |
        +--> Handler A forward qua ctx.fireChannelRead(msg)
        |        -> quyền sở hữu chuyển cho tầng sau
        |        -> Handler A không release thêm
        |
        +--> Handler A cần giữ cho tác vụ async
                 -> retain() hoặc copy dữ liệu ra vùng sở hữu riêng
                 -> xác định ai release, trong mọi nhánh
~~~

| Tình huống | Ai có trách nhiệm cuối cùng? | Sai lầm thường gặp |
| --- | --- | --- |
| Handler chỉ đọc và tiêu thụ inbound ByteBuf | Handler nhận phải release | Quên release trong catch/return sớm |
| Handler forward message vào ctx.fireChannelRead(msg) | Handler kế tiếp theo hợp đồng pipeline | Handler cũ lại release dẫn tới double release |
| SimpleChannelInboundHandler với autoRelease mặc định | Handler cơ sở release inbound sau channelRead0 | Giữ inbound ByteBuf trong callback chạy sau |
| Tạo ByteBuf rồi gọi ctx.writeAndFlush(buf) | Quyền sở hữu được chuyển vào outbound pipeline | Vừa write rồi lại release thủ công |
| Tạo ByteBuf nhưng không chuyển đi vì lỗi | Code đang sở hữu buffer phải release | Bỏ qua buffer ở nhánh exception |
| Gọi retain() để giữ thêm một tham chiếu | Bên giữ thêm tham chiếu phải release tương ứng | Mỗi lần retry lại retain mà không có release cân bằng |
| Đọc inbound/outbound từ EmbeddedChannel | Test đang nhận ownership phải release | Chỉ gọi finishAndReleaseAll() mà quên buffer đã lấy ra |

**Không có quy tắc “luôn release tại mọi handler”.** Quy tắc đúng là mỗi tham chiếu có một chủ sở hữu và một đường giải phóng. Một handler chuyển message xuống pipeline cần tuân thủ hợp đồng chuyển ownership; chỉ release những tham chiếu mà chính nó giữ và chưa chuyển đi.

ByteBuf.slice() hoặc duplicate() thường tạo view chia sẻ cùng vùng nhớ và không tự tăng reference count. Khi cần lưu view sau khi buffer gốc được release, dùng retainedSlice()/retainedDuplicate() hoặc retain() theo quy ước, rồi release đúng cách. Copy tạo vùng nhớ riêng nhưng có chi phí sao chép. Với ByteBufHolder, cần kiểm tra vòng đời reference count của holder và content; release lặp lại cả hai có thể sai.

## 3. ResourceLeakDetector phát hiện được gì?

ResourceLeakDetector của Netty theo dõi một phần hoặc toàn bộ các tài nguyên thuộc những loại đã được tích hợp cơ chế tracking (điển hình là ByteBuf). Khi một tài nguyên đủ điều kiện bị garbage collector thu hồi về mặt reachability nhưng Netty không thấy thao tác release đúng, detector có thể phát một cảnh báo **LEAK** kèm vị trí cấp phát và, tùy mức, lịch sử truy cập gần đây.

Ba hệ quả quan trọng:

1. **Cảnh báo có thể đến muộn.** Leak detection phụ thuộc việc tài nguyên không còn reachable và quá trình dọn tham chiếu của JVM. Không phải cứ quên release một byte là log xuất hiện ngay lúc đó.
2. **Không có cảnh báo chưa chứng minh không có leak.** Ở chế độ sampling, allocation có lỗi có thể không nằm trong mẫu; một buffer vẫn còn bị giữ trong queue/map cũng chưa đến trạng thái GC có thể báo.
3. **Detector không phải trình đo tổng bộ nhớ.** Pooled allocator có thể giữ arena/chunk để tái sử dụng; direct memory cao có thể do buffer đang sống hợp lệ, pool cache, backlog, object giữ tham chiếu hoặc nguồn native memory khác.

Để xác định nguyên nhân thực tế, cần kết hợp log detector với **ownership review, bộ nhớ allocator, số task tồn đọng, độ trễ EventLoop và test lặp lại các nhánh lỗi**.

### 3.1. Các mức leak detection

| Mức | Hành vi chính | Chi phí tương đối | Cách dùng |
| --- | --- | --- | --- |
| **DISABLED** | Tắt kiểm tra leak | Thấp nhất | Chỉ khi đã cân nhắc nguy cơ mất tín hiệu chẩn đoán |
| **SIMPLE** | Theo dõi mẫu allocation và ghi cảnh báo cơ bản | Thấp | Mức mặc định thường gặp của Netty 4.x, phù hợp quan sát nền |
| **ADVANCED** | Theo dõi mẫu nhưng thu thập thêm bản ghi truy cập để tìm đường đi | Cao hơn SIMPLE | Điều tra giới hạn phạm vi/thời gian, có đo overhead |
| **PARANOID** | Theo dõi mọi allocation đủ điều kiện, lưu thông tin truy cập | Cao nhất, có thể rất lớn | Test và tái hiện lỗi trong môi trường kiểm soát |

Chi tiết sampling, số bản ghi truy cập và tên property có thể khác giữa các phiên bản Netty. Đối với Netty 4.1, SIMPLE thường lấy mẫu theo khoảng allocation thay vì theo dõi từng ByteBuf. **ADVANCED vẫn sử dụng sampling** và **PARANOID có thể tác động mạnh lên hiệu năng**. Không xem các mức này như một thang “bật càng cao càng tốt” cho production.

### 3.2. Bật detector từ khi khởi động

Ví dụ với ứng dụng Java đang dùng Netty 4.x:

~~~bash
# Quan sát nền với overhead thấp
java -Dio.netty.leakDetection.level=simple -jar app.jar

# Điều tra có lịch sử truy cập trên các allocation được lấy mẫu
java -Dio.netty.leakDetection.level=advanced -jar app.jar

# Tái hiện trong môi trường test hoặc trên một instance cô lập
java -Dio.netty.leakDetection.level=paranoid -jar app.jar
~~~

Thiết lập **trước khi khởi tạo và cấp phát ByteBuf** để có kết quả nhất quán. Mức detector là thiết lập ở cấp tiến trình/thư viện, không phải một lựa chọn tự động thay đổi riêng cho từng Channel hoặc request. Có API thay đổi mức trong chương trình:

~~~java
import io.netty.util.ResourceLeakDetector;

// Ví dụ chỉ gọi tại bootstrap của một test JVM riêng biệt.
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
~~~

Thay đổi cấu hình toàn cục trong lúc test khác hoặc request khác đang chạy có thể gây nhiễu kết quả. Với hệ thống production, ưu tiên khởi động một instance/canary riêng ở ADVANCED thay vì đổi mức bất ngờ giữa tải cao; giữ kế hoạch rollback nếu CPU, độ trễ hoặc lượng log tăng đáng kể.

## 4. Đọc và hiểu log LEAK

Một thông điệp mẫu có thể tương tự:

~~~text
ERROR io.netty.util.ResourceLeakDetector -
LEAK: ByteBuf.release() was not called before it's garbage-collected.
Recent access records:
  #1: ... handler.channelRead0(...)
Created at:
  ... allocator.buffer(...)
~~~

Nội dung và độ dài record thay đổi theo phiên bản, level, cấu hình logger và đường đi thực tế. Nếu thấy nhiều dòng giống nhau, đừng tự suy luận rằng mỗi dòng tương ứng chính xác với một ByteBuf rò rỉ: detector có thể lấy mẫu, giới hạn bản ghi hoặc khử trùng lặp một phần thông điệp.

Đọc log theo trình tự:

1. **Created at:** tìm nơi cấp phát ByteBuf. Đây là vị trí cấp phát, **không nhất thiết là nơi gây lỗi**; ownership có thể đã chuyển qua nhiều handler.
2. **Recent access records:** tìm những nơi buffer được touch(), retain() hoặc dùng; dựng đường đi thực tế và xác định bước nhận ownership cuối cùng.
3. **Đường xử lý bất thường:** kiểm tra exception, timeout, client disconnect, queue rejection, handler removed và shutdown.
4. **Điểm cần release:** đối chiếu nhánh forward/write với nhánh consume/drop; xác định chính xác tham chiếu nào chưa được giải phóng.
5. **Kiểm chứng:** tạo test tái hiện để thấy refCnt và các phản hồi đúng, sau đó quan sát allocator và leak log qua nhiều vòng chạy phù hợp.

Ở ADVANCED/PARANOID, có thể gắn dấu vết bằng **touch(Object hint)** tại những ranh giới ownership:

~~~java
// Trong một handler đang sở hữu msg.
msg.touch("after-protocol-decode");

// Ngay trước khi bàn giao sang handler tiếp theo:
msg.touch("handoff-to-business-handler");
ctx.fireChannelRead(msg);
// Ownership đã chuyển đi; không release(msg) tại đây.
~~~

Hint nên là nhãn ngắn, ổn định theo bước xử lý, ví dụ tên handler hoặc loại hành động. Không đặt token, password, payload, email hay thông tin cá nhân vào hint: chúng có thể xuất hiện trong log detector. **touch() chỉ bổ sung dấu vết chẩn đoán; nó không thay thế retain()/release().**

## 5. Chẩn đoán chính xác nhánh nào đang sở hữu ByteBuf

### 5.1. Handler tiêu thụ inbound bằng SimpleChannelInboundHandler

Trong ví dụ giao thức TCP, mỗi frame đã được decoder tách thành ByteBuf chứa đúng 4 byte. Handler xử lý nhanh trên EventLoop rồi gửi kết quả với ByteBuf **mới**. Lớp SimpleChannelInboundHandler tự release inbound sau khi channelRead0 trả về (theo autoRelease mặc định).

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class IncrementHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
        inbound.touch("increment-inbound");
        if (inbound.readableBytes() != 4) {
            ctx.close();
            return; // Base class sẽ release inbound.
        }

        int value = inbound.readInt();
        ByteBuf outbound = ctx.alloc().buffer(4);
        outbound.writeInt(value + 1);
        ctx.writeAndFlush(outbound)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        // Outbound được bàn giao cho Netty khi writeAndFlush;
        // không release(outbound) lần nữa ở đây.
    }
}
~~~

Đoạn này minh họa ownership của hai buffer riêng biệt. Nếu cần xử lý lỗi **trước khi bàn giao** outbound, code còn sở hữu ByteBuf phải release nó; nếu đã bàn giao, không tự release một lần nữa. Trong pipeline thực, ghi message có thể được handler outbound khác giữ lại; handler đó chịu trách nhiệm forward hoặc release đúng hợp đồng.

### 5.2. Handler thủ công: consume hoặc forward

Với ChannelInboundHandlerAdapter, Netty không tự release message thay bạn. Nếu handler **tiêu thụ**, dùng finally:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ConsumeHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            handleQuickly(msg); // Ví dụ xử lý ngắn, không giữ msg.
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

Nếu nhiệm vụ là **chỉ kiểm tra rồi chuyển tiếp**, chọn đúng một nhánh:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldForward(msg)) {
        ctx.fireChannelRead(msg); // Chuyển ownership xuống pipeline.
        return;
    }
    ReferenceCountUtil.release(msg); // Chỉ release khi quyết định drop.
}
~~~

Ví dụ thứ hai giả định shouldForward không ném exception; trong code production, nhánh validation lỗi cần xử lý ownership bằng cấu trúc try/finally thích hợp. Không chạy release(msg) sau ctx.fireChannelRead(msg), vì handler nhận sau có thể đã release hoặc đang sử dụng message.

## 6. Tác vụ bất đồng bộ: không giữ ByteBuf quá vòng đời handler

Offload I/O blocking hoặc tính toán dài khỏi EventLoop giúp bảo vệ khả năng phản hồi mạng, nhưng tạo thêm ranh giới ownership. Ví dụ sai:

~~~java
// Ví dụ SAI trong SimpleChannelInboundHandler<ByteBuf>.
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    executor.execute(() -> process(msg));
    // channelRead0 trả về -> inbound bị auto-release.
    // Worker có thể đọc dữ liệu không còn hợp lệ.
}
~~~

Mô hình an toàn và đơn giản hơn: **giới hạn kích thước, copy thành DTO/byte[] sở hữu riêng ngay trên EventLoop**, rồi submit công việc nặng vào pool có hàng đợi hữu hạn.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class SafeOffloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private static final int MAX_BYTES = 64 * 1024;
    private final Executor businessPool;

    public SafeOffloadHandler(Executor businessPool) {
        this.businessPool = businessPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
        int n = inbound.readableBytes();
        if (n > MAX_BYTES) {
            ctx.close();
            return;
        }

        // Độc lập với ByteBuf auto-release của handler.
        byte[] payload = new byte[n];
        inbound.getBytes(inbound.readerIndex(), payload);
        try {
            businessPool.execute(() -> {
                try {
                    int answer = computeOutsideEventLoop(payload);
                    ctx.channel().eventLoop().execute(() -> {
                        if (!ctx.channel().isActive()) return;
                        ByteBuf response = ctx.alloc().buffer(4);
                        response.writeInt(answer);
                        ctx.writeAndFlush(response);
                    });
                } catch (RuntimeException ex) {
                    // Ghi lỗi theo request ID và chính sách hệ thống.
                    // Không chuyển trả exception nhạy cảm cho client.
                }
            });
        } catch (RejectedExecutionException busy) {
            // Pool hữu hạn đang đầy; trả trạng thái quá tải thích hợp.
            ctx.close();
        }
    }

    private int computeOutsideEventLoop(byte[] bytes) {
        return bytes.length; // Thay bằng nghiệp vụ nặng thật.
    }
}
~~~

Đây là **ví dụ về ownership và việc chuyển luồng**, chưa xử lý đầy đủ timeout, correlation ID, thứ tự response, cancellation và callback khi EventLoop shutdown. Trong ứng dụng thực, bổ sung deadline/request generation, xử lý lỗi ghi và đảm bảo response tối đa một lần. Nếu eventLoop.execute() bị từ chối khi shutdown, không để tài nguyên của task bị giữ vô hạn.

Nếu muốn tránh copy và truyền ByteBuf sang worker, gọi retain() **trước khi** handler tự release rồi dùng finally trong worker để release tham chiếu đã giữ; riêng nhánh submit bị từ chối phải tự release ngay. Phải quản lý cả những task đã vào queue nhưng bị shutdownNow() lấy ra mà chưa chạy. Điều này thường phức tạp hơn và dễ rò rỉ hơn việc truyền dữ liệu bất biến đã copy.

## 7. Leak detector không thay cho chỉ số bộ nhớ

Khi một hệ thống báo **direct memory tăng**, trước khi kết luận là reference-count leak cần phân biệt:

| Hiện tượng | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Thiếu release | Có cảnh báo LEAK hoặc refCnt còn dương sau khi ownership đáng lẽ kết thúc | Truy đường handler, kiểm tra nhánh lỗi và refCnt |
| Buffer đang được giữ hợp lệ | Hàng đợi outbound, pending requests hoặc channel backlog tăng | Đo queue/inflight, backpressure, giới hạn bộ nhớ |
| Pool giữ bộ nhớ để tái sử dụng | Throughput đã giảm nhưng allocator không trả ngay mọi chunk cho OS | Quan sát allocator arena/cache, đo ở trạng thái tải ổn định |
| Tăng object trên heap khi parse | Heap/GC tăng trong khi ByteBuf detector không báo | Profile object và parser, đặt giới hạn dữ liệu |
| Native memory từ thành phần khác | Process RSS tăng nhưng metric allocator Netty không giải thích hết | Kiểm tra JVM/native tracking, TLS, JNI và thư viện khác |

Với pooled allocator, có thể thu thập chỉ số tham khảo:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocatorMetric metric =
        PooledByteBufAllocator.DEFAULT.metric();
long directBytes = metric.usedDirectMemory();
long heapBytes = metric.usedHeapMemory();

// Xuất ra metrics backend bằng gauge/collector của ứng dụng.
// Các giá trị chỉ phản ánh allocator này, không phải mọi native memory.
~~~

**Phải quan sát allocator thực sự được sử dụng.** Nếu server cấu hình một allocator riêng cho từng nhóm Channel, đo mỗi PooledByteBufAllocator.DEFAULT là chưa đủ. Giá trị usedDirectMemory phản ánh cách allocator thống kê bộ nhớ của nó, không khẳng định từng byte đang bị rò rỉ hay đang được tham chiếu bởi request nào.

### 7.1. Các nhóm metric cần quan sát cùng nhau

| Nhóm | Chỉ số đề xuất | Điều có thể suy ra |
| --- | --- | --- |
| Bộ nhớ | usedDirectMemory, usedHeapMemory, process RSS, JVM heap/GC | Xu hướng bộ nhớ và chi phí allocator |
| Kết nối | activeChannels, số lần đóng bất thường | Bộ nhớ tăng có tương quan số Channel không |
| Luồng xử lý | EventLoop lag, worker active, queue depth | Leak có đi kèm tình trạng nghẽn xử lý không |
| Outbound | pending write bytes, channel.isWritable(), số client chậm | Buffer có bị giữ lại hợp lệ vì backpressure không |
| Chẩn đoán | số LEAK log, log rate, allocation rate, thời gian capture trace | Tác động của chính leak detection |
| Nghiệp vụ | request latency p95/p99, timeout, lỗi 5xx, drop/retry | Chẩn đoán có ảnh hưởng chất lượng phục vụ không |

Không dùng raw requestId, userId hoặc stack trace làm **nhãn metric** vì cardinality quá lớn. Log chi tiết nên có rate limit và chính sách bảo mật; còn metric nên tổng hợp theo mức detector, loại buffer, service/instance hoặc loại lỗi có tập giá trị nhỏ.

## 8. Kiểm soát chi phí chẩn đoán

Bật ADVANCED/PARANOID ảnh hưởng tới luồng allocation, stack trace capture, lịch sử touch và log. Chi phí thay đổi theo ứng dụng: dịch vụ có hàng triệu ByteBuf nhỏ mỗi giây có thể bị ảnh hưởng nhiều hơn dịch vụ tạo ít buffer lớn. Vì vậy không nên sử dụng một tỷ lệ overhead cố định cho mọi dự án.

### 8.1. Quy trình nâng mức có kiểm soát

1. **Baseline:** giữ mức SIMPLE ở môi trường vận hành phù hợp; ghi lại allocation rate, độ trễ p95/p99, EventLoop lag, CPU, heap/direct memory, log volume và GC.
2. **Khoanh vùng:** xác định endpoint/handler có dấu hiệu leak từ log, thử nghiệm lỗi, refCnt hoặc xu hướng memory. Ưu tiên tái hiện ở test/staging.
3. **Bật ADVANCED giới hạn:** chạy một canary/instance cô lập trong thời gian có chủ đích; tránh rollout đồng loạt khi tải cao. So sánh cùng workload với baseline.
4. **Dùng touch() vừa đủ:** chỉ bổ sung nhãn chẩn đoán ở điểm cấp phát, bàn giao ownership, lưu queue và giải phóng; loại bỏ hint mang dữ liệu nhạy cảm.
5. **PARANOID khi cần:** dùng JVM test/staging riêng để bắt lỗi khó tái hiện; không mặc định bật trên toàn production.
6. **Khắc phục và xác nhận:** viết test tái hiện các nhánh lỗi, đo refCnt và memory trend; sau khi ổn định, hạ mức về cấu hình vận hành bình thường.

**Cơ chế rollback:** trước khi nâng mức, đặt ngưỡng quan sát CPU, EventLoop lag, độ trễ, GC và log volume. Nếu vượt ngân sách, đổi canary về cấu hình trước đó hoặc thu hẹp tải chẩn đoán. Giới hạn thời gian điều tra và số instance cũng là một phần ngân sách tài nguyên.

### 8.2. Chọn tín hiệu ít tốn kém trước

Trong nhiều sự cố, có thể bắt đầu từ các biện pháp có chi phí thấp hơn full trace:

- Đọc các cảnh báo LEAK hiện có ở SIMPLE và xác định call site.
- Kiểm tra logic retain/release bằng review, unit test và EmbeddedChannel.
- Quan sát allocator gauge và queue/backpressure thay vì log từng allocation.
- Tái hiện trong test với PARANOID trên tập dữ liệu nhỏ và tải vừa phải.
- Chỉ thêm touch() ở vài ranh giới có nghi vấn thay vì sau mọi thao tác đọc ByteBuf.

Tăng mức detector **không tự giải quyết leak**. Việc sửa vẫn là xác định ownership chính xác ở từng nhánh, đặc biệt khi callback bị từ chối, cancel, Channel đóng hoặc exception đi qua pipeline.

## 9. Kiểm thử refCnt bằng EmbeddedChannel

Một test tin cậy nên xác minh **quy tắc ownership ở thời điểm xác định**, thay vì đợi GC hoặc giả định rằng “không thấy LEAK log” đồng nghĩa đã giải phóng đúng.

Ví dụ JUnit 5 dùng IncrementHandler ở mục 5:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IncrementHandlerTest {
    @Test
    void inboundIsReleasedAndOutboundIsOwnedByTest() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new IncrementHandler());
        ByteBuf inbound = Unpooled.buffer(4).writeInt(41);

        try {
            channel.writeInbound(inbound);
            assertEquals(0, inbound.refCnt());

            ByteBuf outbound = channel.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals(42, outbound.readInt());
            } finally {
                outbound.release();
            }
        } finally {
            // Dọn những message còn trong queue của EmbeddedChannel.
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Trong test này, SimpleChannelInboundHandler auto-release input, nên refCnt của inbound về 0 sau khi writeInbound hoàn tất. Sau readOutbound(), test đang giữ ByteBuf outbound; nó phải release trong finally. finishAndReleaseAll() chỉ dọn phần còn nằm trong hàng đợi của EmbeddedChannel, **không thể giải phóng các ByteBuf đã được test lấy ra và tự giữ**.

### 9.1. Những ca kiểm thử cần có

| Kịch bản | Bất biến cần kiểm tra |
| --- | --- |
| Handler tiêu thụ input thành công | Input cuối cùng được release, không có double release |
| Handler forward cho next handler | Handler đầu không release sau khi forward; handler cuối chịu trách nhiệm |
| Exception sau khi decode | Input/output đã sở hữu đều được giải phóng theo đúng nhánh |
| Client disconnect giữa callback | Worker không sử dụng buffer đã auto-release; không ghi phản hồi lên Channel cũ |
| Executor từ chối hoặc shutdown | Tham chiếu retain thêm/queued task được giải phóng |
| Outbound write thất bại | Buffer đã bàn giao theo pipeline được giải phóng hoặc xử lý đúng hợp đồng |
| Retained slice/duplicate | Mỗi tham chiếu tăng thêm có release tương ứng |
| Nhiều request trên cùng EventLoop | Không có cross-request ownership, queue không tăng vô hạn |

Test mức PARANOID có thể hỗ trợ phát hiện lỗi chưa cover, nhưng nó là **tín hiệu bổ sung**. Không dựa vào System.gc() hoặc Thread.sleep() để chờ detector phát log: cơ chế GC và lịch chạy không có deadline đáng tin. Nếu dùng ResourceLeakDetector.setLevel(PARANOID) trong test, chạy trong JVM cô lập hoặc set ở bootstrap trước mọi allocation và khôi phục cấu hình theo cách kiểm soát; đừng để test chạy song song tùy tiện thay đổi cấu hình global.

## 10. Những cảnh báo dễ hiểu nhầm

| Dấu hiệu | Cách diễn giải chính xác |
| --- | --- |
| **usedDirectMemory tăng, không có log LEAK** | Có thể là pooling, request backlog, retention còn reachable hoặc leak không được sample; cần kiểm tra tiếp |
| **Có LEAK nhưng heap usage không tăng nhiều** | Reference-count leak có thể liên quan direct/native memory, không phản ánh trực tiếp heap |
| **Bật PARANOID làm throughput giảm** | Chi phí quan sát tăng; phải đo trong điều kiện tương đương và giảm phạm vi |
| **LEAK trỏ đến allocator.buffer()** | Đây thường là điểm tạo buffer; lỗi ownership có thể nằm ở handler xa hơn |
| **Một buffer refCnt > 0 khi callback chưa hoàn tất** | Có thể hoàn toàn hợp lệ; chỉ kết luận sau khi vòng đời ownership phải kết thúc |
| **IllegalReferenceCountException** | Thường liên quan dùng sau release/double release, khác với thiếu release; cần xem đường chuyển ownership |
| **Cảnh báo LEAK xuất hiện sau khi request kết thúc lâu** | Phát hiện theo reachability/GC nên báo trễ; tương quan theo call site và lifecycle thay vì chỉ theo timestamp |
| **Tắt detector làm giảm log/CPU** | Việc thiếu log không có nghĩa rò rỉ được sửa; lỗi tài nguyên vẫn có thể tồn tại |

## 11. Tình huống điều tra từng bước

Giả sử một Netty gateway dùng TLS và WebSocket. Sau vài giờ tải cao, direct memory tăng, GC hoạt động nhiều, một nhóm client ngắt kết nối sau khi gửi message lớn và server thỉnh thoảng xuất hiện LEAK từ pipeline decoder/handler.

Một quy trình điều tra hợp lý:

1. **Khoanh vùng số liệu:** vẽ usedDirectMemory cùng activeChannels, inbound message rate, outbound pending bytes và executor queue length. Xác định bộ nhớ tăng theo kết nối tồn tại, backlog hay tỷ lệ disconnect.
2. **Đọc đường đi của payload:** từ decoder đến handler, qua worker và gửi response. Ghi rõ nơi chuyển ownership, nơi retain, nơi release, nơi stop khi exception.
3. **Tái hiện mất kết nối:** dùng EmbeddedChannel để giả lập inbound ByteBuf và callback lỗi/disconnect; xác minh refCnt của từng buffer sở hữu trực tiếp.
4. **Bật ADVANCED trên canary:** khi vẫn khó xác định, thu thập recent access records; thêm touch hints không chứa dữ liệu người dùng ở trước/sau bước bàn giao.
5. **Sửa nhánh lỗi:** ví dụ worker retain buffer trước submit nhưng khi AbortPolicy từ chối task đã quên release. Đưa release vào catch rejection và finally trong task; tránh release hai lần nếu task đã được nhận.
6. **Xác minh:** chạy test lặp lại cả success/timeout/cancel/rejection, đo memory trend dưới tải tương đương và theo dõi leak logs trong cửa sổ quan sát đủ dài.
7. **Thu hẹp chẩn đoán:** tắt canary ADVANCED/PARANOID sau khi tìm được nguyên nhân và trả ngân sách CPU/log về mức bình thường.

Một số tăng trưởng bộ nhớ có thể là tính chất allocator cache; cần so sánh **trạng thái ổn định sau warm-up và sau khi rút tải**, không phán đoán chỉ từ vài đỉnh ngắn. Với service nhiều node, đối chiếu instance có cùng cấu hình và dạng tải để tránh nhầm vấn đề theo topology.

## 12. Bài tập thực hành và tiêu chí đánh giá

**Bối cảnh:** TCP server Netty nhận các frame có độ dài biến đổi. Handler xác thực và parse header trên EventLoop, offload phần xử lý dữ liệu sang executor. Một số request tạo response ByteBuf; client có thể đóng kết nối ngay sau khi gửi frame. Trong giờ cao điểm, executor đạt giới hạn và nhiều task bị từ chối.

Yêu cầu triển khai:

1. Xác định bằng sơ đồ hoặc bảng ai sở hữu inbound ByteBuf qua từng handler và ở mọi nhánh lỗi.
2. Dùng cách copy bounded input hoặc retain/release có ownership rõ ràng khi offload.
3. Áp dụng pool/queue hữu hạn, phân biệt task accepted và rejected, không dùng CallerRunsPolicy để chạy việc chặn trên EventLoop.
4. Tạo test EmbeddedChannel kiểm tra success, parse failure, rejection, timeout, disconnect, outbound error và shutdown.
5. Tái hiện sự cố với PARANOID trong JVM test riêng; ở canary ADVANCED, ghi nhận CPU, p99 latency, EventLoop lag, log volume và usedDirectMemory.
6. Sửa lỗi, so sánh baseline và số liệu sau sửa; tắt mức chẩn đoán cao khi không còn cần thiết.

**Tiêu chí đạt:** không buffer nào do handler sở hữu bị bỏ quên; không double release; không dùng inbound đã auto-release; không chạy business blocking trên EventLoop; handler có đường phản hồi hoặc cleanup rõ ràng khi lỗi; chẩn đoán được thực hiện trong ngân sách tài nguyên.

## 13. Checklist trước khi đưa vào vận hành

- Đã xác định chủ sở hữu và thời điểm bàn giao của mọi ByteBuf/ByteBufHolder?
- Có release đúng trong các nhánh thành công, exception, timeout, cancel, queue rejection và shutdown?
- Có tránh double release khi SimpleChannelInboundHandler đã auto-release hoặc message đã được forward/write?
- Các async task có giữ dữ liệu độc lập hoặc retain/release với hợp đồng rõ ràng?
- Leak detector được đặt ở mức phù hợp cho môi trường; không mặc định PARANOID trên toàn production?
- Có baseline CPU, p95/p99, EventLoop lag, allocator memory, GC và log rate trước khi nâng mức?
- Log LEAK và touch hints có được đọc đúng theo sampling/GC, không chứa credential hoặc PII?
- Có giám sát pooled allocator đang dùng, hàng đợi, outbound backlog và số Channel, tránh nhầm retention hợp lệ với leak?
- Test EmbeddedChannel có release những buffer test đã readInbound/readOutbound?
- Khi kết thúc điều tra đã khôi phục cấu hình chẩn đoán và xác minh sự cố bằng kiểm thử lẫn metric?

**ResourceLeakDetector giúp chỉ ra đường đi nghi vấn của tài nguyên, còn quy tắc ownership mới quyết định việc sửa lỗi đúng.** Trong Netty, chẩn đoán hiệu quả cần kết hợp log từ detector, refCnt được kiểm thử, số liệu allocator và tải hệ thống; nâng mức theo phạm vi hẹp và đo overhead sẽ giúp tìm leak mà vẫn giữ EventLoop phản hồi ổn định.
