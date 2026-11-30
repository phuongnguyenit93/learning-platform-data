# Pool bộ nhớ, cấp phát đối tượng và áp lực GC trong Netty

## 1. Vì sao quản lý bộ nhớ quyết định hiệu năng của máy chủ Netty?

Netty xây dựng client/server mạng bất đồng bộ trên EventLoop, Channel và pipeline handler. Một EventLoop có thể phục vụ rất nhiều kết nối, nhưng mỗi gói tin vẫn cần vùng nhớ để nhận, giải mã, xử lý và ghi dữ liệu. Khi tải tăng, các thao tác cấp phát vùng nhớ, tạo đối tượng Java và giữ dữ liệu trong hàng đợi có thể ảnh hưởng đến throughput, độ trễ cuối phân phối (p95/p99), mức dùng CPU và thời gian tạm dừng của garbage collector (GC).

Hãy hình dung một máy chủ xử lý hàng chục nghìn thông điệp mỗi giây. Nếu mỗi thông điệp được chuyển qua nhiều mảng byte, chuỗi và đối tượng trung gian, lượng cấp phát trên Java heap có thể tăng nhanh dù phần xử lý nghiệp vụ rất nhỏ. Ngược lại, chỉ chuyển sang direct memory hoặc bật pool không tự động giải quyết mọi vấn đề: chương trình vẫn có thể giữ ByteBuf quá lâu, rò rỉ tham chiếu hoặc chất dữ liệu chưa gửi được vào bộ nhớ.

Mục tiêu của bài:

- Hiểu quan hệ giữa Java heap, direct memory, PooledByteBufAllocator, reference counting và GC.
- Chọn cách cấp phát ByteBuf phù hợp cho network I/O và loại bỏ bản sao dữ liệu không cần thiết.
- Quản lý quyền sở hữu và vòng đời ByteBuf khi dữ liệu đi qua pipeline, handler và Future.
- Nhận diện nguồn tạo đối tượng ngắn hạn, giữ tham chiếu dài hạn và tăng áp lực GC.
- Đo đúng các chỉ số trước khi điều chỉnh allocator, EventLoop, backpressure hoặc cấu hình JVM.

## 2. Bốn lớp bộ nhớ cần phân biệt

Trong Netty, chỉ theo dõi biểu đồ Java heap sẽ bỏ sót nhiều vấn đề. Mỗi lớp bộ nhớ có cách cấp phát, giải phóng và đo lường khác nhau.

| Lớp | Chứa những gì? | Vòng đời và cách quan sát |
|---|---|---|
| **Java heap** | POJO, ByteBuf wrapper, handler, Future, String, byte[], cấu trúc codec và một phần vùng nhớ heap-backed | Do GC quản lý; xem allocation rate, heap occupancy, GC pauses, object histogram và JFR |
| **Direct/off-heap memory** | Vùng dữ liệu của direct ByteBuf, direct ByteBuffer và các thành phần native khác | Không tính như dữ liệu Java heap; cần theo dõi direct/native memory và giới hạn phù hợp |
| **Allocator pool/cache** | Arena, chunk, page, vùng nhớ tái sử dụng và thread-local cache của Netty | Giữ lại vùng nhớ đã cấp phát để sử dụng tiếp; quan sát metric của allocator và mức bộ nhớ tiến trình |
| **Kernel/socket buffers** | TCP receive/send buffers và tài nguyên của hệ điều hành | Được quản lý ngoài Java heap; quan sát bằng công cụ OS và chỉ số networking |

Các lớp này có liên hệ nhưng không thể cộng gộp vô điều kiện: một direct ByteBuf đang sử dụng có thể nằm trong một chunk đã được allocator giữ sẵn. **Mức bộ nhớ allocator giữ lại**, **số byte ByteBuf đang sử dụng** và **RSS của tiến trình** là những khái niệm khác nhau.

Một nguyên tắc hữu ích:

> Pool giúp giảm chi phí cấp phát và tái sử dụng vùng nhớ; GC quản lý các đối tượng Java; reference counting quyết định khi nào nhiều ByteBuf có thể trả vùng nhớ về allocator. Ba cơ chế này phối hợp nhưng không thay thế nhau.

## 3. ByteBuf và sự khác biệt giữa pooled, unpooled, heap, direct

