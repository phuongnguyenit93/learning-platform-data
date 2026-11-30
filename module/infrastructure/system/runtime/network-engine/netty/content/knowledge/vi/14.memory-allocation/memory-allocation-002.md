# PooledByteBufAllocator và UnpooledByteBufAllocator

## 1. Vì sao Netty có hai chiến lược cấp phát bộ nhớ?

Một server Netty phục vụ hàng nghìn kết nối TCP, mỗi giây đọc và ghi hàng trăm nghìn thông điệp. Mỗi thông điệp thường đi qua một hoặc nhiều **ByteBuf**: vùng nhận từ socket, buffer tích lũy của decoder, frame payload, dữ liệu mã hóa TLS và buffer outbound đang chờ gửi. Nếu ứng dụng tạo và bỏ những vùng nhớ này liên tục, chi phí **cấp phát, giải phóng, áp lực GC, direct memory và fragmentation** có thể ảnh hưởng đáng kể đến throughput và độ trễ p95/p99.

Netty cung cấp giao diện **ByteBufAllocator** với hai implementation quan trọng:

- **PooledByteBufAllocator:** cố gắng **tái sử dụng** những vùng nhớ đã cấp qua pool và cache; giảm chi phí cấp phát lặp lại trong workload có nhiều ByteBuf.
- **UnpooledByteBufAllocator:** cấp phát buffer theo yêu cầu mà **không sử dụng cơ chế pooling của PooledByteBufAllocator**; phù hợp với những tình huống muốn đơn giản hóa cách quản lý phần bộ nhớ giữ lại, hoặc có workload không hưởng lợi từ pool.

Hai allocator đều có thể cấp phát **heap ByteBuf** và **direct ByteBuf**. Vì thế, **pooled/unpooled** và **heap/direct** là **hai trục lựa chọn khác nhau**; không được xem “pooled = direct” và “unpooled = heap”.

Bài học **“PooledByteBufAllocator và UnpooledByteBufAllocator”** thuộc chương **Cấp phát bộ nhớ** trong module **RUNTIME_NETWORK_ENGINE_NETTY**. Phạm vi module là xây dựng client/server mạng bất đồng bộ với **EventLoop**, **Channel**, **pipeline handler**, **codec** và transport TCP/UDP; quản lý **ByteBuf**, reference counting, backpressure, TLS, kiểm thử **EmbeddedChannel** và tránh chặn EventLoop. Bài tập trung vào cách allocator ảnh hưởng đến hiệu năng, bộ nhớ và quyền sở hữu dữ liệu trong các thành phần đó.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ByteBufAllocator**, **PooledByteBufAllocator**, **UnpooledByteBufAllocator** và tiện ích **Unpooled**.
2. Giải thích độc lập hai lựa chọn **heap/direct** và **pooled/unpooled**, cùng đặc điểm của memory pool, arena và thread-local cache.
3. Cấp phát ByteBuf bằng **ctx.alloc()**, **channel.alloc()**, **heapBuffer()**, **directBuffer()** và **ioBuffer()** mà không tạo allocator mới mỗi request.
4. Giải thích vì sao **release()** trả ownership nhưng bộ nhớ được giữ trong pool vẫn có thể xuất hiện trong metric.
5. Cấu hình **ChannelOption.ALLOCATOR** cho accepted TCP Channel và đo lường memory footprint trong workload thực.
6. Kiểm thử hai allocator bằng JUnit 5 và EmbeddedChannel; phát hiện lỗi leak, double release và queue tích tụ do backpressure.

## 2. ByteBufAllocator: API chung, chiến lược phía sau khác nhau

**io.netty.buffer.ByteBufAllocator** là abstraction tạo ByteBuf. Các phương thức quan trọng gồm:

| API | Ý định của caller | Lưu ý |
| --- | --- | --- |
| **buffer()** | Tạo ByteBuf theo loại bộ nhớ ưu tiên của allocator | Có thể là heap hoặc direct theo cấu hình/implementation |
| **buffer(initialCapacity, maxCapacity)** | Tạo ByteBuf với kích thước ban đầu và giới hạn | Phải phân biệt capacity với số byte readable |
| **heapBuffer(...)** | Yêu cầu ByteBuf chứa dữ liệu trong bộ nhớ heap | Vẫn có thể được pooled |
| **directBuffer(...)** | Yêu cầu ByteBuf dùng vùng nhớ direct | Vẫn có thể được pooled hoặc unpooled |
| **ioBuffer(...)** | Yêu cầu buffer thích hợp cho I/O | Có xu hướng ưu tiên direct trong cấu hình phù hợp; kiểm tra implementation |
| **compositeBuffer(...)** | Tạo CompositeByteBuf từ nhiều component | Không có nghĩa các component tự nhiên được release đúng |
| **calculateNewCapacity(...)** | Hỗ trợ tính capacity khi cần mở rộng | Không thay thế việc kiểm tra kích thước giao thức |
| **isDirectBufferPooled()** | Cho biết allocator có pooling direct buffer hay không | Không nói một ByteBuf riêng lẻ đang được sử dụng ra sao |

Code ứng dụng bình thường nên lấy allocator từ **ngữ cảnh của Channel**:

~~~java
ByteBufAllocator allocator = ctx.alloc();
ByteBuf response = allocator.ioBuffer(256);
~~~

Trong handler Netty, **ctx.alloc()** tham chiếu allocator liên quan đến Channel. Dùng nó giúp code tôn trọng chính sách cấp phát đã chọn khi cấu hình Channel.

### Các tên dễ nhầm

| Tên | Vai trò |
| --- | --- |
| **ByteBufAllocator** | Interface/API chung |
| **PooledByteBufAllocator** | Implementation có pool |
| **UnpooledByteBufAllocator** | Implementation cấp phát theo yêu cầu, không dùng pool arena như PooledByteBufAllocator |
| **Unpooled** | Lớp tiện ích tĩnh tạo/wrap/copy buffer; không phải chính là một allocator |
| **ByteBufUtil** | Lớp tiện ích cho ByteBuf; không thay thế ownership protocol |

**Unpooled.wrappedBuffer(byte[])** có thể dùng chung dữ liệu mảng gốc thay vì copy; **Unpooled.copiedBuffer(...)** tạo bản sao. Không suy ra behavior “pooled” hay “unpooled” của mọi buffer trong hệ thống chỉ từ tên một tiện ích gọi ở một chỗ.

## 3. Trục thứ nhất: heap memory và direct memory

### Heap ByteBuf

**Heap ByteBuf** có nội dung lưu trong vùng heap do JVM quản lý. Một số implementation có thể cung cấp mảng Java qua **hasArray()/array()**, nhưng **không phải mọi ByteBuf đều có array trực tiếp**, và một số ByteBuf là wrapper/composite.

Ưu điểm có thể gặp:

- Dễ làm việc với API Java sử dụng **byte[]**.
- Không tiêu thụ cùng loại ngân sách direct memory như direct allocation.
- Bộ nhớ heap nằm trong phạm vi heap sizing và quá trình GC của JVM.

Chi phí có thể gặp:

- Với một số đường I/O native, dữ liệu heap có thể phải được copy qua vùng thích hợp cho thao tác kernel.
- Tạo nhiều heap buffer riêng biệt có thể làm tăng allocation rate và áp lực GC.

### Direct ByteBuf

**Direct ByteBuf** có dữ liệu trong bộ nhớ ngoài Java heap; đối tượng wrapper và metadata vẫn nằm trên heap. Các transport có thể khai thác direct buffer để giảm một số bản copy trên đường I/O.

Ưu điểm có thể gặp:

- Hữu ích khi workload thực hiện nhiều thao tác network I/O.
- Có thể tránh những bản sao trung gian giữa Java heap và vùng native trong một số đường truyền.

Ràng buộc:

- Direct memory vẫn là tài nguyên hữu hạn. Áp lực của nó có thể dẫn đến **OutOfDirectMemoryError** của Netty hoặc **OutOfMemoryError** liên quan direct buffer, tùy cơ chế cấp phát.
- Direct allocation/free riêng lẻ có thể có chi phí cao; pooling thường hữu ích với tần suất tạo buffer lớn.
- Không thể mặc nhiên dùng **array()** trên direct buffer; **hasArray()** thường false.

