# ByteBufAllocator và lựa chọn cách cấp phát

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ bằng Netty, tìm hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; đồng thời rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Chương **Cấp phát bộ nhớ** tập trung vào một quyết định dễ bị bỏ qua: **buffer dùng để nhận, giải mã và gửi dữ liệu sẽ được cấp phát từ đâu, theo chính sách nào và ai phải trả nó?**

Netty cung cấp `ByteBufAllocator` làm abstraction cấp phát `ByteBuf`. Khi làm việc với nó, ta cần tách ít nhất hai trục quyết định **độc lập**:

- **Heap hay direct:** bytes nằm trong vùng heap Java hay vùng off-heap/native memory có khả năng phù hợp với một số đường I/O.
- **Pooled hay unpooled:** allocator có tái sử dụng những vùng nhớ đã trả về để giảm chi phí cấp phát liên tục hay không.

Một buffer **pooled không đồng nghĩa direct**, và **direct không mặc định là pooled**. Lựa chọn tốt phụ thuộc kích thước message, mức đồng thời, cách sử dụng codec/TLS, số lần copy, ngân sách heap/direct memory, tải thực tế và hành vi GC. Bài này giải thích các API, nguyên tắc chọn, ví dụ Netty chạy được và cách kiểm tra bằng số liệu thay vì suy đoán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của `ByteBufAllocator`, `ByteBufAllocator.DEFAULT` và `channel.alloc()`.
2. Phân biệt `PooledByteBufAllocator`, `UnpooledByteBufAllocator` và các utility factory trong `Unpooled`.
3. Chọn `buffer()`, `heapBuffer()`, `directBuffer()`, `ioBuffer()` với ý nghĩa chính xác.
4. Hiểu những đánh đổi của heap/direct và pooled/unpooled, bao gồm footprint, độ trễ, GC và fragmentation.
5. Giải thích `initialCapacity`, `maxCapacity`, `capacity()`, `ensureWritable(...)` và chi phí mở rộng.
6. Cấu hình allocator cho TCP client/server, phân biệt allocator ByteBuf với receive-buffer allocator và socket buffers.
7. Quản lý `retain/release` và ownership khi outbound, codec hoặc tác vụ bất đồng bộ giữ buffer.
8. Dùng `CompositeByteBuf` khi cần ghép dữ liệu mà không sao chép không cần thiết, đồng thời hiểu giới hạn của nó.
9. Đo bộ nhớ bằng metric phù hợp và điều tra leak, không nhầm bộ nhớ của pool với live bytes.
10. Tạo TCP Echo dùng allocator của Channel và kiểm thử ownership bằng `EmbeddedChannel`.

## 2. ByteBufAllocator nằm ở đâu trong đường dữ liệu Netty?

Một kết nối TCP có thể tạo nhiều buffer ở các giai đoạn khác nhau: nhận bytes từ socket, tích lũy frame, giải mã payload, mã hóa phản hồi, TLS và pending outbound writes. Việc lựa chọn allocator tác động lên **nhiều lần cấp phát**, không chỉ một lần gọi `Unpooled.buffer()` ở tầng ứng dụng.

```mermaid
flowchart TD
    App["TCP/UDP client hoặc server"]
    Channel["Channel + ChannelConfig"]
    Alloc["ByteBufAllocator<br/>cấp phát ByteBuf"]
    Type{"Vùng nhớ"}
    Heap["Heap ByteBuf"]
    Direct["Direct ByteBuf"]
    Policy{"Chiến lược"}
    Pooled["Pooled allocator"]
    Unpooled["Unpooled allocator"]
    Pipeline["Decoder / Encoder / Handler / TLS"]
    Recycle["release -> trả ownership<br/>pool có thể tái sử dụng vùng nhớ"]
    App --> Channel
    Channel --> Alloc
    Alloc --> Type
    Type --> Heap
    Type --> Direct
    Alloc --> Policy
    Policy --> Pooled
    Policy --> Unpooled
    Heap --> Pipeline
    Direct --> Pipeline
    Pipeline --> Recycle
```

Sơ đồ có hai nhánh **phân loại khác nhau**, không phải quy trình “chọn heap rồi sau đó bắt buộc chọn pooled”. Một allocator có thể cấp phát nhiều loại buffer theo API yêu cầu. `ByteBuf` khi được dùng trong pipeline thường là **reference-counted**: vòng đời của nó phải kết thúc bằng release hoặc được chuyển quyền sở hữu cho thành phần khác.

## 3. ByteBufAllocator là gì?

`io.netty.buffer.ByteBufAllocator` là interface biểu diễn **chính sách tạo buffer**. Các ví dụ:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;

ByteBufAllocator allocator = ByteBufAllocator.DEFAULT;