**ByteBuf** là abstraction bộ đệm của Netty, cung cấp readerIndex, writerIndex, capacity, thao tác đọc/ghi và đôi khi là reference count. Hai chiều phân loại của ByteBuf cần được hiểu riêng biệt:

1. **Vị trí vùng nhớ:** heap buffer chứa dữ liệu trong vùng nhớ có thể truy cập từ Java heap; direct buffer sử dụng vùng nhớ ngoài heap, thường phù hợp với đường I/O hỗ trợ direct/native memory.
2. **Chiến lược cấp phát:** pooled buffer lấy vùng nhớ từ pool để tái sử dụng; unpooled buffer cấp phát vùng nhớ không theo cơ chế pool đó.

Vì vậy, một ByteBuf có thể là pooled direct, pooled heap, unpooled direct hoặc unpooled heap. Không đồng nhất “direct” với “pooled”.

| Lựa chọn | Đặc điểm | Khi cân nhắc |
|---|---|---|
| Pooled direct | Giảm tần suất xin/trả vùng nhớ direct từ hệ thống; có chi phí quản lý pool | Network I/O lặp lại, tải ổn định, mức phân bổ cao |
| Pooled heap | Tái sử dụng vùng dữ liệu dựa trên heap | Pipeline ưu tiên thao tác mảng/heap, đã đo được lợi ích |
| Unpooled direct | Cấp phát vùng nhớ direct ngoài pool; tạo/hủy nhiều lần có thể đắt | Sử dụng đặc biệt, vòng đời dài hoặc ít cấp phát |
| Unpooled heap | Đơn giản, dễ tương tác với mảng Java nhưng tạo áp lực heap khi cấp phát liên tục | Dữ liệu nhỏ, ít lần cấp phát, trường hợp thử nghiệm hoặc API cần byte[] |

Trong Netty, thường nên lấy allocator qua **ChannelHandlerContext.alloc()** hoặc cấu hình ChannelOption.ALLOCATOR. Các API quan trọng:

~~~java
ByteBufAllocator allocator = ctx.alloc();

ByteBuf io    = allocator.ioBuffer(4096);       // Phù hợp với hướng sử dụng I/O.
ByteBuf heap  = allocator.heapBuffer(4096);     // Yêu cầu heap-backed.
ByteBuf direct = allocator.directBuffer(4096);  // Yêu cầu direct-backed.

try {
    io.writeByte(1);
    // Sử dụng các buffer...
} finally {
    io.release();
    heap.release();
    direct.release();
}
~~~

Mẫu trên chỉ minh họa việc chọn allocator và trả lại buffer; trong code ứng dụng, mỗi buffer cần được release đúng lúc theo quyền sở hữu thực tế. **ioBuffer()** ưu tiên loại bộ nhớ thuận lợi cho I/O theo allocator và môi trường chạy; không nên giả định mọi allocator đều trả direct buffer trong mọi hoàn cảnh.

### 3.1. Bên trong pool hoạt động như thế nào?

**PooledByteBufAllocator** quản lý các arena dành cho heap/direct memory. Arena dùng các chunk, page, các lớp kích thước vùng cấp phát và cơ chế cache phù hợp để tái sử dụng bộ nhớ. Tên, cấu trúc và tham số chi tiết có thể thay đổi giữa các phiên bản Netty; ứng dụng không nên phụ thuộc logic nội bộ khi không cần thiết.

Một chu kỳ cấp phát phổ biến:

1. Handler yêu cầu ByteBuf qua allocator.
2. Allocator tìm vùng nhớ phù hợp trong cache hoặc arena; khi cần, pool bổ sung vùng nhớ.
3. Handler đọc/ghi dữ liệu. ByteBuf có thể là một wrapper nhỏ trên heap tham chiếu tới vùng nhớ pooled.
4. Khi reference count về 0, vùng nhớ được trả lại cho cơ chế tái sử dụng; không nhất thiết được trả ngay cho hệ điều hành.

Pool giúp giảm chi phí cấp phát ở tải cao nhưng có các đánh đổi:

- **Giữ bộ nhớ:** allocator có thể tiếp tục giữ chunk và thread cache sau khi tải giảm, làm RSS giảm chậm.
- **Phân mảnh và size class:** kích thước vùng cấp phát thực tế có thể lớn hơn số byte đang lưu.
- **Arena và cache:** quá nhiều arena/cache có thể làm chi phí giữ bộ nhớ tăng, nhất là khi có rất nhiều thread.
- **Wrapper và metadata:** tạo ByteBuf pooled vẫn có thể tạo hoặc sử dụng đối tượng Java; pool không bảo đảm allocation rate của Java bằng 0.