### Hai lựa chọn độc lập

~~~text
                 Kiểu bộ nhớ
                  HEAP            DIRECT
                  ────            ──────
POOLED         pooled heap     pooled direct
UNPOOLED       unpooled heap   unpooled direct
~~~

**PooledByteBufAllocator** hỗ trợ cả heap và direct; **UnpooledByteBufAllocator** cũng vậy. Lựa chọn allocator không đồng nghĩa lựa chọn buffer type.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;

ByteBufAllocator pooled = new PooledByteBufAllocator(true);
ByteBufAllocator unpooled = new UnpooledByteBufAllocator(true);

ByteBuf a = pooled.heapBuffer(128);
ByteBuf b = pooled.directBuffer(128);
ByteBuf c = unpooled.heapBuffer(128);
ByteBuf d = unpooled.directBuffer(128);
try {
    System.out.println(a.isDirect()); // false
    System.out.println(b.isDirect()); // true
    System.out.println(c.isDirect()); // false
    System.out.println(d.isDirect()); // true
} finally {
    a.release();
    b.release();
    c.release();
    d.release();
}
~~~

Trong ví dụ, tham số **true** yêu cầu ưu tiên direct cho các phương thức lựa chọn mặc định như **buffer()**. Điều đó **không làm heapBuffer() trở thành direct** hoặc thay đổi yêu cầu explicit của directBuffer().

## 4. Trục thứ hai: pooling và cấp phát không pooling

### Không pooling

Khi dùng **UnpooledByteBufAllocator**, một yêu cầu mới thường đi theo đường cấp phát bộ nhớ cho buffer đó. Khi reference count về zero, vùng nhớ được trả lại theo cơ chế tương ứng với heap/direct và JVM/Netty. Điều này **không có nghĩa RSS của process giảm ngay**, vì GC, allocator của JVM hoặc hệ điều hành cũng có thể giữ trang nhớ.

### Có pooling

Với **PooledByteBufAllocator**, Netty quản lý những vùng nhớ lớn hơn rồi phân phối phần nhỏ theo các **size class** thích hợp. Khi một ByteBuf được release về reference count zero, vùng nhớ có thể trở thành **khả dụng để tái sử dụng** trong pool, thay vì phải trả ngay về hệ điều hành.

~~~mermaid
flowchart TD
    A["ctx.alloc().ioBuffer(512)"] --> B{"Allocator"}
    B -->|Pooled| C["Tìm vùng nhớ phù hợp trong pool/cache"]
    C --> D["ByteBuf được cấp cho pipeline"]
    D --> E["release() về refCnt=0"]
    E --> F["Vùng nhớ trở lại nơi có thể reuse"]
    F --> C
    B -->|Unpooled| G["Cấp phát buffer theo yêu cầu"]
    G --> H["ByteBuf được cấp cho pipeline"]
    H --> I["release() về refCnt=0"]
    I --> J["GC / native freeing theo cơ chế hiện hành"]
~~~

Sơ đồ là **mô hình khái niệm**. Các implementation có thể có nhánh không pooled cho kích thước đặc biệt, fallback khác nhau hoặc cơ chế dọn cache phức tạp hơn. Không khẳng định mọi buffer pooled luôn quay về đúng một thread-local cache.

### Mục tiêu chính của pool

Pool không làm byte của message nhỏ đi. Nó hướng đến **giảm chi phí lặp lại khi cấp phát/giải phóng** và trong nhiều workload có thể cải thiện throughput hoặc làm giảm biến động độ trễ.

Đổi lại, pool cần **metadata, vùng nhớ dự trữ, cơ chế quản lý cache và đồng bộ**. Bởi vậy **bộ nhớ được giữ lại để tái sử dụng** có thể cao hơn phần payload đang hoạt động ở một thời điểm.

## 5. PooledByteBufAllocator bên trong: arena, page, chunk, cache

Các chi tiết **arena/chunk/page/subpage/size class** và chính sách thread cache là implementation-specific, có thể thay đổi giữa các phiên bản Netty. Đây là mô hình tư duy hữu ích cho **Netty 4.1.x**, không phải cam kết mọi bản 4.1.x hoặc Netty 4.2+ có cấu trúc chính xác giống nhau.

### Arena

Một **arena** quản lý một tập tài nguyên trong pool. PooledByteBufAllocator có thể có các **heap arenas** và **direct arenas**. Mục đích có nhiều arena là hỗ trợ nhiều luồng cấp phát đồng thời, giảm tranh chấp tại một số điểm quản lý.

Số arena không phải số Channel, cũng không phải số ByteBuf đang tồn tại. Một allocator có thể quản lý nhiều arena và nhiều thread truy cập. Tăng arena theo thói quen không bảo đảm tăng throughput; mỗi arena có thể giữ tài nguyên dự trữ, làm tăng memory footprint.

### Chunk, page và size class

Về khái niệm, pool có thể chia tài nguyên lớn thành các phần nhỏ hơn phù hợp kích thước cấp phát. Một yêu cầu 300 byte không nhất thiết tiêu thụ một đơn vị vật lý đúng 300 byte; pool có thể **làm tròn/chuẩn hóa kích thước** theo size class.

Điều đó tạo ra hai nhóm chi phí:

1. **Internal fragmentation:** kích thước được pool cấp có thể lớn hơn số byte payload.
2. **Reserved but not currently used memory:** pool giữ chunk/page trống một phần để phục vụ cấp phát tiếp theo.

Không dùng số liệu payload bytes để suy ra ngay số byte Netty sẽ giữ trong direct memory.

### Thread-local cache

Để tránh đi qua đường điều phối pool chung cho mọi cấp phát nhỏ, implementation có thể dùng **cache gắn với thread**. Trong Netty server, worker **EventLoop** là những thread sống lâu, nên có thể hưởng lợi từ cache khi xử lý nhiều kết nối.

Tuy nhiên:

- Mỗi thread/cache có thể giữ một lượng bộ nhớ riêng.
- Tăng mạnh số EventLoop hoặc business thread sử dụng allocator có thể làm tăng số cache và memory footprint.
- Cache có chính sách ngưỡng, làm sạch và hoàn trả; hành vi chính xác phụ thuộc phiên bản và cấu hình.
- Một cache nóng không bảo đảm workload khác chạy trên thread khác có cùng tỷ lệ hit.

**Không tạo một PooledByteBufAllocator mới trong mỗi ChannelInitializer, mỗi handler hoặc mỗi request.** Điều đó có thể tạo ra nhiều pool/arena/cache độc lập và làm mất lợi ích reuse trên toàn service.

### Sự khác nhau giữa “buffer đã release” và “memory đã về OS”

~~~text
Giai đoạn A — đang sử dụng:
  ByteBuf refCnt=1
  Phần vùng nhớ đang phục vụ payload

Giai đoạn B — release:
  ByteBuf refCnt=0, không được truy cập tiếp
  Phần vùng nhớ có thể được tái sử dụng bởi pool

Giai đoạn C — pool tái sử dụng:
  Một buffer khác có thể nhận vùng nhớ tương ứng

Không được suy ra:
  release() ==> RSS giảm ngay
  release() ==> vùng nhớ cũ đã được xóa sạch về mặt bảo mật
~~~

Sự khác nhau giữa **lifetime của object** và **lifetime của vùng nhớ dự trữ trong pool** là cơ sở để giải thích memory metric khi chạy Netty lâu dài.

## 6. UnpooledByteBufAllocator: đơn giản hơn, nhưng không miễn phí

**UnpooledByteBufAllocator** bỏ qua mô hình arena/chunk/cache của PooledByteBufAllocator khi cấp phát ByteBuf. Đây có thể là lựa chọn hợp lý nếu:

- Workload rất ít cấp phát, tạo buffer không thường xuyên.
- Ứng dụng có một số buffer lớn, sống lâu, không hưởng lợi rõ ràng từ size classes/cache.
- Phép đo cho thấy pool giữ lại quá nhiều bộ nhớ so với tài nguyên/container được cấp.
- Cần baseline để đánh giá lợi ích thực sự của pooling.