ByteBuf buffer = allocator.buffer(256);
try {
    buffer.writeInt(12345);
    System.out.println("readable=" + buffer.readableBytes());
} finally {
    buffer.release(); // Vì method còn là owner của buffer.
}
```

Từ `ByteBufAllocator`, ta không chỉ tạo `ByteBuf` đơn mà còn tạo `CompositeByteBuf` hoặc chọn rõ heap/direct cho các trường hợp cụ thể.

### Danh sách API thường gặp

| API | Ý nghĩa chính | Điều cần lưu ý |
|---|---|---|
| `buffer()` | Tạo buffer với chính sách/capacity mặc định của allocator | Có thể chọn heap hoặc direct theo preference |
| `buffer(initialCapacity)` | Yêu cầu capacity ban đầu | Không phải dữ liệu đã ghi; writerIndex thường bắt đầu 0 |
| `buffer(initialCapacity, maxCapacity)` | Đặt giới hạn tăng trưởng của buffer | Phải bảo đảm `0 <= initial <= max` |
| `heapBuffer(...)` | Yêu cầu buffer với storage heap | Không khẳng định pooled hay unpooled |
| `directBuffer(...)` | Yêu cầu buffer với storage direct/off-heap | Không đồng nghĩa chắc chắn zero-copy trên mạng |
| `ioBuffer(...)` | Gợi ý buffer phù hợp đường I/O theo allocator/platform | Không bắt buộc luôn direct trên mọi môi trường |
| `compositeBuffer(...)` | Tạo `CompositeByteBuf` gồm nhiều component | Có hợp đồng ownership riêng với các component |
| `calculateNewCapacity(min, max)` | Hỗ trợ chiến lược tăng capacity | Không phải một API tạo payload hay đảm bảo có thể mở rộng vô hạn |

Chữ **`initialCapacity`** nói dung lượng ban đầu của vùng chứa; **`writerIndex`** mới giới hạn dữ liệu logic đã ghi. Cấp phát 64 KiB không có nghĩa được phép gửi 64 KiB payload nếu mới chỉ ghi 100 byte.

## 4. Tách hai trục lựa chọn: vị trí lưu trữ và chiến lược tái sử dụng

Một cách nhìn trực quan:

| | **Heap ByteBuf** | **Direct ByteBuf** |
|---|---|---|
| **Pooled** | Vùng heap được allocator quản lý để tái sử dụng | Vùng direct/native được allocator quản lý để tái sử dụng |
| **Unpooled** | Cấp phát heap không dùng pool của Netty | Cấp phát direct không dùng pool của Netty |

Không có ô nào mặc nhiên tốt nhất cho mọi ứng dụng. Lưu ý:

- `isDirect()` cho biết đặc tính **storage của một ByteBuf**, không cho biết nó được cấp từ pool hay không.
- `hasArray()`/`array()` liên quan khả năng truy cập Java backing array của buffer, **không** phải cách kiểm tra pooled.
- `ByteBuf.refCnt()` phản ánh reference counting, **không** tiết lộ buffer đang dùng pool nào.
- Một allocator pooled có thể cấp buffer nhỏ/lớn theo chiến lược khác nhau và giữ bộ nhớ để tái sử dụng.
- Một số view/composite có storage đặc thù; không nên gán nhãn đơn giản chỉ từ tên class.

Nếu cần biết một phép cấp phát là heap/direct, dùng `buf.isDirect()`. Nếu cần xác định chiến lược allocator, biết chính xác instance đã cấp phát và kiểm tra cấu hình/metric, thay vì diễn dịch từ `refCnt` hoặc tên class của buffer.

## 5. Heap ByteBuf: ưu điểm và hạn chế

Heap buffer sử dụng bộ nhớ heap Java theo mô hình được allocator triển khai. Với buffer hỗ trợ Java backing array, có thể truy cập `array()` khi `hasArray() == true`.

Ví dụ:

```java
ByteBuf heap = allocator.heapBuffer(64, 256);
try {
    heap.writeBytes(new byte[] {1, 2, 3, 4});

    System.out.println("direct=" + heap.isDirect()); // false
    System.out.println("readable=" + heap.readableBytes());

    if (heap.hasArray()) {
        byte[] backing = heap.array();
        int begin = heap.arrayOffset() + heap.readerIndex();
        int end = begin + heap.readableBytes();

        // Đọc đúng [begin, end); backing có thể lớn hơn payload.
        System.out.println("range=" + begin + ".." + end);
        // KHÔNG tự biến cả backing array thành message hợp lệ.
    }
} finally {
    heap.release();
}
```

Đây là **một ví dụ API**, giả định `allocator` đã được tạo ở scope ngoài. Không phải mọi ByteBuf đều cho phép truy cập array trực tiếp; cần kiểm tra `hasArray()`, và `arrayOffset()` có thể không bằng 0.

**Ưu điểm thường gặp:**

- Dễ tương tác với code Java hiện có dùng `byte[]`, một số thư viện mã hóa/giải mã hoặc thuật toán thao tác với heap object.
- Trong những workload nhỏ hoặc ít cấp phát, lựa chọn đơn giản có thể đủ tốt.
- Dữ liệu thuộc vùng heap có thể dễ khảo sát bằng các công cụ heap profiling phù hợp.

**Giới hạn:**

- Chuyển dữ liệu giữa heap buffer và native socket/TLS implementation có thể phát sinh thêm copy tùy đường I/O.
- Nhiều buffer heap sống dài làm tăng áp lực heap và có thể ảnh hưởng garbage collector.
- Heap buffer không tự bảo đảm mọi API đang dùng đều hiệu quả nhất; phụ thuộc buffer layout, độ lớn và số bước copy.

**Không gán mọi lần chậm do I/O cho heap allocation** nếu chưa profiling. Với payload nhỏ, chi phí tạo message, syscall, TLS, logging hoặc network round-trip có thể lớn hơn chi phí copy.

## 6. Direct ByteBuf: ưu điểm và hạn chế

Direct buffer đặt nội dung ở vùng memory ngoài Java heap theo abstraction. Những đường I/O native có thể làm việc hiệu quả với direct memory hơn trong một số hoàn cảnh, nhưng direct buffer vẫn có chi phí allocate, bookkeeping, reference counting và có thể có copy khi codec/TLS cần biến đổi nội dung.

```java
ByteBuf direct = allocator.directBuffer(64, 256);
try {
    direct.writeBytes(new byte[] {10, 20, 30});

    System.out.println("direct=" + direct.isDirect()); // true
    System.out.println("readable=" + direct.readableBytes());

    // Không gọi direct.array() khi không hỗ trợ backing array.
    if (!direct.hasArray()) {
        System.out.println("No accessible heap byte[] backing");
    }
} finally {
    direct.release();
}
```

Các đặc điểm nên nhớ:

- **Off-heap không có nghĩa miễn giới hạn bộ nhớ.** Direct/native memory vẫn tiêu tốn RAM và chịu giới hạn JVM/process/container/OS.
- Direct ByteBuf **không luôn nhanh hơn** heap ByteBuf, nhất là với workload nhỏ hoặc khi toàn bộ dữ liệu cần copy qua các thư viện dựa trên `byte[]`.
- `ByteBuf.release()` rất quan trọng để allocator có thể trả lại quyền sử dụng; chờ GC của wrapper không phải chiến lược quản lý lifetime cho đường I/O.
- Direct memory có thể khó phản ánh đầy đủ trong heap dump Java thông thường. Cần đo thêm direct memory, allocator metrics và RSS/container limits.
- `isDirect()==true` không chứng minh “không copy” từ ứng dụng đến peer: TLS, compression, socket buffers, framing và giao thức vẫn có thể tạo bản sao/biến đổi.

### Có nên dùng direct cho mọi buffer outbound?

Không nên coi đó là quy tắc tuyệt đối. Với nhiều payload do codec tạo, `channel.alloc().ioBuffer(...)` hoặc allocator mặc định có thể là lựa chọn hợp lý; với dữ liệu cần xử lý sâu bằng thuật toán Java hoặc copy từ `byte[]`, heap có thể phù hợp hơn. Hãy **đo đường dữ liệu hoàn chỉnh** thay vì benchmark một hàm allocate tách rời.

## 7. PooledByteBufAllocator: tái sử dụng vùng nhớ

`io.netty.buffer.PooledByteBufAllocator` quản lý các vùng nhớ theo cơ chế pool. Ý tưởng là giảm công việc allocate/free trực tiếp lặp đi lặp lại khi hệ thống phục vụ nhiều connection và thông điệp trong thời gian dài.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;

PooledByteBufAllocator pooled = PooledByteBufAllocator.DEFAULT;

ByteBuf a = pooled.heapBuffer(512);
ByteBuf b = pooled.directBuffer(512);

try {
    a.writeByte(1);
    b.writeByte(2);
} finally {
    a.release();
    b.release();
}
```

Khi buffer được release về reference count 0, allocator có thể đưa phần bộ nhớ về pool để cấp lại. Vì vậy **đã release không có nghĩa RSS hoặc metric memory lập tức giảm về 0**.

### Lợi ích tiềm năng

- Giảm tần suất cấp phát/giải phóng native buffers trong workload lặp lại.
- Có thể cải thiện throughput và giảm biến động latency khi khối lượng allocation cao.
- Tái sử dụng các vùng kích thước phổ biến thay vì luôn tạo storage mới.
- Có metric giúp quan sát cấu hình arena, cache và bộ nhớ pool trong những bản Netty hỗ trợ.

### Chi phí và rủi ro

- Pool giữ memory dự trữ/cached để tái sử dụng, nên footprint lúc idle có thể cao hơn kỳ vọng.
- Cấu hình arenas/thread-local caches, số EventLoop/thread và dải kích thước buffer tác động tới mức sử dụng RAM.
- Không phải mọi kích thước đều được tái sử dụng theo cùng cách; allocation rất lớn hoặc khác thường có thể đi theo đường đặc biệt.
- Tăng số thread/allocator không kiểm soát có thể tạo thêm pool/cache và tăng footprint.
- Pooling không giải quyết memory leak ở **application queue** và không tự giới hạn outbound pending data.

**Đừng suy từ RSS cao rằng leak đã xảy ra.** Cần xem throughput, allocations sống, retained queued buffers, pool metrics và hành vi memory theo thời gian khi tải giảm.

## 8. UnpooledByteBufAllocator: cấp phát không dùng pool Netty

`io.netty.buffer.UnpooledByteBufAllocator` cung cấp policy không sử dụng pooling của Netty cho các ByteBuf nó tạo. Điều này không loại bỏ cơ chế reference counting hay trách nhiệm release.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.UnpooledByteBufAllocator;

UnpooledByteBufAllocator unpooled =
    new UnpooledByteBufAllocator(false); // Prefer heap khi dùng buffer().

ByteBuf heap = unpooled.heapBuffer(128);
ByteBuf direct = unpooled.directBuffer(128);

try {
    System.out.println("heap direct? " + heap.isDirect());
    System.out.println("direct direct? " + direct.isDirect());
} finally {
    heap.release();
    direct.release();
}
```

Unpooled phù hợp trong nhiều trường hợp như test nhỏ, workload ít cấp phát hoặc khi muốn cô lập hành vi bộ nhớ; nhưng **không mặc định rẻ hơn** pooled. Cấp phát direct liên tục không dùng pool có thể tốn chi phí đáng kể dưới tải lớn.

### `Unpooled` không giống `UnpooledByteBufAllocator`

`io.netty.buffer.Unpooled` là tập **static factory/helper methods**:

```java
ByteBuf heap = Unpooled.buffer(64);
ByteBuf direct = Unpooled.directBuffer(64);
ByteBuf wrapped = Unpooled.wrappedBuffer(new byte[] {1, 2, 3});
ByteBuf copy = Unpooled.copiedBuffer(
    "abc", java.nio.charset.StandardCharsets.UTF_8
);