Đừng đánh giá pool chỉ bằng việc RSS có giảm ngay sau mỗi request hay không. Hãy đánh giá đồng thời throughput, latency, allocation rate, bộ nhớ giữ lại và độ ổn định qua nhiều mức tải.

## 4. Dòng đời một thông điệp và chỗ phát sinh allocation

Ví dụ một pipeline mạng:

~~~mermaid
flowchart LR
    A[TCP nhận bytes] --> B[Allocator cấp ByteBuf]
    B --> C[Frame decoder]
    C --> D[Business handler]
    D --> E[Encoder]
    E --> F[Outbound ByteBuf]
    F --> G[Socket write và hoàn tất]
    B -. bộ nhớ pooled .-> P[Pool]
    F -. release khi hoàn tất .-> P
    C -. ByteBuf view hoặc POJO .-> H[Java heap và GC]
    D -. String, mảng, Future .-> H
~~~

Những điểm thường tạo allocation hoặc copy:

- **Đọc socket:** cần nơi chứa dữ liệu inbound; kích thước buffer và số lần đọc có ảnh hưởng đến cấp phát.
- **Framing:** ghép các mảnh TCP thành frame. Nếu decoder copy toàn bộ dữ liệu ra byte[] mới cho mỗi frame, cấp phát tăng.
- **Parsing:** tạo String, Map, đối tượng domain, regex matcher hoặc collection tạm.
- **Business logic:** tạo lambda, closure giữ payload, CompletableFuture, task trong executor hoặc object trung gian.
- **Encoding:** chuyển DTO → String → byte[] → ByteBuf có thể lặp lại nhiều bước copy.
- **Outbound:** khi client đọc chậm, ByteBuf và các đối tượng liên quan tồn tại lâu hơn trong hàng đợi ghi.

Số lần cấp phát chỉ là một phần câu chuyện. Kích thước và **thời gian sống** của từng đối tượng mới quyết định nó gây áp lực lên young GC, old generation hay giữ direct memory lâu.

## 5. Reference counting và quyền sở hữu ByteBuf

Với ByteBuf có reference count, Netty dùng các thao tác **retain()** và **release()**. Theo quy tắc thông thường, một ByteBuf mới có reference count bằng 1. **retain()** tăng số tham chiếu, **release()** giảm; khi về 0, dữ liệu không được sử dụng tiếp và vùng nhớ có thể được tái sử dụng.

Điểm khó không nằm ở phép cộng trừ refCnt, mà ở câu hỏi **ai có trách nhiệm release cuối cùng**:

| Tình huống | Trách nhiệm điển hình |
|---|---|
| Tạo ByteBuf mới rồi tự xử lý xong | Code tạo chịu trách nhiệm release, kể cả nhánh lỗi |
| Chuyển ByteBuf vào outbound pipeline bằng write/writeAndFlush thành công | Chuyển quyền sở hữu sang pipeline; không release ngay sau khi gửi |
| **SimpleChannelInboundHandler** xử lý loại message được chỉ định với auto-release | Base class sẽ release inbound sau channelRead0; muốn giữ qua callback phải retain trước |
| **ChannelInboundHandlerAdapter** tự tiêu thụ inbound message, không forward | Handler cần release message trong finally hoặc cơ chế tương đương |
| **ChannelInboundHandlerAdapter** gọi fireChannelRead để chuyển message cho handler kế | Chuyển quyền sở hữu xuống pipeline; không tự release message vừa chuyển |
| Giữ slice/duplicate dùng chung vùng nhớ sau vòng đời cha | Dùng retainedSlice()/retainedDuplicate() hoặc retain thích hợp; release đúng số lần |

**Không được** tiếp tục đọc/ghi một buffer sau khi refCnt đã về 0. Với pooled memory, nội dung có thể bị tái sử dụng cho kết nối khác, dẫn đến lỗi dữ liệu rất khó tái hiện.