Nhưng “unpooled” **không đồng nghĩa**:

- Không có wrapper/metadata trên Java heap.
- Không dùng direct memory.
- Không cần gọi release().
- Cấp phát luôn nhanh hơn pooled.
- Bộ nhớ luôn được hệ điều hành thu hồi ngay khi gọi release().

Trong workload cấp phát hàng triệu ByteBuf ngắn hạn, unpooled có thể tạo thêm chi phí native allocation hoặc GC. Điều này **phải đo**, không kết luận dựa vào tên class.

### Unpooled utility không phải UnpooledByteBufAllocator

Đây là hai đoạn có ý nghĩa khác nhau:

~~~java
ByteBuf a = Unpooled.wrappedBuffer(existingArray);
ByteBuf b = new UnpooledByteBufAllocator(true).directBuffer(256);
~~~

**a** có thể **wrap mảng đang tồn tại** và chia sẻ nội dung với array; nó không nhất thiết thực hiện một allocation mới cho payload. **b** yêu cầu một direct ByteBuf thông qua allocator không pooling. Phân biệt rõ:

- **Wrap**: tạo view/wrapper theo contract.
- **Copy**: tạo bản sao dữ liệu độc lập.
- **Allocate**: lấy một vùng dung lượng cho việc ghi mới.

Trong code production, tránh tạo **new UnpooledByteBufAllocator(...)** liên tục; một allocator có thể được giữ và tái sử dụng như một thành phần cấu hình chung, dù nó không có pool memory theo cùng nghĩa.

## 7. Bảng so sánh Pooled và Unpooled

| Tiêu chí | **PooledByteBufAllocator** | **UnpooledByteBufAllocator** |
| --- | --- | --- |
| Cơ chế chính | Tái sử dụng vùng nhớ qua pool/size class/cache | Cấp phát theo yêu cầu, không dùng arena pool như pooled allocator |
| Heap buffer | Có | Có |
| Direct buffer | Có | Có |
| refCnt và release | Vẫn phải đúng | Vẫn phải đúng |
| Chi phí cấp phát lặp lại | Có thể thấp hơn khi reuse tốt | Có thể cao hơn khi phải cấp phát thường xuyên |
| Bộ nhớ được giữ lại sau release | Có thể giữ đáng kể để tái sử dụng | Không giữ trong PooledByteBufAllocator pool; JVM/OS vẫn có thể giữ |
| Thread-local cache | Có thể sử dụng tùy cấu hình | Không sử dụng cùng cơ chế cache pool |
| Fragmentation/metadata | Có overhead từ size class, arena, cache | Có overhead từ allocator nền, object và memory manager |
| Dễ nhận biết bằng memory metric | Có metric pool, arenas và memory reserved | Có thể có metric cấp phát, nhưng không có cấu trúc arenas như pooled |
| Workload tiềm năng | I/O có nhiều ByteBuf sống ngắn, cấp phát lặp lại | Ít cấp phát, yêu cầu đơn giản, thử baseline/tối ưu footprint |
| Nguyên nhân leak | Không release hoặc giữ trong queue | Không release hoặc giữ trong queue |
| Quyết định cuối | Benchmark đúng tải/latency/memory budget | Benchmark đúng tải/latency/memory budget |

**Không có khuyến nghị tuyệt đối rằng “pooled luôn nhanh hơn” hoặc “unpooled luôn tiết kiệm RAM hơn”.** Các hệ quả phụ thuộc kích thước buffer, lifetime, tần suất allocation, số thread, direct/heap, CPU, GC, TLS và hành vi của kernel/network.

## 8. Cấu hình mặc định và lựa chọn allocator cho Channel

### Đừng tự đoán mặc định của một phiên bản Netty

Ở các bản Netty 4.1 thông dụng, allocator mặc định của framework thường là **pooled**, nhưng điều này có thể bị thay đổi qua cấu hình hệ thống hoặc phiên bản. Một số đường tạo buffer cũng có thể chủ động dùng implementation khác.

**Đừng dựa vào tên framework để kết luận chắc chắn mọi ByteBuf của ứng dụng đều được pooled**. Hãy kiểm tra chính **Channel allocator**, code codec và các lời gọi factory cụ thể của phiên bản đang triển khai.

~~~java
ByteBufAllocator allocator = channel.alloc();
System.out.println(allocator.getClass().getName());
System.out.println(allocator.isDirectBufferPooled());
~~~

**isDirectBufferPooled()** diễn tả thuộc tính allocator; nó không nói mọi buffer do chương trình tạo qua **Unpooled**, **wrappedBuffer** hoặc thư viện thứ ba đều dùng allocator này.

### Chỉ định allocator cho accepted Channel

Với **ServerBootstrap** của TCP:

~~~java
ByteBufAllocator sharedAllocator = new PooledByteBufAllocator(true);

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOCATOR, sharedAllocator)
    .childHandler(childInitializer);
~~~

**childOption(ChannelOption.ALLOCATOR, ...)** áp dụng cho **accepted child Channel**. Các **ctx.alloc()** trong child pipeline sử dụng allocator của Channel tương ứng. Các codec thường dùng allocator của context khi tạo buffer, nhưng một handler có thể cố tình dùng một allocator khác; phải đọc code thật nếu cần phân tích đầy đủ.

Nếu muốn cấu hình allocator cho chính **parent ServerChannel**, API phù hợp là **option(...)**, không phải childOption(...). Với **Bootstrap** của TCP client hoặc UDP Channel, dùng **option(ChannelOption.ALLOCATOR, ...)** cho Channel được bootstrap tạo.

### Chỉ dùng một shared instance hợp lý

~~~text
GOOD:
  Một allocator service-scoped
      -> Child Channel A -> ctx.alloc()
      -> Child Channel B -> ctx.alloc()
      -> Child Channel C -> ctx.alloc()

BAD:
  Mỗi request -> new PooledByteBufAllocator()
  Mỗi handler -> new PooledByteBufAllocator()
  Mỗi Channel -> new PooledByteBufAllocator()
~~~

Allocator được chọn là một phần **cấu hình tài nguyên của service**, không phải một đối tượng nên tạo theo vòng đời ngắn của request. Nếu dùng các allocator chia sẻ mặc định của Netty thì cũng không cần tự tạo thêm chỉ để “kích hoạt pool”.

## 9. API cấp phát thực tế trong một handler

Trong handler, các cách phổ biến:

~~~java
ByteBuf heap = ctx.alloc().heapBuffer(128);
ByteBuf direct = ctx.alloc().directBuffer(128);
ByteBuf io = ctx.alloc().ioBuffer(128);
~~~

Mỗi buffer tạo ra đều phải có **đường ownership hợp lệ**:

~~~java
ByteBuf response = ctx.alloc().ioBuffer(256);
try {
    response.writeByte(0x01);
    response.writeInt(42);
    // Tính checksum hoặc encode dữ liệu...
} finally {
    response.release(); // Chỉ khi không chuyển ownership đi.
}
~~~

Nếu muốn gửi response:

~~~java
ByteBuf response = ctx.alloc().ioBuffer(64);
response.writeByte(0x01);
response.writeInt(42);
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
// KHÔNG release(response): ownership đã chuyển sang outbound pipeline.
~~~

Hai đoạn code là **hai hành trình thay thế nhau**, không phải các bước liên tiếp cho cùng một ByteBuf. Một buffer đã chuyển cho outbound pipeline sẽ được quản lý theo write/flush/failure contract của Netty. **Không tự release trong listener của Future** cho chính ownership đã chuyển.

### Cấp phát trước khi biết kích thước payload

Với protocol có length prefix, có thể yêu cầu một buffer đủ để ghi cả header và payload:

~~~java
int payloadBytes = payload.length;
if (payloadBytes < 0 || payloadBytes > MAX_PAYLOAD_BYTES) {
    throw new IllegalArgumentException("Payload too large");
}

ByteBuf frame = ctx.alloc().ioBuffer(Integer.BYTES + payloadBytes);
frame.writeInt(payloadBytes);
frame.writeBytes(payload);
ctx.writeAndFlush(frame);
~~~