try {
    System.out.println(wrapped.readableBytes());
} finally {
    heap.release();
    direct.release();
    wrapped.release();
    copy.release();
}
```

Các API có ngữ nghĩa khác nhau:

- `wrappedBuffer(byte[])` tạo một ByteBuf dựa trên mảng có sẵn, **có thể chia sẻ backing array**; không tự cung cấp snapshot bất biến nếu caller còn sửa mảng.
- `copiedBuffer(...)` sao chép nội dung vào vùng lưu trữ của một buffer mới, có ownership riêng.
- `Unpooled.buffer(...)` là factory tiện dụng, không phải lệnh buộc mọi Channel dùng allocator đó.
- Dù không pool, reference-counted ByteBuf vẫn cần release khi caller còn ownership; với wrapper đặc biệt, hành vi memory thực tế phụ thuộc loại backing storage.

## 9. `ByteBufAllocator.DEFAULT` có phải luôn pooled và direct?

**Không viết logic phụ thuộc vào một giả định cố định như vậy.** Giá trị default và cách allocator chọn heap/direct có thể phụ thuộc **phiên bản Netty, cấu hình JVM/system property, platform capability và đường khởi tạo**.

Các cách thường gặp:

```java
ByteBufAllocator configured = ByteBufAllocator.DEFAULT;

ByteBuf probe = configured.buffer(64);
try {
    System.out.println("allocator=" +
        configured.getClass().getSimpleName());
    System.out.println("buffer.isDirect=" + probe.isDirect());
} finally {
    probe.release();
}
```

Ví dụ này kiểm tra **thực tế ở runtime**. Nếu nhu cầu yêu cầu rõ pooled hoặc unpooled, hãy cấu hình instance theo ý định và theo dõi metrics. Dùng `PooledByteBufAllocator.DEFAULT` là một cách yêu cầu allocator pooled của Netty; dùng `new UnpooledByteBufAllocator(false)` là cách tạo allocator unpooled ưu tiên heap cho các API theo preference.

**Không lấy một lời khuyên ở phiên bản Netty khác để kết luận default của môi trường đang chạy.** Khi cần migration, ghi rõ phiên bản Netty, transport NIO/native, Java version, allocator property và môi trường deployment.

## 10. `buffer()`, `heapBuffer()`, `directBuffer()` và `ioBuffer()`

### Chọn API theo mục đích sử dụng

| Tình huống | API khởi đầu thường hợp lý | Lý do |
|---|---|---|
| Payload thông thường, không có yêu cầu memory cụ thể | `channel.alloc().buffer(size)` | Dùng policy của Channel |
| Buffer sẽ tương tác thường xuyên với mảng byte Java | `channel.alloc().heapBuffer(size)` | Yêu cầu storage heap |
| Đường I/O native có lợi từ direct memory, đã đo | `channel.alloc().directBuffer(size)` | Yêu cầu direct |
| Buffer phục vụ socket I/O, muốn allocator/platform chọn | `channel.alloc().ioBuffer(size)` | Dùng preference phục vụ I/O |
| Hợp nhất header và payload không muốn copy bytes | `channel.alloc().compositeBuffer(...)` | Cần quản lý ownership components |
| Một unit test chỉ cần dữ liệu nhỏ | `Unpooled.wrappedBuffer(...)` hoặc allocator test | Đơn giản, dự đoán dễ |
| Một message chứa dữ liệu cần snapshot độc lập | `Unpooled.copiedBuffer(...)` hoặc `copy()` | Bản sao lifetime riêng |

`ioBuffer` **thường ưu tiên** buffer phù hợp direct/native I/O nếu nền tảng/allocator hỗ trợ, nhưng không phải hợp đồng “luôn direct”. Hãy kiểm tra `isDirect()` nếu lựa chọn lưu trữ là một yêu cầu bắt buộc.

### Các overload có ý nghĩa gì?

```java
ByteBuf a = allocator.buffer();
ByteBuf b = allocator.buffer(256);
ByteBuf c = allocator.buffer(256, 4096);
ByteBuf d = allocator.ioBuffer(1024, 8192);

try {
    // Chưa write thì chưa có 256 byte payload hợp lệ.
    System.out.println(b.readableBytes()); // Thường là 0.
    System.out.println(b.writableBytes()); // Ban đầu theo capacity.

    c.writeByte(42);
    System.out.println(c.readableBytes()); // 1.
} finally {
    a.release();
    b.release();
    c.release();
    d.release();
}
```

`allocator` trong trích đoạn đã được khai báo trước. Hãy đặt `maxCapacity` phù hợp với giới hạn protocol và lượng memory chấp nhận được. Nếu request dài 4 MiB xuất hiện trong giao thức vốn chỉ cho phép 64 KiB, **đừng cấp buffer 4 MiB chỉ vì client khai length như vậy**.

## 11. Capacity, maxCapacity và chi phí mở rộng

ByteBuf dùng các chỉ số:

```text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

readableBytes() = writerIndex - readerIndex
writableBytes() = capacity - writerIndex
```

Khi `writeBytes` cần thêm chỗ, ByteBuf có thể mở rộng capacity nếu implementation và maxCapacity cho phép. `ensureWritable(n)` yêu cầu có ít nhất `n` byte writable; nó **không ghi n byte payload**.

Ví dụ:

```java
ByteBuf buf = allocator.buffer(8, 64);

try {
    buf.writeBytes(new byte[] {1, 2, 3, 4, 5, 6});
    // reader=0, writer=6, capacity có thể là 8.

    int before = buf.capacity();
    buf.ensureWritable(20);
    int after = buf.capacity();

    System.out.println("capacity: " + before + " -> " + after);
    System.out.println("readable=" + buf.readableBytes()); // Vẫn 6.

    buf.writeBytes(new byte[20]);
    // Bây giờ mới có thêm 20 byte logical payload.
} finally {
    buf.release();
}
```

Đừng dự đoán chính xác `after` chỉ bằng `8 + 20`: growth policy khác nhau theo allocator/phiên bản; API cần bảo đảm số byte writable, không nhất thiết chọn capacity đúng bằng minimum.

**Cấp quá ít** có thể gây nhiều lần mở rộng/copy; **cấp quá nhiều** làm tăng footprint, nhất là khi có hàng chục nghìn Channel và buffer per-connection. Ước lượng kích thước theo distribution của payload thực tế, đặt hard limit và đo.

### `clear()` không giải phóng memory

`buf.clear()` chỉ đưa readerIndex/writerIndex về 0; nó không release reference, không hủy pooled allocation và không zero-fill backing bytes. `discardReadBytes()` dồn unread bytes về đầu nếu phù hợp, cũng không thay thế release. Với thông tin nhạy cảm, cần chính sách scrubbing/lifetime riêng; đừng coi reset index là xóa bí mật.

## 12. Dùng allocator của Channel thay vì tự tạo bộ cấp phát trong handler

Netty cho phép hỏi allocator từ Channel hoặc context:

```java
@Override
public void channelRead0(ChannelHandlerContext ctx, ByteBuf incoming) {
    ByteBufAllocator alloc = ctx.alloc();

    ByteBuf reply = alloc.buffer(incoming.readableBytes());

    // Sao chép nội dung readable vào buffer mới.
    reply.writeBytes(
        incoming, incoming.readerIndex(), incoming.readableBytes()
    );

    // Sau writeAndFlush, ownership reply thuộc outbound pipeline.
    ctx.writeAndFlush(reply)
        .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
}
```

Đoạn trên là trích đoạn trong `SimpleChannelInboundHandler<ByteBuf>`, dùng import `ByteBufAllocator` và `ChannelFutureListener`; `incoming` sẽ được auto-release khi callback kết thúc. Việc đọc bằng overload có `srcIndex`/`length` tránh thay đổi readerIndex của inbound.

**`ctx.alloc()` / `ctx.channel().alloc()`** giúp tôn trọng allocator mà Channel đang dùng. Tạo `new PooledByteBufAllocator(...)` cho **mỗi request** là anti-pattern: có thể tạo thêm cấu trúc quản lý và memory cache không cần thiết.

Nếu cần allocator custom, cấu hình **tại ranh giới Channel/component**, tái sử dụng instance theo lifecycle và giám sát memory budget.

## 13. Cấu hình allocator trên Bootstrap và ServerBootstrap

Có thể đặt allocator trong `ChannelOption.ALLOCATOR`.

### Client TCP

```java
ByteBufAllocator alloc = PooledByteBufAllocator.DEFAULT;

Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.ALLOCATOR, alloc)
    .handler(new ClientInitializer());
```

`clientGroup` và `ClientInitializer` phải được ứng dụng định nghĩa. Sau khi connect, có thể lấy `channel.alloc()` để cấp outbound request.

### TCP server: phân biệt listener và accepted child

```java
ByteBufAllocator alloc = PooledByteBufAllocator.DEFAULT;

ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOCATOR, alloc)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            // alloc() của mỗi accepted child theo ChannelConfig.
            ByteBufAllocator childAlloc = child.alloc();
            child.pipeline().addLast(new BusinessHandler(childAlloc));
        }
    });