### 5.1. Ví dụ handler trả lời echo

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class CopyEchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        int length = input.readableBytes();
        ByteBuf output = ctx.alloc().ioBuffer(length);
        boolean transferred = false;

        try {
            // Copy trực tiếp giữa hai ByteBuf; không tạo byte[] trung gian.
            output.writeBytes(input, input.readerIndex(), length);

            // Sau lời gọi thành công, outbound pipeline sở hữu output.
            ctx.writeAndFlush(output);
            transferred = true;
        } finally {
            // Nếu chưa giao cho pipeline, handler vẫn phải trả bộ nhớ.
            if (!transferred) {
                output.release();
            }
        }
        // input được SimpleChannelInboundHandler tự release sau callback.
    }
}
~~~

Handler minh họa quyền sở hữu, không phải cách viết echo hiệu quả nhất. Với echo thuần túy, có thể tránh copy bằng cách chuyển chính buffer inbound cùng một lần **retain()** phù hợp; nhưng phải xét kỹ việc base class tự release và pipeline ghi outbound. Khi trả lời theo giao thức, nhiều ứng dụng cần encode header hoặc payload mới, nên lựa chọn copy/zero-copy phụ thuộc vào nghiệp vụ.

Trong ví dụ, nếu đã gọi writeAndFlush và thao tác trả về bình thường, handler không được release output ngay lập tức: việc ghi socket là bất đồng bộ. Netty sẽ hoàn tất hoặc thất bại yêu cầu ghi và giải phóng dữ liệu theo pipeline/outbound lifecycle. Hãy xử lý ChannelFuture thất bại và đóng channel khi cần; tránh giữ thêm một tham chiếu buffer chỉ để ghi log.

### 5.2. Slice, duplicate và retained view

Các thao tác như **slice()** và **duplicate()** có thể tạo view chia sẻ vùng nhớ với buffer gốc mà không tự tăng reference count. Chúng thường hữu ích để giải mã frame mà không copy dữ liệu, nhưng cần quản lý vòng đời:

~~~java
// Giả sử input còn thuộc quyền sở hữu của handler hiện tại.
int payloadLength = input.readableBytes();
ByteBuf payload = input.readRetainedSlice(payloadLength);

// payload có một tham chiếu giữ vùng nhớ sống khi input được release.
// Khi giao payload cho handler kế tiếp, quyền sở hữu chuyển theo pipeline.
ctx.fireChannelRead(payload);
~~~

Nếu chỉ gọi **readSlice()** mà vẫn giữ view sau khi input bị release, chương trình có thể dùng vùng nhớ đã được trả về pool. Trái lại, dùng **retainedSlice()** rồi quên giải phóng sẽ gây leak. Hãy ghi rõ hợp đồng sở hữu ở ranh giới handler, encoder, decoder và callback.

**CompositeByteBuf** có thể nối nhiều thành phần mà không copy toàn bộ payload, nhưng có chi phí quản lý components, có thể làm tăng số vùng nhớ còn sống và thay đổi đặc điểm I/O. Chỉ dùng khi đã đo thấy chi phí copy đủ lớn; nhớ giải phóng composite và các components theo hợp đồng ownership của API.

## 6. Giảm cấp phát đối tượng và sao chép dữ liệu

Tối ưu hiệu năng cần đi từ bằng chứng profiling, không từ suy đoán rằng mọi đối tượng mới đều xấu. JVM có thể cấp phát nhiều đối tượng ngắn hạn rất nhanh; mục tiêu là loại bỏ các allocation chiếm tỷ trọng lớn và làm tăng GC hoặc độ trễ.

### 6.1. Tránh chuỗi chuyển đổi nhiều bước

Đường xử lý kém hiệu quả:

~~~text
ByteBuf -> byte[] -> String -> JSON/DTO -> String -> byte[] -> ByteBuf
~~~

Đường xử lý phù hợp hơn khi giao thức cho phép:

~~~text
ByteBuf -> frame view -> parser cần thiết -> mã hóa trực tiếp vào ByteBuf
~~~

Ví dụ, khi sao chép payload nhị phân giữa hai ByteBuf:

~~~java
int count = source.readableBytes();
destination.writeBytes(source, source.readerIndex(), count);
~~~

Đoạn này tránh cấp phát byte[] tạm. Tuy nhiên, đây vẫn là **copy dữ liệu** từ nguồn sang đích, không phải zero-copy. Khi không cần sửa payload và vòng đời cho phép, một retained view hoặc composite có thể tránh bước copy; lợi ích phải được cân bằng với complexity và reference count.