Đây là đoạn minh họa giả định **payload** và **MAX_PAYLOAD_BYTES** đã được định nghĩa trong handler. Kiểm tra giới hạn **trước khi cấp phát** quan trọng hơn việc cố chọn allocator “nhanh” để chấp nhận payload không kiểm soát.

### Đặt initialCapacity và maxCapacity hợp lý

**capacity** là dung lượng hiện có, **writerIndex** là phạm vi đã ghi, **readerIndex** là phạm vi chưa đọc. Một buffer có capacity lớn không có nghĩa toàn bộ bytes của nó đã là payload hợp lệ.

**maxCapacity** hạn chế khả năng mở rộng của ByteBuf; nó không phải giới hạn số lượng message pending hay tổng direct memory của service. Kiểm tra **kích thước message** và **số lượng buffer sống đồng thời** vẫn phải làm ở tầng ứng dụng.

## 10. Ví dụ Netty TCP: đổi pooled/unpooled mà giữ nguyên protocol

Server ở ví dụ này nhận frame TCP dạng **4 byte chiều dài payload (big-endian) + payload**, sau đó trả lại cùng payload trong một frame mới. Mục đích là thay đổi **chiến lược allocation** nhưng không đổi framing, codec hay hành vi request-response.

Trên command line:

~~~text
java -Ddemo.allocator=pooled   AllocatorEchoServer
java -Ddemo.allocator=unpooled AllocatorEchoServer
~~~

Các lệnh mang tính minh họa cú pháp JVM. Khi ứng dụng dùng Gradle/Maven hoặc jar có dependency, hãy chạy theo classpath/build của dự án. Chỉ chạy **một server tại một thời điểm** trên cổng **127.0.0.1:9000**.

### AllocatorEchoServer.java

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.ByteBufAllocatorMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.net.InetSocketAddress;
import java.util.Locale;

public final class AllocatorEchoServer {
    static final int MAX_PAYLOAD = 4096;
    static final int MAX_FRAME = Integer.BYTES + MAX_PAYLOAD;

    // Handler mới cho mỗi Channel, không có state dùng chung.
    static final class FrameEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf payload) {
            int size = payload.readableBytes();
            // Frame decoder đã giới hạn kích thước, nhưng kiểm tra
            // lại giữ contract ở ranh giới business.
            if (size > MAX_PAYLOAD) {
                ctx.close();
                return;
            }

            // Không giữ payload sau callback auto-release.
            // Tạo một response độc lập từ allocator của child Channel.
            ByteBuf reply = ctx.alloc().ioBuffer(Integer.BYTES + size);
            try {
                reply.writeInt(size);
                // Overload có srcIndex: không đổi readerIndex payload.
                reply.writeBytes(payload, payload.readerIndex(), size);
            } catch (RuntimeException failure) {
                reply.release(); // Chưa transfer cho outbound.
                throw failure;
            }

            // Ownership reply chuyển sang outbound pipeline.
            ctx.writeAndFlush(reply)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }

    static ByteBufAllocator createAllocator(String mode) {
        switch (mode.toLowerCase(Locale.ROOT)) {
            case "pooled":
                return new PooledByteBufAllocator(true);
            case "unpooled":
                return new UnpooledByteBufAllocator(true);
            default:
                throw new IllegalArgumentException(
                    "demo.allocator must be pooled or unpooled");
        }
    }

    static void printAllocatorMetrics(ByteBufAllocator alloc) {
        ByteBufAllocatorMetric metric;
        if (alloc instanceof PooledByteBufAllocator) {
            PooledByteBufAllocatorMetric pooled =
                ((PooledByteBufAllocator) alloc).metric();
            metric = pooled;
            System.out.println("Heap arenas=" +
                pooled.numHeapArenas() +
                ", direct arenas=" + pooled.numDirectArenas());
        } else if (alloc instanceof UnpooledByteBufAllocator) {
            metric = ((UnpooledByteBufAllocator) alloc).metric();
        } else {
            System.out.println("No allocator-specific metric");
            return;
        }

        System.out.println("Allocator-reported heap bytes=" +
            metric.usedHeapMemory());
        System.out.println("Allocator-reported direct bytes=" +
            metric.usedDirectMemory());
    }

    public static void main(String[] args) throws InterruptedException {
        String mode = System.getProperty("demo.allocator", "pooled");
        // Một allocator share cho tất cả child Channel trong demo.
        ByteBufAllocator allocator = createAllocator(mode);
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.ALLOCATOR, allocator)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME, 0, Integer.BYTES,
                                    0, Integer.BYTES))
                            .addLast("echo", new FrameEchoHandler());
                    }
                });

            Channel listening = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Chỉ main thread chờ bind.
                .channel();

            System.out.println("Allocator mode=" + mode);
            printAllocatorMetrics(allocator);
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
            printAllocatorMetrics(allocator);
        }
    }
}
~~~

### Điều gì thực sự thay đổi?

- **Protocol không đổi:** TCP frame vẫn có length prefix bốn byte và payload.
- **Frame decoder không đổi:** một TCP read có thể chỉ chứa một phần frame; decoder phát message khi đủ byte.
- **Business handler không đổi:** chỉ đọc ByteBuf đã được decode rồi cấp một ByteBuf phản hồi.
- **Allocator khác nhau:** mỗi accepted Channel được cấu hình cùng một allocator kiểu pooled hoặc unpooled; lời gọi **ctx.alloc().ioBuffer(...)** đi qua allocator đó.
- **Reference counting không đổi:** decoder/buffer inbound được quản lý theo hợp đồng; **FrameEchoHandler** auto-release inbound, còn outbound pipeline nhận ownership của reply.

### Vì sao không tạo reply bằng Unpooled.copiedBuffer?

Nếu handler luôn viết:

~~~java
ByteBuf reply = Unpooled.copiedBuffer(bytes);
~~~

thì kết quả test đổi **ChannelOption.ALLOCATOR** không còn phản ánh toàn bộ cấp phát outbound của handler. Tạo qua **ctx.alloc()** là cách để chính sách allocator cấp Channel phát huy tác dụng. Điều đó không cấm dùng Unpooled khi có lý do đặc biệt, nhưng phải nhận diện đây là một lựa chọn riêng.

### Client kiểm thử bằng Java Socket

Client đơn giản sử dụng TCP socket chuẩn, gửi ba byte "HEY":

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class AllocatorEchoClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());
            DataInputStream in =
                new DataInputStream(socket.getInputStream());

            byte[] request = "HEY".getBytes(StandardCharsets.UTF_8);
            out.writeInt(request.length); // Big-endian 4 byte.
            out.write(request);
            out.flush();

            int length = in.readInt();
            if (length < 0 || length > 4096) {
                throw new IllegalStateException("Invalid length: " + length);
            }
            byte[] response = new byte[length];
            in.readFully(response);
            System.out.println(
                new String(response, StandardCharsets.UTF_8));
            // HEY
        }
    }
}
~~~

**Giới hạn:** Ví dụ chỉ bind loopback và không bật TLS/xác thực, không giới hạn số kết nối hay request rate, không triển khai graceful drain/timeout đầy đủ. Nó phù hợp để tìm hiểu allocator và framing, chưa phải server production.

## 11. Kiểm thử với JUnit 5: cả pooled lẫn unpooled đều đúng chức năng

Allocator ảnh hưởng **cách có được bộ nhớ**, không được thay đổi **nội dung giao thức** hay hợp đồng ownership. Dùng cùng một bộ test với hai allocator là cách tốt để bảo đảm code handler không phụ thuộc vào một implementation cụ thể.

### 11.1. Kiểm tra heap, direct và reference count

**AllocatorBasicsTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AllocatorBasicsTest {
    private static ByteBufAllocator[] allocators() {
        return new ByteBufAllocator[] {
            new PooledByteBufAllocator(true),
            new UnpooledByteBufAllocator(true)
        };
    }

    @Test
    void bothAllocatorsProvideHeapAndDirectBuffers() {
        for (ByteBufAllocator allocator : allocators()) {
            ByteBuf heap = allocator.heapBuffer(16, 16);
            ByteBuf direct = allocator.directBuffer(16, 16);
            try {
                assertFalse(heap.isDirect());
                assertTrue(direct.isDirect());

                heap.writeInt(12345);
                direct.writeInt(12345);
                assertEquals(12345, heap.readInt());
                assertEquals(12345, direct.readInt());
            } finally {
                heap.release();
                direct.release();
            }
            assertEquals(0, heap.refCnt());
            assertEquals(0, direct.refCnt());
        }
    }

    @Test
    void retainedViewCanOutliveOriginalOwnership() {
        for (ByteBufAllocator allocator : allocators()) {
            ByteBuf parent = allocator.buffer(16, 16);
            ByteBuf view = null;
            boolean originalOwned = true;
            try {
                parent.writeBytes(new byte[] {1, 2, 3, 4});
                view = parent.retainedSlice(1, 2);
                parent.release(); // Trả ownership của parent.
                originalOwned = false;

                assertEquals(2, view.readableBytes());
                assertEquals(2, view.readUnsignedByte());
                assertEquals(3, view.readUnsignedByte());
            } finally {
                // Nếu exception xảy ra trước bước trả ownership parent.
                if (originalOwned) {
                    parent.release();
                }
                if (view != null) {
                    view.release();
                }
            }
            assertEquals(0, parent.refCnt());
        }
    }
}
~~~

**Cần hiểu:** Cả pooled và unpooled buffer đều được dùng qua ByteBuf API và cần release ownership. **retainedSlice** là view cùng dữ liệu có reference hợp lệ; không được dùng slice thường sau khi vùng nguồn có thể về refCnt=0.

Biến **originalOwned** theo dõi reference của parent mà test còn nắm giữ; reference của view luôn có một đường release riêng. Mục tiêu là minh họa tính đúng đắn của API và nghĩa của reference count; không dùng **refCnt() > 0** như bộ nhận diện owner trong logic business thông thường.

### 11.2. EmbeddedChannel xác minh child pipeline với cả hai allocator

**AllocatorEchoServerTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class AllocatorEchoServerTest {
    @Test
    void sameFrameRoundTripWorksWithBothAllocators() {
        ByteBufAllocator[] allocators = {
            new PooledByteBufAllocator(true),
            new UnpooledByteBufAllocator(true)
        };

        for (ByteBufAllocator allocator : allocators) {
            EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                    AllocatorEchoServer.MAX_FRAME,
                    0, Integer.BYTES, 0, Integer.BYTES),
                new AllocatorEchoServer.FrameEchoHandler());
            // Channel config quyết định ctx.alloc() trong handler.
            channel.config().setAllocator(allocator);

            ByteBuf input = channel.alloc().ioBuffer(8, 8);
            ByteBuf output = null;
            try {
                input.writeInt(4);
                input.writeBytes(
                    "PING".getBytes(StandardCharsets.UTF_8));

                channel.writeInbound(input); // Chuyển ownership input.
                output = channel.readOutbound();
                assertNotNull(output);
                assertEquals(4, output.readInt());
                assertEquals("PING",
                    output.toString(StandardCharsets.UTF_8));
                assertNull(channel.readOutbound());
            } finally {
                if (output != null) {
                    output.release(); // Test sở hữu từ readOutbound.
                }
                channel.finishAndReleaseAll();
            }
            assertEquals(0, input.refCnt());
        }
    }
}
~~~

**Phân tích ownership trong test:**

1. Test tạo ByteBuf input bằng **channel.alloc()**.
2. **writeInbound(input)** chuyển quyền xử lý cho pipeline.
3. Frame decoder phát payload ByteBuf; **FrameEchoHandler** đọc rồi auto-release payload theo **SimpleChannelInboundHandler**.
4. Handler tạo ByteBuf reply riêng bằng **ctx.alloc()** và chuyển nó sang outbound.
5. **readOutbound()** giao ownership reply cho test; test phải release sau khi kiểm tra.
6. **finishAndReleaseAll()** dọn những message còn lại nếu có.

**EmbeddedChannel không thực hiện socket I/O thực**, do đó test này xác minh framing, allocator selection và ownership ở cấp handler; không chứng minh một allocator tốt hơn về throughput hay giảm CPU trong production.

### 11.3. Test số lượng allocation không phải phép benchmark

Tạo vài chục buffer trong test rồi đo thời gian bằng **System.nanoTime()** có thể chỉ đo JIT warmup, GC, scheduler hoặc công việc ngẫu nhiên, không phải khác biệt allocator. Nếu cần so sánh, dùng benchmark có warmup, lặp lại, định nghĩa workload cụ thể và đo nhiều chỉ số; phần tiếp theo đề xuất quy trình phù hợp.

## 12. Đọc metric allocator nhưng đừng diễn giải nhầm

### Metric trực tiếp từ Netty

**PooledByteBufAllocator.metric()** trả về metric của allocator pooled. Trong các API Netty 4.1.x, những điểm quan sát hữu ích gồm:

- **usedHeapMemory()**, **usedDirectMemory()**: lượng bộ nhớ do allocator báo cáo theo cách nó quản lý.
- **numHeapArenas()**, **numDirectArenas()**: số arena đã cấu hình.
- Một số metric khác liên quan cache hoặc arena có thể có tùy phiên bản.

**UnpooledByteBufAllocator.metric()** cung cấp các thông tin cấp phát tương ứng mà implementation có hỗ trợ, nhưng không có cấu trúc pooled arena để diễn giải như pooled allocator.

**Quan trọng:** allocator-reported memory **không đồng nghĩa “tổng byte payload hiện còn refCnt>0”**. Pool có thể giữ vùng nhớ trống để tái sử dụng. Metric cũng không nhất thiết bao gồm toàn bộ **RSS**, memory của socket kernel, stack thread, TLS native, JIT, code cache, direct memory tạo ngoài allocator này hoặc vùng do thư viện khác nắm giữ.

### Một ví dụ quan sát

~~~text
T0: Service mới khởi động, pool đang lạnh.
T1: Tải tăng, nhiều ByteBuf được cấp phát.
T2: Kết nối giảm, tất cả request đã hoàn thành.

Tại T2:
  refCnt của mọi request buffer đã được trả đúng,
  nhưng usedDirectMemory() và RSS có thể vẫn cao hơn T0.

Đây có thể là pool giữ memory để reuse, không tự động
chứng minh có leak. Cần quan sát thêm theo thời gian.
~~~

### Ba nhóm chỉ số khác nhau

| Nhóm | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| **Allocator / pool** | usedDirectMemory, arena count | Pool đã dự trữ/quản lý bao nhiêu tài nguyên? |
| **JVM và process** | heap used/committed, GC pauses, process RSS, native memory | Toàn process có bao nhiêu áp lực bộ nhớ? |
| **Ứng dụng/protocol** | số Channel, pending outbound bytes, queue tasks, số frame/s, payload distribution | Có bao nhiêu công việc và buffer còn được tham chiếu? |

Không cộng trực tiếp tất cả giá trị từ ba nhóm như thể chúng là các khối bộ nhớ rời nhau: một số metric có thể **đếm trùng các vùng nhớ** hoặc phản ánh khái niệm reserved vs used khác nhau.

### Công cụ vận hành bổ sung

Tùy JVM và triển khai, có thể dùng **JFR**, **jcmd**, **Native Memory Tracking** (nếu đã bật), số liệu container memory, OS RSS, GC log và allocator metric. Các metric của **BufferPoolMXBean** có phạm vi phụ thuộc JVM và đường cấp phát; không nên giả định chúng thống kê chính xác mọi vùng direct memory mà Netty hoặc native library quản lý.

## 13. Vì sao release đúng mà direct memory vẫn tăng?

Có nhiều nguyên nhân khác nhau cần phân loại:

### 13.1. Pool mở rộng đến mức cân bằng tải

Tải tăng từ 1.000 lên 20.000 kết nối, size mix phong phú hơn, các thread mới bắt đầu cấp phát. Pool có thể dành thêm tài nguyên để giữ khả năng tái sử dụng. Sau khi tải giảm, những vùng này có thể không được hoàn trả ngay.

**Dấu hiệu cần kiểm tra:** allocator-reported memory tăng trong warmup và ổn định sau nhiều chu kỳ tải, trong khi outstanding messages/queues trở về mức thấp.