```

`bossGroup`, `workerGroup` và `BusinessHandler` là thành phần ứng dụng minh họa. `childOption(...)` áp dụng option cho **TCP accepted child Channel**; `option(...)` của `ServerBootstrap` áp dụng cho **listening server Channel**. Nếu mục tiêu là buffer I/O của các kết nối client vừa accept, không được tùy tiện thay `childOption` bằng `option` rồi giả định hiệu lực giống nhau.

### Hai option rất dễ bị nhầm

| Tùy chọn | Loại đối tượng | Tác động |
|---|---|---|
| `ChannelOption.ALLOCATOR` | `ByteBufAllocator` | Cấp phát ByteBuf dùng bởi Channel/pipeline khi hỏi allocator |
| `ChannelOption.RCVBUF_ALLOCATOR` | `RecvByteBufAllocator` | Điều khiển chiến lược ước lượng/kích thước buffer nhận inbound ở một số transport |
| `ChannelOption.SO_RCVBUF` | Socket option (số nguyên) | Gợi ý kích thước receive buffer của **kernel socket** |
| `ChannelOption.SO_SNDBUF` | Socket option (số nguyên) | Gợi ý kích thước send buffer của kernel |
| `ChannelOption.WRITE_BUFFER_WATER_MARK` | `WriteBufferWaterMark` | Tín hiệu low/high cho pending outbound writability của Channel |

Đặt `SO_RCVBUF=65536` **không** có nghĩa mỗi `ByteBufAllocator.buffer()` được cấp capacity 65536. `RecvByteBufAllocator` cũng **không** tương đương pooled memory allocator. Cần phân biệt tầng **application buffer**, **transport read sizing** và **OS socket buffer**.

## 14. Ví dụ độc lập: quan sát allocator, heap/direct và refCnt

Lưu `AllocatorChoicesDemo.java` trong dự án dùng Netty 4.1.x. Chương trình chạy không cần mạng, tạo buffer qua pooled/unpooled allocator, ghi/đọc và giải phóng ngay.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;

import java.nio.charset.StandardCharsets;

public final class AllocatorChoicesDemo {
    private AllocatorChoicesDemo() {}

    private static void inspect(String name, ByteBuf buffer) {
        try {
            buffer.writeBytes(
                "netty".getBytes(StandardCharsets.UTF_8)
            );

            System.out.printf(
                "%s class=%s direct=%s capacity=%d max=%d " +
                "reader=%d writer=%d readable=%d writable=%d refCnt=%d%n",
                name,
                buffer.getClass().getSimpleName(),
                buffer.isDirect(),
                buffer.capacity(), buffer.maxCapacity(),
                buffer.readerIndex(), buffer.writerIndex(),
                buffer.readableBytes(), buffer.writableBytes(),
                buffer.refCnt()
            );

            buffer.ensureWritable(32);
            System.out.printf(
                "%s after ensureWritable: capacity=%d readable=%d%n",
                name, buffer.capacity(), buffer.readableBytes()
            );
        } finally {
            // inspect() được trao ownership của buffer.
            buffer.release();
        }
    }

    public static void main(String[] args) {
        ByteBufAllocator pooled = PooledByteBufAllocator.DEFAULT;
        ByteBufAllocator unpooled =
            new UnpooledByteBufAllocator(false);

        inspect("pooled/heap",
            pooled.heapBuffer(16, 256));

        inspect("pooled/direct",
            pooled.directBuffer(16, 256));

        inspect("unpooled/heap",
            unpooled.heapBuffer(16, 256));

        inspect("unpooled/direct",
            unpooled.directBuffer(16, 256));

        inspect("pooled/io",
            pooled.ioBuffer(16, 256));
    }
}
```

Đầu ra không cần giống hệt giữa JVM/OS/Netty version: class name, capacity sau `ensureWritable` và `isDirect()` của `ioBuffer` có thể khác. Điều phải xác minh là **heapBuffer cấp heap**, **directBuffer cấp direct**, `readableBytes` chỉ phản ánh bytes đã ghi, và cuối cùng mỗi buffer được release một lần theo ownership.

### Kiểm tra nhanh kết quả

Với chuỗi UTF-8 `netty` dài năm byte:

```text
Ngay sau allocation:     reader=0, writer=0, readable=0
Sau writeBytes("netty"): reader=0, writer=5, readable=5
Sau ensureWritable(32):  reader=0, writer=5, readable=5
Sau release cuối:        không còn được đọc/ghi buffer đó
```

Dùng `isDirect()` để xem vùng lưu trữ và đo tổng memory riêng; không coi `refCnt()==1` là bằng chứng đã chọn pool/unpool nào.

## 15. Reference counting và quyền sở hữu sau cấp phát

`ByteBuf` thông thường bắt đầu với `refCnt()==1`. Allocator giúp tạo buffer, nhưng **không tự release cho ứng dụng** khi bạn đã nhận quyền sở hữu.

```java
ByteBuf buf = channel.alloc().buffer(128);

try {
    encodeLocally(buf);
    inspectLocally(buf);
} finally {
    buf.release();
}
```

`encodeLocally` và `inspectLocally` là hàm ứng dụng tự định nghĩa, giả định **không chuyển ownership**. Nếu chuyển buffer cho pipeline, pattern khác:

```java
ByteBuf outbound = channel.alloc().ioBuffer(64, 1024);
outbound.writeBytes(new byte[] {1, 2, 3});

channel.writeAndFlush(outbound)
    .addListener((ChannelFutureListener) f -> {
        if (!f.isSuccess()) {
            System.err.println("Write failed: " + f.cause());
            f.channel().close();
        }
    });

// Không outbound.release() ở đây: đã transfer ownership.
```

Các quy tắc:

1. **Allocate → owner:** caller nhận reference ban đầu.
2. **Consume locally:** owner release trong `finally` sau xử lý.
3. **Forward/write:** owner chuyển reference sang downstream/outbound; không release lại.
4. **Share:** thêm reference bằng `retain()`/`retainedDuplicate()`, hoặc copy để có buffer độc lập.
5. **Cancel/offline queue:** nếu application vẫn giữ buffer và chưa transfer, phải release trong nhánh hủy.
6. **Close/timeout/error:** cleanup phải giải phóng mọi buffer còn thuộc application queue/request state.

Không dùng `refCnt()` để “đoán” có quyền release hay không khi ownership bị thiết kế mơ hồ. Ngay cả khi refCnt lớn hơn 1, bạn vẫn chỉ được trả reference mà bạn sở hữu.

## 16. Allocator và SimpleChannelInboundHandler

`SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release inbound message mà handler nhận và xử lý sau `channelRead0`. Vì vậy code echo thường cần một **reference giữ lại** nếu muốn đưa cùng dữ liệu sang outbound:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx,
                            ByteBuf inbound) {
    ByteBuf reply = inbound.retainedDuplicate();

    ctx.writeAndFlush(reply)
        .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

    // inbound sẽ được auto-release.
    // reply đã được transfer cho outbound.
}
```

Nếu muốn copy độc lập thay vì chia sẻ backing bytes:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx,
                            ByteBuf inbound) {
    ByteBuf reply = ctx.alloc().buffer(
        inbound.readableBytes()
    );

    // Sao chép vùng readable, không làm lệch readerIndex inbound.
    reply.writeBytes(
        inbound, inbound.readerIndex(), inbound.readableBytes()
    );

    ctx.writeAndFlush(reply)
        .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
}
```

**Đánh đổi:** `retainedDuplicate` thường tránh copy nhưng chia sẻ nội dung và có ràng buộc lifetime; `alloc().buffer + writeBytes` tạo buffer mới, có thể dễ quản lý khi cần sửa payload/đưa sang thread khác, nhưng tốn memory/copy.

**Đừng quên:** `ChannelInboundHandlerAdapter` **không** auto-release message mà nó tiêu thụ. Người viết handler phải `ReferenceCountUtil.release(msg)` ở đúng nhánh hoặc chuyển ownership bằng `ctx.fireChannelRead(msg)`. Không thực hiện double release vì nhầm hai base class.

## 17. CompositeByteBuf: kết hợp nhiều vùng mà hạn chế copy

Khi cần tạo frame gồm header và payload, đôi lúc không muốn copy toàn bộ payload vào buffer mới. `CompositeByteBuf` cho phép biểu diễn nhiều component dưới một buffer logic.

```text
Logical CompositeByteBuf:
  [4 byte header] + [N byte payload] + [optional trailer]
           |                |
      component A       component B