### 6.2. Tối ưu theo đường nóng thực sự

Một số ví dụ có giá trị khi profiling xác nhận:

- **Codec:** để **ByteToMessageDecoder** và decoder phù hợp xử lý phân mảnh TCP; tránh tạo một byte[] đầy đủ cho từng lần channelRead nếu không cần.
- **String và charset:** không gọi ByteBuf.toString(charset) chỉ để kiểm tra vài trường nhị phân; parse trực tiếp trường nhỏ hoặc giải mã đúng một lần.
- **Logging:** tránh hex dump, format String dài hoặc serialize toàn bộ message tại mức log cao trong đường nóng. Kiểm tra mức log trước các thao tác tốn tài nguyên.
- **Buffers:** tái sử dụng allocator và nội dung chỉ-đọc theo cách có hợp đồng sở hữu rõ ràng; không giữ một ByteBuf mutable chung giữa các Channel.
- **Handlers:** các handler stateless có thể cân nhắc @Sharable khi thực sự thread-safe. Handler có state theo kết nối phải được tạo hoặc cấp trạng thái riêng; không chia sẻ mù quáng để giảm allocation.
- **Tasks/Future:** hạn chế tạo chuỗi callback thừa hoặc chuyển qua executor khác khi không cần; cũng tránh tính toán/blocking trên EventLoop chỉ để giảm một Future.
- **Buffer growth:** ước lượng kích thước thông điệp có giới hạn khi cấp phát ban đầu để tránh mở rộng nhiều lần. Không cấp phát rất lớn dựa trực tiếp trên length không tin cậy từ phía client.

Trong trường hợp parser phải tạo domain object, việc giữ mô hình rõ ràng và kiểm thử tốt thường quan trọng hơn tiết kiệm vài đối tượng nhỏ. Ưu tiên các tối ưu có số liệu và không làm khó kiểm soát tài nguyên.

## 7. Khi nào GC tăng và vì sao tăng pool chưa chắc giúp?

Áp lực GC thường xuất hiện từ **allocation rate trên heap**, lượng object còn sống sau mỗi chu kỳ và pattern giữ tham chiếu:

1. **Allocation rate cao:** mỗi thông điệp tạo nhiều String/array/DTO/log event; young GC diễn ra thường xuyên.
2. **Object sống lâu hơn:** Future, queue, lambda hoặc cache giữ payload và metadata qua nhiều vòng GC; object có thể được promote.
3. **Backpressure không được áp dụng:** hàng đợi outbound hoặc task queue tăng, giữ buffer/direct memory cùng wrapper Java trên heap.
4. **Reference leak:** ByteBuf có thể đã hết đường sử dụng nhưng refCnt vẫn lớn hơn 0, khiến pool không thể tái sử dụng vùng nhớ đó.
5. **Native/direct memory áp lực:** heap có thể ổn định nhưng RSS hoặc mức direct memory vẫn tăng do pool, buffer giữ lâu hoặc thành phần native khác.

Vì vậy:

- Giảm **GC pause** có thể đến từ giảm chuỗi đối tượng, giới hạn queue hoặc giảm lifetime, không nhất thiết từ tăng pool.
- Giảm **direct memory** có thể đến từ sửa leak, giảm số kết nối đang chờ và điều chỉnh kích thước pool/cache; GC logs một mình không cho biết nguyên nhân.
- Tăng **Xmx** có thể chỉ dời thời điểm GC hoặc khiến thiếu chỗ cho off-heap memory; phải tính tổng budget của process/container.

Một cách mô hình hóa đơn giản lượng dữ liệu outbound tồn đọng:

~~~text
Pending outbound memory xấp xỉ
    tổng số bytes chưa gửi/hoàn tất qua mọi Channel
  + overhead của buffer và metadata tương ứng
  + phần vùng nhớ allocator giữ lại để tái sử dụng.
~~~

Không lấy công thức này làm con số RSS chính xác: allocator pool, kernel buffers, TLS buffers, thread stacks và những thư viện native khác cũng góp phần vào mức sử dụng bộ nhớ thực tế.

### 7.1. Backpressure bảo vệ cả pool và GC

Netty đưa ra tín hiệu **Channel.isWritable()**, sự kiện **channelWritabilityChanged()** và **WriteBufferWaterMark** để nhận biết lượng dữ liệu đang chờ ghi theo kênh. Nếu producer tiếp tục gửi không giới hạn khi peer đọc chậm, pool không thể “cứu” ứng dụng khỏi tăng bộ nhớ.