### 13.2. Outstanding ByteBuf thực sự còn sống

Khi client đọc chậm, **ChannelOutboundBuffer** hoặc queue nghiệp vụ giữ ByteBuf chưa hoàn tất. Buffer chưa thể release chỉ vì bạn thấy memory cao. Đây là **retention do backpressure**, không nhất thiết là “quên gọi release”.

**Dấu hiệu:** outbound bytes pending và số write futures chưa hoàn tất tăng theo thời gian; một số client không writable.

### 13.3. Leak reference count

Handler inbound nuốt ByteBuf mà không release; task async retain nhưng không release khi timeout; outbound handler từ chối write mà không trả ownership; hoặc một ByteBufHolder bị giữ trong Map.

**Dấu hiệu:** memory và số reference còn giữ tăng dù traffic đã ngừng, resource leak detector có thể báo, test refCnt không về zero sau khi hoàn tất các nhánh.

### 13.4. Nhiều allocator hoặc nhiều caches

Code tạo **new PooledByteBufAllocator(...)** theo connection/task. Mỗi allocator có thể hình thành metadata/arena và cache riêng, làm footprint tăng ngay cả khi mỗi buffer đều release đúng.

**Dấu hiệu:** rất nhiều instance allocator xuất hiện trong profiler/heap dump hoặc code review; sửa bằng allocator dùng chung và cấu hình Channel rõ ràng.

### 13.5. Không phải ByteBuf

Memory tăng có thể do **JVM heap**, **TLS state**, **thread stacks**, **ByteBuffer khác**, mmap, native library, socket buffers hoặc chính business cache. Chỉ kiểm tra pooled metric mà bỏ qua các nguồn khác sẽ dẫn đến kết luận sai.

## 14. Reference counting giống nhau cho pooled và unpooled

Cả hai allocator đều trả về **ByteBuf theo hợp đồng reference counting của Netty**. Việc pooled có memory reuse không cho phép bỏ qua release.

### Khi chỉ đọc rồi chuyển tiếp inbound

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof ByteBuf) {
        recordSize(((ByteBuf) msg).readableBytes());
    }
    ctx.fireChannelRead(msg); // Chuyển ownership cho handler tiếp theo.
    // Không release(msg) sau forward.
}
~~~