Sử dụng indices logic của composite
nhưng dữ liệu có thể nằm ở nhiều backing buffers.
```

Ví dụ trích đoạn với các biến đã được khai báo:

```java
ByteBuf header = alloc.buffer(4, 4);
ByteBuf body = alloc.buffer(128);

header.writeInt(3);
body.writeBytes(new byte[] {'c', 'a', 't'});

CompositeByteBuf frame = alloc.compositeBuffer(2);
// Giả định addComponents thành công.
frame.addComponents(true, header, body);

// addComponents bàn giao quyền sở hữu các component cho composite.
// Không header.release()/body.release() riêng sau thành công.
channel.writeAndFlush(frame); // Bàn giao composite cho outbound.
```

Cần import `CompositeByteBuf`; `alloc` và `channel` do ứng dụng cung cấp. Đoạn này minh họa **đường thành công**. Trong code sản phẩm, nếu tạo header/body nhưng add component hoặc write không thành công **trước khi ownership được chuyển**, phải release những buffer còn do caller sở hữu; theo dõi rõ từng bước để tránh double release khi composite đã nhận một phần component.

Lợi ích tiềm năng: tránh copy toàn bộ dữ liệu lớn. Hạn chế:

- Nhiều component khiến xử lý indices, I/O vector và codec phức tạp hơn.
- Một số thao tác cần vùng nhớ liên tục có thể phải **consolidate** và copy.
- TLS/compression/encoder có thể tạo buffer mới, nên không đảm bảo “zero-copy từ ứng dụng đến socket”.
- Nếu composite giữ các component rất lớn trong queue, memory vẫn bị giữ tới khi release/transfer hoàn tất.
- Cấu trúc component có ownership riêng; không release input component sau khi đã bàn giao cho composite.

### Khi nào copy tốt hơn composite?

Với payload nhỏ hoặc ít component, một buffer liên tục có thể đơn giản và nhanh hơn. Nếu tính chi phí tổng gồm allocator, component bookkeeping, network/TLS và số syscall, kết quả có thể khác dự đoán. Dùng benchmark đại diện workload và xem tỷ lệ frame sizes thực tế.

## 18. TCP Echo hoàn chỉnh dùng Channel allocator

Demo dưới đây dùng API Netty 4.1.x trên Java NIO. Một TCP server bind loopback vào port do OS chọn; một TCP client kết nối, cấp phát payload bằng **`client.alloc().ioBuffer(...)`**, gửi frame length-prefixed, nhận Echo.

Đặc điểm:

- Cấu hình `ChannelOption.ALLOCATOR` cho accepted child và client Channel bằng `PooledByteBufAllocator.DEFAULT`.
- `LengthFieldBasedFrameDecoder` tách frame dài tối đa 2.048 byte; `LengthFieldPrepender` thêm header outbound 4 byte.
- Server `SimpleChannelInboundHandler<ByteBuf>` giữ một reference mới cho echo bằng `retainedDuplicate()`.
- Client nhận dữ liệu trong callback; `CountDownLatch` chỉ được đợi ở thread `main`.
- Đóng Channel và EventLoopGroup có kiểm soát; không chặn EventLoop.

Lưu file `AllocatorTcpEchoDemo.java` trong project có dependency Netty 4.1.x:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class AllocatorTcpEchoDemo {
    private AllocatorTcpEchoDemo() {}

    private static void installPipeline(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LengthFieldBasedFrameDecoder(
                2048, 0, 4, 0, 4
            ))
            .addLast(new LengthFieldPrepender(4));
    }

    public static void main(String[] args) throws Exception {
        ByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup serverWorkers = new NioEventLoopGroup(1);
        EventLoopGroup clientWorkers = new NioEventLoopGroup(1);
        CountDownLatch received = new CountDownLatch(1);

        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, serverWorkers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.ALLOCATOR, allocator)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPipeline(ch);
                        ch.pipeline().addLast(new EchoHandler());
                    }
                });

            listener = server.bind("127.0.0.1", 0)
                .sync()     // Chỉ blocking trong main.
                .channel();
            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap clientBootstrap = new Bootstrap()
                .group(clientWorkers)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.ALLOCATOR, allocator)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPipeline(ch);
                        ch.pipeline().addLast(
                            new ReplyHandler(received)
                        );
                    }
                });

            client = clientBootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            ByteBuf request = client.alloc().ioBuffer(64, 2048);
            request.writeCharSequence("allocator-demo",
                CharsetUtil.UTF_8);

            System.out.printf(
                "Outbound direct=%s readable=%d capacity=%d%n",
                request.isDirect(),
                request.readableBytes(),
                request.capacity()
            );

            // Đã chuyển request vào outbound pipeline:
            // không release lại trong main.
            ChannelFuture sent = client.writeAndFlush(request);
            sent.addListener((ChannelFutureListener) result -> {
                if (!result.isSuccess()) {
                    System.err.println("Send failed: " + result.cause());
                    result.channel().close();
                }
            });

            if (!received.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Did not receive Echo within deadline"
                );
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clientWorkers.shutdownGracefully().syncUninterruptibly();
            serverWorkers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf inbound) {
            System.out.printf(
                "Server buffer direct=%s readable=%d refCnt=%d%n",
                inbound.isDirect(),
                inbound.readableBytes(),
                inbound.refCnt()
            );

            // Inbound được auto-release khi callback kết thúc.
            // Outbound cần reference mới để tiếp tục sống.
            ByteBuf echo = inbound.retainedDuplicate();

            ctx.writeAndFlush(echo)
                .addListener((ChannelFutureListener) result -> {
                    if (!result.isSuccess()) {
                        System.err.println(
                            "Echo failed: " + result.cause()
                        );
                        result.channel().close();
                    }
                });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Server child error: " + error);
            ctx.close();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        private final CountDownLatch received;

        ReplyHandler(CountDownLatch received) {
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf reply) {
            System.out.println("Client received: " +
                reply.toString(CharsetUtil.UTF_8));
            received.countDown();
            // reply được SimpleChannelInboundHandler auto-release.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Client error: " + error);
            ctx.close();
        }
    }
}
```

Đầu ra **minh họa**, không phải snapshot từ một hệ thống thật:

```text
Outbound direct=true readable=14 capacity=64
Server buffer direct=true readable=14 refCnt=1
Client received: allocator-demo
```

Các trường `direct`, `capacity` hoặc `refCnt` có thể khác theo allocator/derived view/Netty version. Điều cần học là: dữ liệu đã ghi chỉ dài `readableBytes()`, allocator được lấy từ Channel, quyền sở hữu outbound được transfer đúng chỗ và không có blocking I/O trong handler.

**Chạy thử trong môi trường của bạn:** Netty dependency đúng phiên bản, Java tương thích, port loopback được phép bind. Demo không có TLS/auth hoặc production-grade retry/timeout logic, nên không dùng nguyên trạng để tiếp nhận client không tin cậy.

## 19. Kiểm thử allocator trong EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra handler sử dụng allocator của Channel và trả quyền sở hữu đúng cách mà không mở TCP socket. Ví dụ dưới đây ép allocator unpooled ưu tiên heap trong test, gửi một `ByteBuf` inbound, nhận một `ByteBuf` outbound mới rồi giải phóng nó.

Lưu file `AllocatorEmbeddedCheck.java`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;