Chiến lược thường dùng:

- Dừng hoặc giảm sản xuất dữ liệu khi channel không writable.
- Giới hạn số request/payload đồng thời theo kết nối và toàn hệ thống.
- Chỉ tăng tốc độ sản xuất khi kênh writable trở lại và hàng đợi đã giảm.
- Dùng autoRead hoặc cơ chế điều tiết inbound phù hợp với giao thức; tránh tắt đọc vô thời hạn làm tắc tiến trình cần thiết.
- Đặt giới hạn frame và thông điệp để client không buộc cấp phát một buffer khổng lồ.

Không xem **isWritable()** là tín hiệu rằng toàn bộ dữ liệu đã được gửi qua mạng hoặc remote peer đã xử lý; đây là tín hiệu backpressure nội bộ liên quan đến write buffer.

## 8. Cấu hình allocator và đo bằng metric Netty

Đối với TCP server sử dụng Netty 4.1, có thể cấu hình allocator cho các Channel con bằng **ChannelOption.ALLOCATOR**. Đây là một đoạn minh họa áp dụng trong phần khởi tạo ServerBootstrap:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;
import io.netty.channel.ChannelOption;

public final class AllocatorConfiguration {
    private static final PooledByteBufAllocator POOL =
            PooledByteBufAllocator.DEFAULT;

    public static void configureChildChannels(ServerBootstrap bootstrap) {
        bootstrap.childOption(ChannelOption.ALLOCATOR, POOL);
    }

    public static void printSnapshot() {
        PooledByteBufAllocatorMetric m = POOL.metric();
        System.out.printf(
                "directBytes=%d heapBytes=%d directArenas=%d " +
                "heapArenas=%d threadCaches=%d%n",
                m.usedDirectMemory(),
                m.usedHeapMemory(),
                m.numDirectArenas(),
                m.numHeapArenas(),
                m.numThreadLocalCaches());
    }
}
~~~

Trong một ứng dụng thực tế, bổ sung metric định kỳ hoặc exporter thay vì in trực tiếp trong EventLoop. Một số API/metric phụ thuộc phiên bản Netty; cần đọc tài liệu của phiên bản thực tế và xác minh việc lấy metric không gây tải đáng kể khi gọi với tần suất cao.

Các con số của PooledByteBufAllocator cho biết tình trạng **pool của chính allocator này**. Chúng không bao gồm đầy đủ mọi allocation của JVM, thư viện native, JDK direct buffers khác hoặc socket buffers. Giá trị “used” trong allocator không nhất thiết là “số byte payload ứng dụng còn cần”; đối chiếu với RSS, heap và lưu lượng thực tế trước khi kết luận.

### 8.1. Những nút điều chỉnh cần cân nhắc

| Tham số/quyết định | Tác động có thể có | Dấu hiệu nên kiểm tra trước |
|---|---|---|
| Chọn pooled thay cho unpooled allocator | Giảm chi phí cấp phát liên tục nhưng tăng vùng nhớ giữ lại | Allocation rate cao, thao tác cấp phát/giải phóng chiếm CPU |
| Chọn heap hay direct ByteBuf | Thay đổi chi phí truy cập, copy và lượng nhớ ngoài heap | Profile I/O thực tế, serializer, TLS và API thao tác mảng |
| Số heap/direct arenas | Ảnh hưởng contention, mức nhớ dành cho pool và fragmentation | Contention/alloc latency, RSS, số thread EventLoop |
| Thread-local cache | Có thể giảm contention ở thread lặp lại, tăng memory retention | Nhiều thread, workload burst, mức nhớ sau khi tải giảm |
| Kích thước buffer/frame | Giảm realloc hoặc tránh dự trữ thừa | Phân phối kích thước thông điệp, outlier, lỗi quá lớn |
| WriteBufferWaterMark và giới hạn queue | Kiểm soát dữ liệu chờ khi client chậm | Outbound queue, writable state, p99 latency |
| Số EventLoop và thread thực thi phụ | Ảnh hưởng lịch xử lý, cache locality và chi phí thread | CPU utilization, event-loop lag, task queue |