### Khi handler nuốt một ByteBuf

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isUnsupported(msg)) {
        ReferenceCountUtil.release(msg);
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

Đoạn code giả định **recordSize(...)** và **isUnsupported(...)** là hàm ứng dụng. Dù buffer được pooled hay unpooled, nguyên tắc **forward hoặc consume** vẫn không đổi.

### Khi SimpleChannelInboundHandler auto-release

~~~java
final class EchoBuffer
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Lớp nền sẽ release inbound msg sau callback.
        // Outbound cần reference hợp lệ của riêng nó.
        ctx.writeAndFlush(msg.retainedDuplicate())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

**Không release thêm msg trong channelRead0** vì mặc định **SimpleChannelInboundHandler** quản lý inbound auto-release. **retainedDuplicate()** giữ ownership cần thiết cho outbound trong khi inbound reference được trả sau callback.

### Khi giữ buffer qua boundary bất đồng bộ

~~~java
ByteBuf retained = msg.retainedDuplicate();
try {
    boundedExecutor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException reject) {
    retained.release();
}
~~~

Mẫu giả định biến **msg**, **boundedExecutor** và phương thức **process** đã tồn tại trong ngữ cảnh; executor có thread và queue giới hạn. Nếu task đã được nhận nhưng bị hủy trước khi chạy, code production còn cần cơ chế cleanup của **các task bị lấy khỏi hàng đợi**. **Retain giữ memory sống, không làm ByteBuf tự thread-safe** khi nhiều thread cùng sửa dữ liệu.

### Khi writeAndFlush trả về ChannelFuture

~~~java
ChannelFuture future = ctx.writeAndFlush(buffer);
future.addListener(done -> {
    if (!done.isSuccess()) {
        logWriteFailure(done.cause());
    }
    // Không release(buffer) ở đây: ownership đã chuyển cho outbound.
});
~~~

**Future success** báo kết quả thao tác ghi cục bộ theo Netty/transport, không phải ACK ứng dụng. **Pooled** và **unpooled** không thay đổi ngữ nghĩa ChannelFuture.

## 15. Backpressure thường quan trọng hơn tối ưu allocation nhỏ

Giả sử một Netty server nhận 100.000 request/s và ghi 100.000 response/s; một nhóm client đọc chậm. Dù pooled allocator cấp phát rất nhanh, các phản hồi vẫn có thể tích tụ trong outbound queue.

~~~mermaid
flowchart LR
    A["Producer 100k msg/s"] --> B["ctx.writeAndFlush"]
    B --> C["Outbound pending queue"]
    C --> D["Client đọc chậm"]
    C --> E["Nhiều ByteBuf còn được sở hữu hợp lệ"]
    E --> F["Direct/heap memory tăng"]
~~~

**Pooling tối ưu cách cấp phát, không tạo năng lực network bandwidth.** Nếu tốc độ sản sinh message lớn hơn tốc độ tiêu thụ, queue sẽ tăng trừ khi có điều tiết.

Cần:

- **WriteBufferWaterMark** và **Channel.isWritable()** để theo dõi trạng thái writable.
- **channelWritabilityChanged(...)** để xem xét tiếp tục nguồn phát khi có năng lực.
- Queue bounded ở tầng ứng dụng, giới hạn số byte/message outstanding.
- Giảm/từ chối/tạm ngừng đọc request khi thích hợp, với điều kiện khôi phục đọc rõ ràng.
- Timeout và policy xử lý client quá chậm, tránh giữ Channel và buffer vô hạn.

**Không “chữa” outbound queue bằng cách gọi release() thủ công lên ByteBuf mà pipeline còn sở hữu**. Làm vậy có thể gây use-after-release. Giảm nguồn phát và đóng/hoàn tất những công việc theo contract mới là hướng đúng.

## 16. TLS và codec ảnh hưởng lựa chọn allocator thế nào?

### TLS

**SslHandler** tạo và quản lý buffer phục vụ TLS handshake và encrypt/decrypt theo API của nó. Nếu production dùng TLS, workload allocation khác rõ rệt so với echo TCP plaintext: record sizes, handshake bursts, buffers nội bộ và CPU mã hóa đều có thể thay đổi.

Một phép benchmark không TLS **không đủ** để chọn pooled/unpooled cho server TLS production. Đồng thời, **TCP accept/connect success không chứng minh TLS handshake success**; cần theo dõi handshake riêng.

### Codec và framing

**ByteToMessageDecoder** có thể giữ cumulation của nhiều TCP reads. Frame decoder có thể tạo **retained slice** hoặc copy; **StringDecoder** chuyển ByteBuf thành String; encoder tạo output ByteBuf. Mỗi handler có allocation pattern khác nhau.

Khi so sánh allocator, phải giữ cố định:

- Giao thức và loại decoder/encoder.
- Payload distribution, số frame/s và tỷ lệ frame chia đoạn.
- TLS/compression bật hay tắt.
- Số Channel/EventLoop và concurrency nghiệp vụ.
- Trạng thái warmup và các giới hạn memory.

**Những buffer được tạo ngoài ctx.alloc()** không nhất thiết chịu ảnh hưởng của ChannelOption.ALLOCATOR. Nếu trong code một decoder tự gọi **Unpooled.buffer(...)**, đổi cấu hình Channel có thể không thay đổi buffer ấy.

### UDP

UDP thường nhận **DatagramPacket** với **content()** là ByteBuf. Có thể tạo outbound datagram bằng:

~~~java
ByteBuf bytes = ctx.alloc().ioBuffer(payload.length);
bytes.writeBytes(payload);
DatagramPacket packet = new DatagramPacket(bytes, recipient);
ctx.writeAndFlush(packet);
~~~

Đoạn minh họa giả định **payload** là byte[], **recipient** là SocketAddress hợp lệ, và pipeline/Channel là UDP. DatagramPacket là **ByteBufHolder** reference-counted; sau writeAndFlush, ownership chuyển sang outbound. Nếu handler inbound nhận DatagramPacket qua **SimpleChannelInboundHandler**, lớp nền sẽ auto-release inbound packet; khi cần tái sử dụng nội dung cho outbound phải retain/copy phù hợp.

UDP writeFuture success cũng **không chứng minh datagram đã tới peer**. Pooling, reference count và network delivery là những vấn đề riêng.

## 17. Quy trình benchmark pooled và unpooled có thể tin cậy

### Bước 1 — Đặt mục tiêu và phạm vi

Ví dụ mục tiêu của hệ thống:

- 10.000 kết nối TCP đồng thời, 40% idle.
- 80.000 message/s ở trạng thái ổn định.
- 99% payload dưới 512 byte, 1% payload từ 4–16 KiB.
- TLS enabled, codec length-prefixed, p99 latency dưới SLO sản phẩm.
- Container được cấp CPU quota và memory limit xác định.

Các số này chỉ là **ví dụ mô tả workload**, không phải khuyến nghị cấu hình cho mọi ứng dụng.

### Bước 2 — Giữ cố định tất cả ngoại trừ allocator

Chạy cùng Java/JDK, Netty version, transport, TLS, serializer, number of EventLoops, CPU quota, heap/direct memory settings, client load generator và SLO.

Chọn hai biến thể:

~~~text
A: childOption(ChannelOption.ALLOCATOR, một shared PooledByteBufAllocator)
B: childOption(ChannelOption.ALLOCATOR, một shared UnpooledByteBufAllocator)
~~~

Hai dòng trên là **ký hiệu cấu hình cho phép thử**, không phải Java source statement đầy đủ để copy trực tiếp; code đầy đủ về **ChannelOption.ALLOCATOR** có ở mục 8 và mục 10.

### Bước 3 — Warmup đủ dài

Pool có thể xây dựng arena/cache và giữ memory qua vài chu kỳ. JVM cũng warmup JIT, GC và đường socket. Không trộn giai đoạn đầu với dữ liệu quyết định cuối cùng. Chạy các lần đo lặp lại và cân nhắc đổi thứ tự A/B để tránh sai lệch do thời gian, máy hoặc load generator.

### Bước 4 — Đo nhiều chỉ số cùng lúc

| Metric | Vì sao quan trọng |
| --- | --- |
| **Throughput thành công** | Số message/request hữu ích đã xử lý, không phải tổng request gồm lỗi |
| **p50/p95/p99 latency** | Đuôi độ trễ có thể xấu dù trung bình đẹp |
| **CPU sử dụng và GC pause** | Chi phí allocation/reclaim và cạnh tranh CPU |
| **Process RSS / container memory** | Memory budget thực tế của tiến trình |
| **Allocator usedDirectMemory / usedHeapMemory** | Mức reserve/usage theo allocator |
| **Pending outbound bytes / writable state** | Client chậm có thể che lấp tác dụng allocator |
| **Active Channels, frame size distribution** | Context tải để đối chiếu hai lần thử |
| **Leak detector / refCnt checks** | Tính đúng đắn lifecycle, độc lập với hiệu năng |
| **Error rate, timeout, disconnects** | Throughput cao nhưng lỗi nhiều không phải cải thiện |

### Bước 5 — Chọn dựa trên SLO và memory headroom

Nếu pooled cải thiện p99 và throughput mà memory vẫn trong budget, nó có thể đáng dùng. Nếu unpooled giảm footprint đáng kể nhưng tăng CPU/GC và làm trượt SLO, lựa chọn đó có thể không phù hợp. Ngược lại, nếu workload ít allocations và pool giữ quá nhiều memory, unpooled có thể tốt hơn.

**Không lấy một phép thử microbenchmark không có socket làm quyết định cuối cùng cho service TCP/UDP có TLS.** Unit test kiểm tra đúng; load test đo vận hành.

### Bảng dữ liệu *giả lập* để luyện phân tích

Bảng sau là **số minh họa giả lập**, không phải benchmark đã chạy:

| Biến thể | Throughput hữu ích | p99 | RSS process | GC pause | Nhận xét |
| --- | ---: | ---: | ---: | ---: | --- |
| Pooled direct | 80.000 msg/s | 18 ms | 1,4 GiB | Thấp | Có thể reuse tốt, footprint cao hơn |
| Unpooled direct | 76.000 msg/s | 25 ms | 1,0 GiB | Cao hơn | Footprint thấp hơn nhưng CPU/reclaim tăng |
| Pooled heap | 77.000 msg/s | 22 ms | 1,3 GiB | Khác | Ảnh hưởng phụ thuộc GC và I/O path |

**Không suy kết luận tổng quát từ bảng giả lập.** Trong thực tế số liệu có thể đảo chiều, tùy allocator configuration, GC, kernel, direct memory limit và kiểu message.

## 18. Sizing và ràng buộc tài nguyên

### Pooled memory không phải toàn bộ memory của process

Một Netty service có thể dùng:

1. JVM heap: object, decoder state, collection, wrapper, business cache.
2. Direct/native memory do allocator quản lý.
3. TLS/native library và các direct allocation khác.
4. Stack của EventLoop và business thread.
5. Kernel socket buffers, file descriptor và các tài nguyên OS.

Những giá trị này có thể xuất hiện trong các metric với phạm vi khác nhau, nên **không cộng mù quáng** mọi số liệu như thể chúng độc lập. Dùng **RSS/container memory** làm kiểm tra tổng thể, sau đó phân tích từng nguồn để tìm nguyên nhân.

### Direct-memory limit và container limit

JVM có tùy chọn như **-XX:MaxDirectMemorySize** để giới hạn các cơ chế direct memory tương ứng. Netty có thể có lựa chọn cấp phát native/no-cleaner và cấu hình nội bộ theo phiên bản; mức limit/hành vi OOM không nên suy chỉ từ một cờ JVM. Cần kiểm tra **JDK, Netty version, container memory limit** và metric trong triển khai thực.

**Không tăng direct memory limit chỉ để che một queue không giới hạn hoặc leak reference count.** Nếu payload hợp lệ có thể rất lớn, cần thêm giới hạn message, limits per Channel và concurrency. Nếu load generator đang làm đầy downstream queue, phải sửa flow control thay vì cấp vô hạn memory.

### Nhiều EventLoop và allocator caches

Số EventLoop ảnh hưởng số thread có thể cấp phát, kích thước caches và mức tranh chấp. **Số kết nối không trực tiếp bằng số thread**, và tăng worker count quá cao có thể làm tăng footprint/CPU context switching mà không cải thiện throughput.

Khi benchmark allocator, **giữ cố định số EventLoop**. Nếu thay cả số EventLoop và allocator cùng lúc, khó biết thay đổi kết quả đến từ đâu.

## 19. Lỗi thường gặp và cách xử lý

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ “pooled tức là direct” | Chọn sai buffer type | Phân biệt độc lập pooled/unpooled và heap/direct |
| Nghĩ UnpooledByteBufAllocator không cần release | Leak reference-counted ByteBuf | Luôn xác định owner và release đúng |
| Tạo PooledByteBufAllocator mỗi request | Nhiều pool/cache độc lập, overhead lớn | Dùng allocator chia sẻ theo service/Channel policy |
| Dùng ctx.alloc() trong một nơi, Unpooled.buffer() ở nơi khác mà không để ý | Benchmark allocator không kiểm soát | Thống kê các điểm cấp phát thực tế |
| Release buffer rồi vẫn ghi/đọc | IllegalReferenceCountException/use-after-release | Chuyển ownership rõ, không dùng object đã giải phóng |
| Forward rồi release cùng buffer | Double release hoặc downstream crash | Khi forward không release ownership đã chuyển |
| Dùng SimpleChannelInboundHandler nhưng quên auto-release | Dùng buffer sau callback | Retain/copy trước khi offload hoặc chuyển outbound |
| Gửi ByteBuf rồi release trong write listener | Double release | Outbound pipeline sở hữu message đã nhận |
| Pool memory vẫn cao sau traffic giảm, kết luận ngay leak | Điều tra sai | Phân biệt reserved pool, outstanding queue và leak |
| Metric pooled ổn nhưng RSS tăng | Bỏ qua heap/TLS/thread/socket/native khác | Kết hợp nhiều nguồn quan sát |
| Benchmark chỉ nhìn throughput trung bình | Bỏ qua p99, lỗi và footprint | Đo SLO, CPU, GC, RSS, memory và queue |
| Tăng memory để xử lý client đọc chậm | Queue tiếp tục phình | Backpressure và limits |
| Đọc ByteBuf sau refCnt=0 vì “pool còn giữ memory” | Truy cập trái ownership; data có thể bị reuse | Không được dùng ByteBuf đã release |
| Coi clear() là xóa dữ liệu bí mật | Dữ liệu có thể còn nằm trong vùng nhớ | Có chính sách xử lý secret riêng |

### Truy tìm memory leak bằng một quy trình ngắn

1. Xác định **allocator thực tế** và các buffer được cấp phát qua Channel hay Unpooled.
2. Xác định **kiểu buffer**: heap/direct, pooled/unpooled, derived view, ByteBufHolder.
3. Vẽ **ownership** qua inbound decoder, business handler, outbound encoder và task async.
4. Kiểm tra các nhánh **success, failure, timeout, reject, close, shutdown** có release cân bằng.
5. Quan sát **pending queue, allocator metrics, RSS và GC** dưới tải cố định.
6. Dùng **EmbeddedChannel** để cô lập handler; dùng integration/load test với socket thật để kiểm tra pressure và lifecycle.

### Leak detection

Netty có **ResourceLeakDetector**, ví dụ cấu hình JVM cho test:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Mức theo dõi cao hơn giúp tìm leak nhưng có overhead; không bật tùy tiện ở production. Leak detector có thể sampling và không phát hiện ngay mọi trường hợp một ByteBuf bị giữ mãi trong queue vì object ấy chưa trở thành ứng viên GC.

### Tái sử dụng pooled memory không xóa dữ liệu bảo mật

Khi vùng nhớ trở lại pool, nó có thể được dùng cho một request hoặc Channel khác. **Không giả định rằng release() luôn zero-fill hoặc xóa an toàn dữ liệu nhạy cảm.** Tránh log/dump payload bí mật; với dữ liệu đặc biệt nhạy cảm, phải xây dựng chính sách riêng về phạm vi lưu trữ, ghi đè/xóa vùng đã sở hữu trước khi release khi phù hợp và kiểm tra các bản copy còn tồn tại. Các thao tác **clear()** hoặc tăng readerIndex chỉ thay đổi chỉ mục, không xóa byte vật lý.

## 20. Bài tập thực hành

### Bài tập A — Ma trận bốn lựa chọn

Hãy tạo bốn ByteBuf: pooled-heap, pooled-direct, unpooled-heap, unpooled-direct. In **isDirect()**, **capacity**, **maxCapacity**, **readerIndex**, **writerIndex**, **refCnt** trước và sau khi ghi 8 byte. Release tất cả buffer và giải thích vì sao mọi biến thể đều cần ownership hợp lệ.

### Bài tập B — Cấu hình Channel

Đổi ví dụ AllocatorEchoServer từ **childOption(ChannelOption.ALLOCATOR, pooled)** sang **unpooled**. Giữ nguyên framing, số EventLoop, số kết nối và dữ liệu. Ghi log loại allocator thực tế trong child handler. Chỉ ra điều gì **không nên thay đổi** ở protocol và ChannelFuture.

### Bài tập C — Phân tích metric

Một pool báo **usedDirectMemory=512 MiB** sau khi hết traffic. Trong khi đó số Channel và pending messages đã về gần zero, RSS ổn định. Hãy nêu ít nhất ba khả năng giải thích và các số liệu bổ sung cần thu trước khi kết luận có leak.

### Bài tập D — Retained view qua decoder

Viết một **ByteToMessageDecoder** dùng **readRetainedSlice(length)** để phát payload. Kiểm thử bằng EmbeddedChannel: gửi frame thành ba phần, chỉ phát một message, đọc output rồi release. Thử thay bằng **readSlice(length)** và giải thích rủi ro khi cumulation được dọn.

### Bài tập E — Slow client

Một TCP server pooled-direct tạo 40.000 response/s, nhưng một nhóm client chỉ đọc 500 response/s. Giải thích vì sao memory vẫn tăng dù allocation rất nhanh. Thiết kế **WriteBufferWaterMark**, **isWritable**, queue bounded và policy timeout/close, đồng thời định nghĩa chỉ số đánh giá.

### Bài tập F — Benchmark có kiểm soát

Lập kế hoạch benchmark so sánh pooled/unpooled trên cùng JVM, Netty version, CPU/memory quota, number of EventLoops và protocol. Có ba phân bố payload: rất nhỏ, trung bình, hiếm khi rất lớn. Đo p50/p95/p99, throughput hữu ích, CPU, GC pause, RSS, usedDirectMemory và lỗi. Giải thích vì sao warmup quan trọng.

### Bài tập G — Review ownership

Cho handler:

~~~java
ByteBuf out = ctx.alloc().ioBuffer(64);
out.writeBytes(payload);
ctx.writeAndFlush(out).addListener(f -> out.release());
~~~

Hãy tìm lỗi và sửa. Sau đó viết biến thể khác trong đó buffer được tạo nhưng **không hề chuyển** cho outbound vì validation thất bại; chỉ ra nơi release đúng.

### Câu hỏi tự kiểm tra

1. **ByteBufAllocator** khác **Unpooled** utility như thế nào?
2. Vì sao pooled/unpooled và heap/direct là hai trục độc lập?
3. **ctx.alloc()** lấy allocator ở đâu?
4. **childOption(ChannelOption.ALLOCATOR, ...)** áp dụng cho parent hay accepted child?
5. Pool có thể giữ memory gì sau khi toàn bộ ByteBuf đã release?
6. Arena và thread-local cache nhằm giải quyết vấn đề nào và gây overhead gì?
7. Tại sao tăng số EventLoop có thể ảnh hưởng memory cache?
8. Một pooled buffer đã refCnt=0 có còn được đọc hợp lệ vì chunk vẫn ở pool không?
9. UnpooledByteBufAllocator có hỗ trợ direct buffer không?
10. **usedDirectMemory()** có bằng tổng payload bytes đang xử lý không?
11. Vì sao không đo allocator chỉ bằng một bài test System.nanoTime vài lần?
12. **readOutbound()** của EmbeddedChannel trả ByteBuf thì ai release?
13. Pooling có giải quyết được backlog khi client đọc chậm không?
14. Mặc định Netty có thể thay đổi theo điều gì?
15. Vì sao cần test TLS và codec production khi so sánh allocator?
16. Khi direct memory tăng, những nguồn ngoài ByteBuf allocator nào cũng cần kiểm tra?

**Tiêu chí hoàn thành:** Người học phân biệt chính xác **pooled/unpooled** với **heap/direct**, biết gắn allocator ở phạm vi Channel, giữ đúng ownership với ByteBuf từ inbound đến outbound, kiểm thử cùng code bằng cả hai allocator, đọc metric trong đúng phạm vi và quyết định dựa trên benchmark/SLO thay vì kết luận từ tên class.

## 21. Tài liệu tra cứu

- **Netty 4.1 — ByteBufAllocator:** https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html — buffer, ioBuffer, heapBuffer, directBuffer và các method cấp phát.
- **Netty 4.1 — PooledByteBufAllocator:** https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocator.html — pooling và cấu hình.
- **Netty 4.1 — UnpooledByteBufAllocator:** https://netty.io/4.1/api/io/netty/buffer/UnpooledByteBufAllocator.html — allocator không pooling.
- **Netty 4.1 — PooledByteBufAllocatorMetric:** https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocatorMetric.html — arenas, usedHeapMemory và usedDirectMemory.
- **Netty 4.1 — ByteBufAllocatorMetric:** https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocatorMetric.html — metric chung của allocator.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — reference counting, direct/heap và chỉ mục.
- **Netty 4.1 — ChannelOption:** https://netty.io/4.1/api/io/netty/channel/ChannelOption.html — ChannelOption.ALLOCATOR.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — test handler không cần socket.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — framing TCP.
- **Netty Reference counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership và release.