public final class AllocatorEmbeddedCheck {
    private AllocatorEmbeddedCheck() {}

    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(ChannelHandlerContext ctx,
                                            ByteBuf inbound) {
                    int size = inbound.readableBytes();
                    ByteBuf outbound = ctx.alloc().heapBuffer(size, size);
                    outbound.writeBytes(
                        inbound, inbound.readerIndex(), size
                    );
                    ctx.writeAndFlush(outbound);
                    // inbound sẽ auto-release.
                }
            }
        );

        // ChannelConfig dùng allocator do bài test chỉ định.
        channel.config().setAllocator(
            new UnpooledByteBufAllocator(false)
        );

        try {
            ByteBuf input = Unpooled.copiedBuffer(
                "PING", CharsetUtil.UTF_8
            );

            channel.writeInbound(input); // Ownership thuộc pipeline.

            ByteBuf output = channel.readOutbound();
            if (output == null) {
                throw new AssertionError("Missing reply");
            }

            try {
                if (output.isDirect() ||
                    !"PING".equals(output.toString(CharsetUtil.UTF_8))) {
                    throw new AssertionError(
                        "Unexpected heap allocation or content"
                    );
                }
            } finally {
                // Test đã lấy ownership từ readOutbound().
                output.release();
            }

            if (input.refCnt() != 0) {
                throw new AssertionError("Inbound not released");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test kiểm tra: handler sử dụng `ctx.alloc()`, output được cấp heap một cách tường minh, input được auto-release, test release output sau khi đọc. Nó **không chứng minh** allocator pooled thật giảm latency hoặc direct memory của JVM không thể leak; các câu hỏi đó cần integration test/stress test và số liệu phù hợp.

### Các ca kiểm thử nên bổ sung

1. Tạo buffer với `initialCapacity` nhỏ và `maxCapacity` có giới hạn, thử `ensureWritable` và kiểm tra lỗi nếu vượt max.
2. Với `UnpooledByteBufAllocator(false)`, kiểm tra `heapBuffer`/`directBuffer` phản ánh đúng `isDirect`.
3. Với `PooledByteBufAllocator.DEFAULT`, cấp/release nhiều buffer nhưng **không** khẳng định memory metric lập tức về 0.
4. Đóng Channel trước khi handler xử lý hết outbound, bảo đảm buffer chưa write do application sở hữu được release.
5. Dùng `EmbeddedChannel` test `SimpleChannelInboundHandler` auto-release và retained echo.
6. Test worker pool từ chối task và request timeout, bảo đảm không giữ direct ByteBuf vô hạn trong queue ứng dụng.
7. Kiểm tra không có giá trị hoặc secret cũ xuất hiện trong message mới khi ByteBuf được tái sử dụng.

## 20. Pooled allocator metrics: đo đúng ý nghĩa của bộ nhớ

Netty cung cấp metric cho allocator. Với `PooledByteBufAllocator` trong Netty 4.1.x, có thể xem `PooledByteBufAllocatorMetric`:

```java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocator allocator =
    PooledByteBufAllocator.DEFAULT;

PooledByteBufAllocatorMetric metric = allocator.metric();

System.out.println("heap arenas=" + metric.numHeapArenas());
System.out.println("direct arenas=" + metric.numDirectArenas());
System.out.println("usedHeapMemory=" + metric.usedHeapMemory());
System.out.println("usedDirectMemory=" + metric.usedDirectMemory());
```

**Quan trọng:** các chỉ số này phản ánh cách allocator thống kê memory theo implementation; không mặc định là tổng byte **đang readable** hay tổng capacity của **những ByteBuf còn sống**. Pool có thể tiếp tục giữ chunks/arenas để tái sử dụng sau khi mọi request của một giai đoạn đã hoàn thành.

Đừng suy:

```text
usedDirectMemory không về 0 sau release => chắc chắn leak
```

Thay bằng câu hỏi:

- Memory tăng mãi theo số message dù tải và số Channel đã ổn định?
- Khi dừng producer và hoàn tất pending requests, buffer sở hữu bởi ứng dụng còn ở đâu?
- Pool memory có tiến đến một mức ổn định hay tăng không giới hạn?
- RSS/container memory/GC/direct memory cùng thay đổi thế nào?
- Có còn những reference được giữ trong async worker queue, timer, reorder buffer hay attribute không?
- Leak detector có cảnh báo buffer không release trên nhánh lỗi/hủy nào?

### Metrics cần nhìn cùng nhau

| Metric/quan sát | Ý nghĩa |
|---|---|
| Heap use và GC pause | Chi phí quản lý object/buffer trên heap |
| Direct/native memory | RAM ngoài heap dùng cho I/O và phần native khác |
| Pooled allocator used heap/direct memory | Footprint theo kế toán của allocator |
| Số connection active/closing | Quy mô state và receive/outbound queues |
| Pending outbound bytes và `isWritable()` | Client chậm/backpressure |
| In-flight requests/worker tasks | Dữ liệu còn được ứng dụng giữ |
| Tỷ lệ allocation/reallocation và phân bố size | Độ phù hợp của lựa chọn capacity/allocator |
| Throughput, p95/p99 latency | Tác động hiệu năng end-to-end |
| Leak warnings và crash/OOM | Triệu chứng cần truy dấu theo ownership |

Đừng dùng `ChannelId` riêng của từng connection làm label metric ở quy mô lớn; nó gây **high cardinality**. Dùng log/trace để theo dõi ChannelId, metric nên gom theo nhóm kích thước/transport/loại request và trạng thái.

## 21. Leak detection và giám sát lifetime

`ResourceLeakDetector` hỗ trợ phát hiện một số trường hợp `ByteBuf` bị bỏ quên release. Trong test hoặc đợt debug chuyên biệt, có thể bật:

```text
-Dio.netty.leakDetection.level=advanced
```

Hoặc theo API tương ứng:

```java
ResourceLeakDetector.setLevel(
    ResourceLeakDetector.Level.ADVANCED
);
```

Cần import `io.netty.util.ResourceLeakDetector`. Chế độ kiểm tra sâu có overhead, nhất là khi số allocation lớn; nên dùng hợp lý cho môi trường phát triển/kiểm thử hoặc đợt chẩn đoán có kiểm soát.

**Không có cảnh báo leak không chứng minh không leak.** Detector có thể sampling, chỉ ghi nhận khi object đủ điều kiện GC, hoặc test chưa chạm nhánh lỗi. Ngược lại, nhiều ByteBuf còn refCnt hợp lệ nhưng bị giữ quá lâu trong queue vẫn làm memory tăng mà chưa chắc bị đánh dấu là leak.

### Sơ đồ truy vết ownership

```mermaid
flowchart TD
    A["Một ByteBuf được allocator cấp"] --> B{"Ứng dụng có giữ không?"}
    B -- "Có" --> C["Owner phải release hoặc transfer"]
    B -- "Không, đã transfer" --> D["Pipeline / next owner chịu trách nhiệm"]
    C --> E{"Có thêm retain/copy?"}
    E -- "Có" --> F["Thêm owner -> thêm cleanup"]
    E -- "Không" --> G["Release khi xong"]
    D --> H["Pipeline release khi tiêu thụ xong"]
    F --> G
    H --> I["Bộ nhớ có thể được trả về pool"]
    G --> I
```

Để điều tra leak, lập bảng mọi đường xử lý: success, connect/bind fail, write fail, timeout, Channel close, worker reject, task cancel, pool shutdown và reconnect. Mỗi buffer/retained reference cần có **đường dọn rõ ràng**.

## 22. Allocator và an toàn dữ liệu

Allocator pooled có thể tái sử dụng backing memory. Khi một buffer được cấp lại, **không giả định toàn bộ vùng writable đã được xóa bằng 0**. Điều này đặc biệt quan trọng nếu code tăng `writerIndex` quá vùng byte thực sự đã ghi rồi gửi đi.

Ví dụ sai:

```java
ByteBuf b = alloc.buffer(64);
b.setByte(0, 'A');
b.writerIndex(64); // SAI: công bố cả vùng chưa được khởi tạo.
channel.writeAndFlush(b);
```

Mẫu đúng:

```java
ByteBuf b = alloc.buffer(64);
b.writeByte('A');
channel.writeAndFlush(b); // readableBytes = 1.
```

Đừng nhầm:

- `clear()`: reset reader/writer indices, **không** xóa bytes vật lý.
- `release()`: trả quyền sở hữu storage, **không** bảo đảm scrub dữ liệu nhạy cảm.
- `capacity()`: độ dài vùng có thể dùng, **không** phải độ dài payload hợp lệ.
- `readableBytes()`: số bytes được công bố là unread trong logic ByteBuf, vẫn cần validate protocol.
- `isDirect()`: mô tả vị trí storage, **không** phải chỉ báo dữ liệu đã được mã hóa an toàn.

Nếu dữ liệu có bí mật như token/khóa, cần chính sách giữ tối thiểu, không log plaintext, xác định ai có thể tiếp cận memory dump và cân nhắc zeroing được thực hiện đúng lúc khi ứng dụng còn sở hữu buffer. Zeroing riêng cũng phải được thiết kế cẩn thận với shared views và lifecycle; **TLS không thay thế kiểm soát lifetime của plaintext buffer** trong application.

## 23. Async offload, TLS và tác động của allocator

### Tác vụ ở worker pool

Nếu worker xử lý message sau khi `channelRead0` kết thúc, input `ByteBuf` của `SimpleChannelInboundHandler` có thể đã được auto-release.

Hai lựa chọn:

**Copy sang dữ liệu riêng:**

```java
byte[] snapshot = new byte[message.readableBytes()];
message.getBytes(message.readerIndex(), snapshot);

// Sau đó mới submit snapshot vào bounded worker pool.
```

**Giữ một reference:**

```java
ByteBuf held = message.retainedDuplicate();

try {
    boundedPool.execute(() -> {
        try {
            processReadOnly(held);
        } finally {
            held.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    held.release();
    ctx.close();
}
```

`boundedPool`, `processReadOnly`, `message` và `ctx` là biến/hàm ứng dụng minh họa. Nếu worker task được nhận nhưng bị hủy/loại khỏi queue **trước khi chạy**, `finally` bên trong Runnable sẽ không chạy: owner của task queue phải có đường cleanup riêng. Không dùng `Thread.sleep` hay `Future.sync()` trong EventLoop để chờ worker rảnh.

Với pooled direct buffer, giữ retained reference trong queue lâu sẽ giữ vùng memory pool không thể tái sử dụng cho việc khác. Vì vậy **pooling có thể làm áp lực footprint trở nên khó thấy hơn nếu queue không giới hạn**; giải pháp là quota byte/task và backpressure, không chỉ thêm pool.

### TLS

`SslHandler` có buffer và công việc TLS riêng theo Channel. Direct vs heap có thể ảnh hưởng số lần copy/đường mã hóa, nhưng không được mặc định mọi buffer phải direct để TLS nhanh nhất. `SslContext` có thể được tái sử dụng theo hợp đồng; `SslHandler` thường tạo riêng per connection.

TCP `channelActive` không đồng nghĩa TLS handshake hoàn tất; theo dõi handshake future. Không retain plaintext buffer chỉ để trì hoãn cleanup vô hạn. Khi handshake lỗi hoặc Channel đóng, giải phóng mọi application-owned queue/buffer, đồng thời để TLS handler xử lý phần ownership mà nó nhận theo pipeline.

### UDP

`NioDatagramChannel` dùng `DatagramPacket` với `ByteBuf content()`. Mỗi datagram là một đơn vị dữ liệu; vẫn cần đọc `readableBytes()`, giới hạn message size và release đúng ownership:

```java
ByteBuf payload = datagramChannel.alloc().ioBuffer(32);
payload.writeBytes(new byte[] {1, 2, 3});

datagramChannel.writeAndFlush(
    new DatagramPacket(payload, recipient)
);
// Ownership của DatagramPacket + content được transfer.
// Không payload.release() ngay sau đó.
```

`datagramChannel`, `recipient` và imports do ứng dụng cung cấp. UDP không có TCP handshake hay đảm bảo delivery/ordering; reference counting và allocator không giải quyết cơ chế reliability của giao thức.

## 24. Backpressure: khi vấn đề không phải allocator chậm

Một ứng dụng gửi nhanh hơn client có thể đọc sẽ tạo pending data:

```text
Producer -> application queue -> codec/TLS -> Netty outbound -> kernel socket -> peer
               |                    |                |
             buffers              buffers          pending
             chưa write           trung gian        messages
```

Dù pooled allocator cấp buffer cực nhanh, **tốc độ tạo vượt tốc độ tiêu thụ** vẫn làm tổng số ByteBuf sống tăng.

Các giới hạn cần phối hợp:

- `Channel.isWritable()` và `channelWritabilityChanged(...)` để điều tiết producer outbound.
- `ChannelOption.WRITE_BUFFER_WATER_MARK` làm tín hiệu high/low của Netty; **không phải memory cap cứng**.
- Số request in-flight, size message, tổng bytes của application queue, worker queue và reorder buffer.
- `AUTO_READ`/`read()` nếu dùng chính sách tạm dừng inbound khi handler/worker không theo kịp.
- Timeout, hủy request, close Channel và release mọi buffer application còn sở hữu.

**`ByteBuf.isWritable()` khác `Channel.isWritable()`.** Cái đầu cho biết `writerIndex` còn cách `capacity` bao xa; cái sau là tín hiệu về pending outbound ở cấp Channel. Gọi `ensureWritable(...)` trên một buffer **không sửa được** client đọc chậm.

## 25. Cách lựa chọn dựa trên workload, không dựa trên khẩu hiệu

Đừng thiết kế tiêu chí “always pooled, always direct” cho mọi hệ thống. Một bảng quyết định thực dụng:

| Đặc điểm workload | Khởi đầu cân nhắc | Cần đo thêm |
|---|---|---|
| Nhiều TCP connection, cấp phát thường xuyên, message nhỏ/vừa | Dùng allocator theo Channel; cân nhắc pooled | Allocation rate, p99 latency, pool footprint |
| Tác vụ test đơn lẻ, ít message, cần dễ kiểm soát | Unpooled heap hoặc test allocator | Thời gian chạy, correctness, release |
| I/O thuần socket với payload lớn | `ioBuffer` / direct nếu lợi ích đo được | Copies, throughput, direct memory, TLS |
| Xử lý Java cần `byte[]` thường xuyên | Heap buffer hoặc snapshot thích hợp | Chi phí copy, GC, peak heap |
| Header + payload lớn, muốn tránh copy | Composite buffer có giới hạn component | Throughput, component overhead, TLS path |
| Nhiều buffer rất lớn nhưng tồn tại lâu | Quota bộ nhớ, giới hạn in-flight; kiểm tra pooling | RSS, queue bytes, fragmentation |
| Service trong container có hạn RAM chặt | Giới hạn concurrency/caches/memory, profiling | RSS, native memory, cgroup OOM, GC |
| Dữ liệu nhạy cảm | Init đầy đủ, retention tối thiểu, chính sách scrub | Khả năng leak/log và lifecycle plaintext |

**Một benchmark phù hợp** cần cố định hoặc ghi nhận: phiên bản Netty và JDK, OS/container, transport NIO/epoll/kqueue, số EventLoop, TLS bật/tắt, phân bố kích thước message, tỷ lệ heap/direct, số connection đồng thời, trạng thái warm-up, thời gian chạy và cơ chế tạo tải.

So sánh ít nhất:

1. Throughput và p50/p95/p99 latency end-to-end, không chỉ độ nhanh của `alloc.buffer()`.
2. CPU, GC, heap và native/direct memory.
3. Peak memory/RSS và footprint khi idle sau khi tải đã hạ.
4. Số allocation, tỷ lệ lớn/nhỏ, retry/failure và lỗi leak.
5. Backpressure và độ sâu queue khi peer chậm.
6. Tính đúng: framing, reference counting, timeout và cleanup khi Channel close.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `capacity()` làm payload length | Có thể gửi byte chưa được ghi/đã tiêu thụ | Dùng `readableBytes()` và validate frame |
| Coi pooled là direct | Nhầm hai trục thiết kế | Xác định allocator và `isDirect()` riêng |
| Coi direct luôn nhanh hơn heap | Tối ưu sai workload | Benchmark đường I/O thực, có TLS/codec nếu dùng |
| Coi unpooled không cần release | Leak/lifetime lỗi | Quản lý ownership mọi ByteBuf theo contract |
| Tạo `new PooledByteBufAllocator` cho mỗi message | Overhead, footprint bất thường | Dùng allocator chung/Channel allocator |
| Quên `release()` khi xử lý locally | Memory không được trả lại đúng lúc | `try/finally` khi còn là owner |
| `release()` sau `writeAndFlush(buf)` | Double release/use-after-release | Transfer ownership cho pipeline |
| `retainedDuplicate()` rồi không release phần giữ thêm | Leak/giữ pool chunk lâu | Owner downstream/task phải release |
| Gọi `clear()` tưởng free/zero memory | Không giải phóng hoặc xóa dữ liệu | Release và scrubbing policy đúng |
| Nghĩ `usedDirectMemory>0` sau idle là leak | Pool có thể giữ memory để tái sử dụng | Đo trend, sống lâu, queues, RSS |
| Bật `SO_RCVBUF` để đổi kích thước mọi ByteBuf | Sai tầng OS socket vs application | Chọn `ChannelOption.ALLOCATOR` hoặc `RCVBUF_ALLOCATOR` đúng mục đích |
| Dùng `buffer(...)` rồi khẳng định buffer chắc chắn direct | Default phụ thuộc preference và runtime | Dùng `directBuffer(...)` khi bắt buộc |
| Ép `ensureWritable` với length không tin cậy | RAM tăng/OOM | Giới hạn frame/message size trước |
| Tăng số EventLoop + caches vô hạn | Footprint native/heap tăng | Chọn thread/arena/caches theo benchmark |
| Dùng `isWritable()` của ByteBuf thay backpressure Channel | Producer không giảm tốc khi peer chậm | `channel.isWritable()`, quota, watermark |
| Giữ ByteBuf trong worker queue không giới hạn | Memory tăng dù pool và refCnt đúng | Bounded executor/byte quotas |
| Chia sẻ một ByteBuf mutable cho nhiều thread | Data race ở indices/backing bytes | Copy/immutable snapshot/owner executor |
| Composite addComponents rồi release component lần nữa | Double release | Bàn giao ownership theo hợp đồng composite |
| Cho rằng `EmbeddedChannel` test performance của pool | Không có socket/transport thật | Integration + benchmark |
| Tưởng TLS tự xử lý mọi plaintext buffer lifetime | Leaks ở app queue vẫn có thể xảy ra | Theo dõi ownership đến từng boundary |

## 27. Bài tập thực hành

**Bài 1 — Hai trục lựa chọn.** Tạo bốn buffer: pooled heap, pooled direct, unpooled heap và unpooled direct. In `isDirect`, capacity, readableBytes, refCnt. Giải thích vì sao không thể suy “pooled” từ `isDirect`.

**Bài 2 — Channel allocator.** Cấu hình `ChannelOption.ALLOCATOR` cho TCP client, `childOption(ChannelOption.ALLOCATOR,...)` cho accepted server child. In class allocator của `channel.alloc()` và `child.alloc()`; kiểm tra đúng scope.

**Bài 3 — Phân biệt receive buffer.** Viết bảng mô tả `SO_RCVBUF`, `RCVBUF_ALLOCATOR` và `ALLOCATOR`: tầng OS, quyết định kích thước mỗi read, và cấp phát ByteBuf. Thử thay một option, giải thích vì sao không tương đương thay hai option còn lại.

**Bài 4 — Capacity và dữ liệu hợp lệ.** Cấp buffer `initialCapacity=16`, `maxCapacity=128`, ghi đúng 5 byte. Gọi `ensureWritable(60)`; xác minh `readableBytes` vẫn là 5. Đừng gửi cả capacity.

**Bài 5 — Ownership của Echo.** Chạy `AllocatorTcpEchoDemo` và viết phiên bản dùng `ctx.alloc().buffer(...)` + copy thay vì `retainedDuplicate()`. Kiểm tra response đúng và không double-release khi input auto-release.

**Bài 6 — EmbeddedChannel.** Chạy `AllocatorEmbeddedCheck`, chuyển cấu hình sang pooled allocator, so sánh nội dung output và lifecycle (không assert memory metric về 0 sau close). Thêm trường hợp handler ném exception, đảm bảo mọi buffer ứng dụng còn sở hữu được dọn.

**Bài 7 — Composite buffer.** Tạo header 4 byte + body 2 KiB, ghép bằng `CompositeByteBuf`, so sánh với bản copy vào một buffer. Kiểm tra correctness và release khi write fail/Channel close.

**Bài 8 — Worker queue và direct memory.** Offload xử lý payload sang bounded executor. So sánh snapshot `byte[]` và `retainedDuplicate`, thêm tình huống pool reject, task cancel trước khi chạy, shutdown và completion sau Channel close. Xác định ai cleanup từng reference.

**Bài 9 — Benchmark có kiểm soát.** Chạy tải loopback nhiều kích thước (ví dụ 64 B, 4 KiB và 256 KiB) với cấu hình pooled/unpooled, heap/direct, có và không TLS. Đo latency percentile, throughput, GC, direct memory, RSS và queue depth; giải thích tại sao một kết quả đơn lẻ không đủ kết luận mặc định.

### Câu hỏi nhanh và đáp án

1. **`ByteBufAllocator` làm gì?** Cấp phát ByteBuf theo chính sách, không tự quản lý toàn bộ request lifecycle của ứng dụng.
2. **Pooled có nghĩa direct?** Không, pooled có thể cấp heap hoặc direct.
3. **Direct có nghĩa unpooled?** Không.
4. **`ByteBufAllocator.DEFAULT` luôn một implementation cố định?** Không nên giả định khi có khác biệt cấu hình/phiên bản.
5. **`heapBuffer()` có tự tạo payload không?** Không, buffer mới thường chưa có readable bytes.
6. **`ioBuffer()` chắc chắn direct?** Không phải hợp đồng tuyệt đối ở mọi runtime.
7. **`isDirect()` nói được buffer pooled hay không?** Không.
8. **Unpooled ByteBuf có cần release?** Có khi caller sở hữu reference-counted buffer.
9. **`ensureWritable(n)` có thay writerIndex không?** Không, chỉ bảo đảm khả năng ghi nếu có thể.
10. **`clear()` có release buffer không?** Không.
11. **`channel.alloc()` dùng để làm gì?** Lấy allocator từ config Channel.
12. **`ServerBootstrap.childOption(ALLOCATOR,...)` áp dụng cho ai?** Accepted TCP child Channels.
13. **`SO_RCVBUF` có phải capacity của mọi ByteBuf?** Không, nó là socket option.
14. **`ByteBuf.isWritable()` có nghĩa Channel có thể gửi nhanh?** Không.
15. **Pool metric không về 0 sau release có chắc leak?** Không, pool có thể giữ chunks để tái sử dụng.
16. **Reference counting đúng có bảo đảm memory không tăng?** Không, các buffer được giữ hợp lệ trong queue vô hạn vẫn có thể làm OOM.
17. **`retainedDuplicate()` có copy payload độc lập không?** Không, có thể chia sẻ backing memory.
18. **Composite có tự đảm bảo zero-copy trên TLS/socket?** Không.
19. **Memory direct có thể gây OOM container?** Có, nó vẫn tiêu tốn RAM ngoài heap.
20. **Allocator nhanh có thay thế backpressure?** Không; phải điều tiết producer và giới hạn pending data.

## 28. Checklist thiết kế cấp phát bộ nhớ

- [ ] Đã phân biệt rõ quyết định pooled/unpooled và heap/direct, không gộp thành một nhãn.
- [ ] Mỗi loại buffer có lý do về throughput/latency/copy/footprint thay vì suy đoán.
- [ ] Handler dùng `ctx.alloc()`/`channel.alloc()` và không tạo allocator mới mỗi request.
- [ ] `initialCapacity` dựa vào phân bố payload thực tế; `maxCapacity` theo giới hạn protocol và memory budget.
- [ ] Chỉ sử dụng `[readerIndex,writerIndex)` làm vùng unread; không gửi cả capacity.
- [ ] Đã phân biệt `ChannelOption.ALLOCATOR`, `RCVBUF_ALLOCATOR` và `SO_RCVBUF`.
- [ ] Phần ownership khi allocate, transfer, retain/copy, close và fail đều có cleanup.
- [ ] Inbound auto-release/handler adapter được sử dụng đúng loại.
- [ ] Outbound buffer đã transfer không bị release thủ công lần nữa.
- [ ] Composite components được giải phóng theo đúng hợp đồng; lỗi partial handoff có handling.
- [ ] Không dùng chung ByteBuf mutable qua thread mà thiếu synchronization/ownership.
- [ ] Quota in-flight, pending bytes, worker tasks và outbound backpressure có giới hạn.
- [ ] Metrics pool/heap/direct/RSS và p95/p99 latency được quan sát cùng nhau.
- [ ] Leak detector và test bao phủ exception, timeout, cancel, reconnect và Channel close.
- [ ] Dữ liệu nhạy cảm không được công bố qua vùng chưa khởi tạo hoặc retention quá dài.

## 29. Tổng kết

**`ByteBufAllocator` quyết định cách cấp phát vùng chứa dữ liệu; nó không thay thế việc quản lý chỉ số, quyền sở hữu và giới hạn bộ nhớ.** Heap/direct nói về vị trí lưu trữ; pooled/unpooled nói về khả năng tái sử dụng. `buffer`, `heapBuffer`, `directBuffer`, `ioBuffer` và `compositeBuffer` nên được chọn theo mục tiêu rõ ràng và kết quả đo trên chính workload.

Trong Netty, mặc định hợp lý thường là **bắt đầu bằng allocator của Channel**, giới hạn capacity theo protocol, chuyển quyền sở hữu `ByteBuf` đúng lúc, release buffer do mình còn sở hữu và dùng backpressure để ngăn tích tụ. Khi cần tối ưu, hãy xem đồng thời throughput, latency, GC, native memory, allocator metrics và pending queues; đừng kết luận chỉ từ một giá trị `refCnt` hoặc một lần benchmark. Cách tiếp cận này giúp hệ thống TCP/UDP có codec, TLS và xử lý bất đồng bộ vừa hiệu quả vừa kiểm soát được tài nguyên.