Netty có một số thuộc tính cấu hình allocator (chẳng hạn nhóm **io.netty.allocator.\***), nhưng tên, mặc định, thời điểm đọc và ngữ nghĩa có thể khác phiên bản. Thay đổi từng biến có mục đích, áp dụng từ lúc bootstrap nếu thuộc tính được đọc khi khởi tạo, rồi kiểm tra bằng metric và load test. Không chọn tùy tiện một giá trị lớn hơn chỉ với giả định nhiều arena hoặc nhiều cache luôn tốt hơn.

## 9. Cách đo và phân tích nguyên nhân

Hãy đặt các chỉ số cạnh nhau theo thời gian; một chỉ số đơn lẻ dễ dẫn đến sai hướng.

| Nhóm | Chỉ số cần quan sát | Giúp trả lời |
|---|---|---|
| Hiệu năng | Requests/second, bytes/second, p50/p95/p99 latency, error rate | Ứng dụng có thực sự nhanh và ổn định hơn không? |
| Heap & GC | Heap occupancy, allocation bytes/sec, GC count/pause time, object allocation profile | Có tạo quá nhiều object hay giữ chúng quá lâu? |
| Native/direct | Process RSS, direct memory usage, allocator metric, native memory tracking nếu có | Bộ nhớ ngoài heap tăng do pool hay thành phần khác? |
| Netty runtime | EventLoop lag, pending task, Channel writability, pending outbound bytes | Đang nghẽn ở đâu và có queue phát triển không? |
| Kết nối | Số Channel, TLS connections, frame sizes, read/write throughput | Mức dùng bộ nhớ có tương xứng với lượng kết nối/tải không? |
| Correctness | Leak detector, IllegalReferenceCountException, lỗi decoder và timeout | Tối ưu có làm hỏng ownership hoặc giao thức không? |

Ví dụ cách phân tích:

**Tình huống A — throughput giảm, young GC tăng, direct memory ổn định.** Xem allocation flame graph/JFR trước. Nguồn có thể là log format, parser String hoặc danh sách DTO tạm. Tăng direct memory pool sẽ khó giải quyết nguyên nhân này.

**Tình huống B — heap tương đối ổn định nhưng RSS tăng liên tục, có leak report.** Xem nguồn retain không được release, pending writes và pool metrics. Phân biệt direct memory đang dùng, vùng pool giữ lại và native memory khác. Xem reference count lifecycle trước khi đổi cỡ heap.

**Tình huống C — p99 tăng khi một nhóm client rất chậm.** Quan sát pending outbound data và channelWritabilityChanged. Nếu queue dài và bộ nhớ phình ra, áp dụng backpressure/giới hạn dữ liệu thay vì chỉ tối ưu allocator.

**Tình huống D — pool dùng nhiều bộ nhớ ngay cả khi tải đã giảm.** Điều này có thể do cache/chunk retention hợp lệ hoặc leak. Kiểm tra metric, thử chạy ổn định sau pha idle và đối chiếu leak detector; không gán nhãn “rò rỉ” chỉ từ một ảnh chụp RSS.

## 10. Kiểm thử leak và benchmark thay đổi hiệu năng

### 10.1. Kiểm tra leak bằng công cụ đúng mục đích

Netty có **ResourceLeakDetector** hỗ trợ phát hiện một số buffer được cấp phát mà không release đúng vòng đời. Có thể nâng mức leak detection trong môi trường kiểm thử:

~~~java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
// Chỉ bật mức này cho kiểm thử có kiểm soát;
// chạy benchmark hiệu năng trong cấu hình quan sát phù hợp.
~~~

Mức PARANOID có chi phí cao và không thích hợp bật bừa bãi trong phép đo throughput. Mức lấy mẫu thấp hơn có thể không bắt được mọi leak trong lần chạy ngắn. Một leak detector không thay thế được việc xem xét hợp đồng retain/release, đặc biệt tại nhánh lỗi và hủy Future.

Với **EmbeddedChannel**, có thể kiểm tra decoder/handler mà không mở socket thật. Khi test kết thúc, dùng **finishAndReleaseAll()** để giải phóng inbound/outbound còn nằm trong channel. Việc này giúp dọn tài nguyên của test nhưng không chứng minh mọi tham chiếu bị giữ ở code bên ngoài đã được giải phóng; vẫn cần kiểm thử ownership và leak detector phù hợp.

### 10.2. Benchmark phải bảo toàn tính công bằng

Một phương pháp đánh giá thay đổi:

1. **Xác định baseline:** cùng phiên bản Java, Netty, cấu hình GC, số EventLoop, CPU, network và cỡ message.
2. **Giữ workload đại diện:** message nhỏ/lớn, nhị phân/văn bản, kết nối ngắn/dài, tốc độ burst và peer đọc chậm.
3. **Warm up:** khởi động JIT, TLS, allocator pool và codec trước khi lấy số liệu so sánh.
4. **Đo cùng bộ metric:** throughput, p99, heap allocation rate, GC pause, RSS, direct pool, error/leak.
5. **Đổi một biến mỗi lượt:** ví dụ thay byte[] trung gian bằng direct ByteBuf write; hoặc thay cấu hình pool. Mỗi biến có giả thuyết và tiêu chí thành công.
6. **Đo thời gian đủ dài:** bao gồm tải tăng, giữ tải và giảm tải để thấy bộ nhớ được giữ lại ra sao; lặp lại để tránh sai số tình cờ.
7. **Kiểm tra tính đúng:** khung dữ liệu không lỗi, không tăng refCnt vô hạn, không vi phạm giới hạn bộ nhớ và không mất tín hiệu backpressure.

Đo microbenchmark allocation đơn lẻ hữu ích để khám phá hotspot, nhưng quyết định sản xuất cần dựa thêm vào benchmark end-to-end có socket/TLS/codec và điều kiện tải gần thực tế.

## 11. Bài thực hành

**Bối cảnh:** một Netty TCP gateway nhận frame nhị phân, kiểm tra header rồi chuyển tiếp payload cho backend. Khi lưu lượng tăng, p99 xấu đi và GC thường xuyên hơn. Gateway hiện tạo byte[] và String cho mọi frame, mỗi phản hồi cũng tạo ByteBuf mới; một số client đọc chậm làm pending writes tăng.

Yêu cầu:

1. Tạo baseline: thống kê kích thước frame, số Channel, requests/sec, p99, allocation rate, GC pauses, pool metrics và outbound backlog.
2. Kiểm tra pipeline: xác định các bước copy ByteBuf → byte[] → ByteBuf có thể loại bỏ bằng ByteBuf API hoặc retained view; không giữ view sau khi vùng nhớ cha đã release.
3. Tạo sơ đồ ownership cho một frame inbound, một output ByteBuf và các đường lỗi, timeout, channelInactive.
4. Dùng allocator từ ctx.alloc() nhất quán; thử pooled/default so với cấu hình khác trong benchmark có điều kiện tương đương.
5. Thêm giới hạn payload và cơ chế ngừng/giảm nguồn sản xuất khi Channel không writable.
6. Chạy test leak với các nhánh giải mã hỏng, ghi thất bại và đóng kênh bất ngờ.
7. So sánh trước/sau và chấp nhận thay đổi chỉ khi có cải thiện đo được, không đổi lấy lỗi dữ liệu hoặc tăng memory retention mất kiểm soát.

### Câu hỏi tự đánh giá

1. Vì sao một pooled direct ByteBuf vẫn có thể liên quan đến GC dù vùng dữ liệu nằm ngoài heap?
2. Khác nhau giữa giảm số lần cấp phát ByteBuf và giảm số lượng Java object tạm thời là gì?
3. Tại sao một buffer có refCnt > 0 có thể khiến RSS tăng dù không còn request đang chạy?
4. Khi nào readSlice() có thể gây lỗi và retainedSlice() có thể gây leak?
5. Vì sao nên đo p99, pending write bytes và RSS cùng với GC pause khi điều chỉnh allocator?
6. Khi tài nguyên bị giữ lại trong pool sau giờ cao điểm, làm sao phân biệt behavior tái sử dụng hợp lệ với lỗi vòng đời?

## 12. Kết luận

Hiệu năng bộ nhớ của Netty đến từ việc **cấp phát hợp lý, kiểm soát ownership và giới hạn dữ liệu tồn đọng**. PooledByteBufAllocator giúp tái sử dụng vùng nhớ, nhưng vẫn cần hiểu heap/direct, đóng vòng đời retain/release, tránh object/copy thừa và áp dụng backpressure. Các thay đổi chỉ đáng giữ lại khi benchmark cho thấy lợi ích về throughput hoặc độ trễ trong khi GC, memory footprint và tính đúng của pipeline vẫn được kiểm soát.
