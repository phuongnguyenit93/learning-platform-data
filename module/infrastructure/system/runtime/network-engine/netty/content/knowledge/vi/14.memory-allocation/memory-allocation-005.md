# Heap memory, direct memory và bộ nhớ native của tiến trình

## 1. Vì sao heap còn trống mà tiến trình Netty vẫn hết bộ nhớ?

Một TCP server Netty chạy trong container giới hạn **1 GiB RAM**, với Java heap `-Xmx384m`. Dashboard JVM cho thấy heap used chỉ khoảng 250 MiB, nhưng process vẫn bị kernel hoặc container runtime kết thúc vì vượt memory limit. Đây không phải mâu thuẫn: **Java heap chỉ là một phần của bộ nhớ tiến trình**.

Server có thể đồng thời sử dụng:

- **Heap memory** cho POJO, `String`, `byte[]`, task/queue và một số `ByteBuf`.
- **Direct memory** cho payload byte nằm ngoài Java heap, thường dùng trong network I/O qua `ByteBuffer` hoặc Netty direct `ByteBuf`.
- **Bộ nhớ native khác** cho thread stacks, metaspace, JIT code cache, JVM runtime, OpenSSL/TLS, JNI/native transport, mapped files và những allocations của thư viện khác.
- **Bộ nhớ kernel/cgroup** liên quan đến socket buffers, file cache và accounting của container, có thể không xuất hiện dưới Java heap hoặc process RSS theo cách người dùng mong đợi.

**Direct memory thường là một phần của native/off-heap memory, không phải một nhóm thứ ba hoàn toàn tách rời để cộng trùng với tổng native.** Thuật ngữ phụ thuộc dashboard; phải đọc định nghĩa metric.

Bài học **“Heap memory, direct memory và bộ nhớ native của tiến trình”** nằm trong chương **Cấp phát bộ nhớ** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Mục tiêu của module là xây dựng client/server TCP/UDP bất đồng bộ với `EventLoop`, `Channel`, `ChannelPipeline`, codec, quản lý `ByteBuf`/reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.

Sau bài này, bạn cần phân biệt vị trí cấp phát và ownership của buffer, hiểu Netty pooling, đo RSS/direct/native đúng cách, lập ngân sách cho container và chẩn đoán khi heap không tăng nhưng process vẫn gặp memory pressure.

## 2. Bản đồ bộ nhớ JVM process và các loại số đo

### 2.1. Ba góc nhìn không hoàn toàn loại trừ nhau

```mermaid
flowchart TB
    P["Tiến trình Java / Netty"]
    P --> H["Java heap<br/>objects, byte[], heap ByteBuf"]
    P --> N["Off-heap / native userspace"]
    N --> D["Direct buffers<br/>NIO / Netty direct ByteBuf"]
    N --> T["Thread stacks"]
    N --> R["Metaspace, code cache,<br/>JVM runtime"]
    N --> X["TLS/OpenSSL, JNI,<br/>native transport, malloc"]
    N --> F["Mapped files và libraries"]
    P --> K["Resources của OS / cgroup"]
    K --> KB["Socket buffers, kernel memory,<br/>file cache, accounting"]
    K -. "Không đồng nghĩa process RSS" .- N
```

Sơ đồ trên là **mô hình khái niệm**, không phải layout địa chỉ thực tế. Một object Java nhỏ có thể quản lý một vùng direct rất lớn; phần wrapper của nó trên heap không phản ánh dung lượng backing memory. Một native library có thể allocate memory độc lập với Netty allocator.

### 2.2. Heap used, committed, reserved và RSS khác nhau

| Khái niệm | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| **Heap used** | Bộ nhớ Java heap được đo đang chứa object. | Không phải tổng memory của process. |
| **Heap committed** | Phần heap mà JVM đã cam kết cho runtime. | Có thể lớn hơn heap used. |
| **Heap max** | Mức heap tối đa theo JVM policy. | Không khống chế native allocations. |
| **Direct buffer capacity** | Tổng capacity của buffer được một hệ thống metric theo dõi. | Không nhất thiết bằng resident bytes. |
| **Pooled allocator used memory** | Bytes allocator Netty quản lý/cấp phát theo định nghĩa metric. | Không đồng nghĩa active payload bytes. |
| **Reserved virtual memory** | Vùng không gian địa chỉ ảo đã dành trước. | Không đồng nghĩa RAM vật lý thực dùng. |
| **Committed native memory** | Bộ nhớ mà một subsystem đã commit theo cơ chế của nó. | Không luôn bằng RSS. |
| **RSS** | Resident pages được tính vào process. | Có thể gồm trang shared/file-backed; không cộng trực tiếp với NMT. |
| **Cgroup memory usage** | Accounting trong memory cgroup. | Có thể gồm file cache và kernel memory ngoài process RSS. |

**Không cộng máy móc** các bộ đếm có phần giao nhau. Chẳng hạn Netty direct memory có thể đã được phản ánh trong một hạng mục native hoặc RSS; NMT committed và RSS cũng không phải hai nguồn độc lập để cộng lại.

### 2.3. Vì sao -Xmx không phải mức RAM tối đa?

`-Xmx` chủ yếu giới hạn Java heap. Ngoài heap, JVM vẫn có metaspace, code cache, stacks, direct buffers, memory mappings, native transport và TLS. Vì vậy cấu hình `-Xmx384m` không bảo đảm process sử dụng tối đa 384 MiB RAM, cũng không bảo đảm chạy an toàn trong container 384 MiB.

Một heap được cấp lớn hơn có thể làm **headroom cho native memory nhỏ hơn** dưới cùng giới hạn container. Đây là lý do tăng `-Xmx` một cách tùy tiện có thể làm OOMKilled xảy ra sớm hơn.

## 3. Heap memory: dữ liệu Java và heap ByteBuf

### 3.1. Heap gồm những gì trong ứng dụng mạng?

Phần lớn object Java được GC quản lý trong heap. Ví dụ: request/response POJO, `String`, `byte[]`, JSON tree, request ID map, task queue, decoder output, session state và vùng payload của heap `ByteBuf`.

```java
byte[] copy = new byte[8192]; // Byte payload nằm trong heap.

// Netty heap buffer:
ByteBuf heap = PooledByteBufAllocator.DEFAULT.heapBuffer(8192);
try {
    assert !heap.isDirect();
    heap.writeInt(42);
    heap.writeByte(7);
} finally {
    heap.release();
}
```

Đoạn mã giả định đã import `io.netty.buffer.ByteBuf` và `io.netty.buffer.PooledByteBufAllocator`.

**Tại sao heap ByteBuf vẫn phải release?** Vì Netty pooled heap buffer sử dụng **reference counting** để trả region về pool và tái sử dụng đúng lifetime. GC quản lý heap objects nhưng **không thay thế** contract quản lý buffer của Netty.

### 3.2. Trade-off của heap buffer

Heap có lợi thế cho một số xử lý thuần Java và API yêu cầu `byte[]`. Tuy nhiên:

- Tạo nhiều `byte[]` lớn hoặc POJO từ codec có thể tăng allocation rate và GC pressure.
- Một số native I/O path có thể cần buffer direct/staging; tùy JDK, OS và transport.
- Copy từ direct sang heap có thể tạo **hai bản payload đang sống**.
- Heap allocation nhiều khi rất nhanh nhờ các cơ chế tối ưu của JVM; **không nên kết luận direct luôn nhanh hơn**.

Cần phân biệt tốc độ allocation, throughput, CPU, số lần copy, GC pause, p99 latency và tổng RSS khi chọn memory layout.

## 4. Direct memory: buffer payload ở ngoài Java heap

### 4.1. Direct ByteBuffer và Netty direct ByteBuf

Java NIO cung cấp `ByteBuffer.allocateDirect(...)`. Netty cung cấp `ByteBufAllocator.directBuffer(...)`:

```java
import java.nio.ByteBuffer;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;

ByteBuffer nio = ByteBuffer.allocateDirect(4096);
nio.putInt(1234);

ByteBuf netty = PooledByteBufAllocator.DEFAULT.directBuffer(4096);
try {
    assert netty.isDirect();
    assert netty.refCnt() == 1;
    netty.writeInt(1234);
} finally {
    netty.release();
}
```

NIO direct buffer có Java wrapper trên heap và backing bytes ngoài heap. Với Netty direct `ByteBuf`, lifetime payload thường gắn với reference count/allocator. Một số allocation path có thể khác biệt giữa JDK và các phiên bản Netty, bao gồm việc dùng native/no-cleaner memory.

**Không hiểu “ngoài heap” thành “miễn phí” hoặc “GC không cần quan tâm”.** Direct memory vẫn hữu hạn; các object wrapper/metadata có thể nằm trên heap, nhưng backing memory có thể không xuất hiện trong heap histogram.

### 4.2. Direct memory có giảm copy không?

Direct memory có thể giúp giao tiếp với native I/O hiệu quả hơn tùy đường dữ liệu, nhưng **không đồng nghĩa zero-copy toàn trình**:

- Encoder có thể chuyển `String`/JSON thành byte.
- TLS phải xử lý plaintext/ciphertext và records.
- Kernel/network stack vẫn có các bước chuyển dữ liệu.
- Handler có thể gọi `copy()` hoặc `getBytes()` để tạo bản heap copy.
- Pooled allocator có chi phí quản lý cache/arena và vấn đề fragmentation.

Lợi ích thực phụ thuộc payload, số connections, transport, TLS, hệ điều hành, CPU cache, outbound queue và hiệu năng JVM. **Đo trong workload thật** thay vì dựa vào khẩu hiệu “native luôn nhanh”.

### 4.3. Direct và pooled là hai trục độc lập

| Kiểu payload | Unpooled | Pooled |
| --- | --- | --- |
| **Heap** | Heap buffer không tái sử dụng qua Netty pool. | Heap buffer vùng dữ liệu được reuse qua allocator. |
| **Direct** | Direct buffer cấp phát theo nhu cầu, lifetime theo contract allocator. | Direct buffer lấy region từ pool; release có thể chỉ trả slot vào pool. |

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.buffer.PooledByteBufAllocator;

ByteBuf h1 = Unpooled.buffer(1024);
ByteBuf d1 = Unpooled.directBuffer(1024);
ByteBuf h2 = PooledByteBufAllocator.DEFAULT.heapBuffer(1024);
ByteBuf d2 = PooledByteBufAllocator.DEFAULT.directBuffer(1024);
try {
    assert !h1.isDirect();
    assert d1.isDirect();
    assert !h2.isDirect();
    assert d2.isDirect();
} finally {
    h1.release();
    d1.release();
    h2.release();
    d2.release();
}
```

Khi cần một backing type cụ thể, sử dụng `heapBuffer()` hoặc `directBuffer()` và xác minh `isDirect()`. Không dựa vào tên `ByteBufAllocator.DEFAULT` để suy đoán mọi phiên bản/transport đều chọn một loại.

## 5. Native memory rộng hơn direct memory

### 5.1. Những nguồn tiêu thụ ngoài heap ít được chú ý

| Thành phần | Ví dụ | Vì sao cần theo dõi? |
| --- | --- | --- |
| **Thread stacks** | EventLoop, worker executors, JVM internal threads. | Nhiều thread cùng tiêu tốn stack và chi phí scheduling. |
| **Metaspace** | Metadata của class/class loader. | Class loader leak ảnh hưởng native footprint. |
| **JIT code cache** | Machine code runtime biên dịch. | Không thuộc Java heap object. |
| **Direct buffers** | Netty pooled direct, NIO direct. | Payload I/O của nhiều connections. |
| **Native transport** | Epoll/KQueue I/O structures khi dùng. | Memory behavior thay đổi theo transport/OS. |
| **Native TLS** | OpenSSL và buffers của provider tương ứng. | Handshake burst có thể tăng native usage. |
| **JNI/library memory** | malloc/native C allocations. | Không phải mọi allocation hiện trong Java metrics. |
| **Mappings/shared libraries** | mmap, file-backed pages, loaded libraries. | Virtual/resident accounting khác nhau. |
| **JVM runtime** | GC/native runtime metadata. | Cần headroom ngoài heap. |

Một request TLS có thể giữ **cùng lúc** Java POJO, direct ByteBuf, TLS native buffers và kernel socket buffers. Đừng coi `ByteBuf.isDirect()==false` là bằng chứng cả request chỉ dùng heap.

### 5.2. TLS/native transport và giới hạn suy luận

Chuyển từ NIO sang Epoll/KQueue hoặc từ JDK TLS sang OpenSSL có thể đổi footprint và throughput; **không có quy tắc mặc định “native luôn nhanh hơn/ít RAM hơn”**. So sánh có giá trị phải giữ nguyên concurrency, message size, codec, ciphers, số EventLoop, allocator, queue limits và phiên bản runtime.

TLS handshake memory còn khác steady-state: benchmark chỉ đo idle connections có thể bỏ sót peak khi cùng lúc nhiều client kết nối và xác thực.

## 6. Netty PooledByteBufAllocator: vì sao release rồi RSS không giảm?

### 6.1. Pool cấp phát để tái sử dụng

`PooledByteBufAllocator` có thể quản lý các arenas, chunks, pages/subpages, size classes và thread-local caches (cấu trúc cụ thể phụ thuộc phiên bản). Mục tiêu là giảm chi phí malloc/cấp phát khi ứng dụng tạo hàng triệu buffer nhỏ qua network I/O.

```mermaid
flowchart TD
    A["Yêu cầu directBuffer(4096)"] --> B["PooledByteBufAllocator"]
    B --> C{"Pool còn region phù hợp?"}
    C -->|Có| D["Lấy region tái sử dụng"]
    C -->|Không| E["Cấp phát backing chunk"]
    E --> D
    D --> F["ByteBuf refCnt=1"]
    F --> G["Handler/codec/outbound"]
    G --> H["release → refCnt=0"]
    H --> I["Trả region vào pool/cache"]
    I --> C
    I -. "Backing pages có thể vẫn resident" .-> J["RSS chưa giảm"]
```

**Release không đồng nghĩa trả memory cho OS ngay lập tức.** Một vùng buffer có thể đã không còn active request sử dụng nhưng chunk vẫn được giữ trong pool để đáp ứng đợt traffic tiếp theo. Đó là **pool retention hợp lệ**, không mặc nhiên là memory leak.

### 6.2. Active payload bytes không giống reserved chunks

Ví dụ giả định: pool có 64 MiB backing chunks do từng gặp traffic peak, nhưng hiện chỉ 8 MiB message payload đang được dùng. Tùy Netty allocator/version:

- Allocator used/direct metric có thể vẫn báo gần dung lượng backing đã quản lý.
- Active allocations có thể đã giảm đáng kể.
- RSS có thể giữ các trang từng được truy cập.
- Đợt traffic sau có thể tái sử dụng chúng mà không làm native allocation tăng mạnh.

Đây là minh họa để phân biệt **reserved/reusable** với **active/leaked**, không phải tỷ lệ cố định của Netty.

### 6.3. So sánh retention, fragmentation, leak và backlog

| Hiện tượng | Dấu hiệu | Cách diễn giải |
| --- | --- | --- |
| Pool retention | Active references giảm; chunks vẫn được reuse. | Có thể là cache hợp lệ. |
| Fragmentation/size-class overhead | Backing lớn hơn tổng payload cần dùng. | Cần đo sizing và pattern phân bổ. |
| Reference leak | Active references không về, usage tăng lâu dài. | Kiểm tra thiếu release. |
| Work backlog | In-flight/queue tăng theo latency. | Bộ nhớ đang có owner nhưng áp lực quá cao. |
| Unbounded queues | Heap copy/direct retained buffers tăng không kiểm soát. | Thiếu admission control, không chỉ allocator tuning. |

Tạo quá nhiều EventLoop/worker threads có thể làm memory footprint tăng qua stack và cache. Ngược lại, giảm thread quá mức có thể khiến I/O chậm và backlog tăng. Chọn cấu hình bằng metrics thay vì một công thức cứng.

## 7. ByteBuf: vị trí payload và quyền sở hữu là hai câu hỏi khác nhau

### 7.1. isDirect và refCnt không trả lời cùng một câu hỏi

- `buf.isDirect()`: payload buffer có thuộc direct memory theo định nghĩa Netty không?
- `buf.refCnt()`: hiện còn bao nhiêu reference được giữ hợp lệ?
- `buf.capacity()`: dung lượng logic của ByteBuf.
- `buf.readableBytes()`: số byte logic đã ghi nhưng chưa tiêu thụ.
- `buf.alloc()`: allocator gắn với buffer.

Một ByteBuf có capacity 4 MiB nhưng chỉ 100 byte readable không có nghĩa nó chỉ chiếm 100 byte backing allocation. Ngược lại, một ByteBuf pooled capacity nhỏ cũng có thể thuộc chunk lớn được chia sẻ.

```java
ByteBuf direct = PooledByteBufAllocator.DEFAULT.directBuffer(32);
try {
    assert direct.isDirect();
    assert direct.refCnt() == 1;
    direct.writeBytes(new byte[] {1, 2, 3, 4});
    assert direct.readableBytes() == 4;
} finally {
    direct.release();
}
```

### 7.2. Các phương thức tạo view và copy

| API | Tạo bản copy byte? | Tăng reference? | Hệ quả |
| --- | --- | --- | --- |
| `ByteBuf b = a` | Không. | Không. | Hai biến, cùng owner/lifetime. |
| `slice()` | Không. | Không. | View chia sẻ backing. |
| `duplicate()` | Không. | Không. | View/index riêng, không giữ lifetime. |
| `retainedSlice()` | Không. | Có. | Consumer mới phải release. |
| `retainedDuplicate()` | Không. | Có. | Share data, thêm reference. |
| `copy()` | Có. | Bản sao có ownership riêng. | Tốn CPU/memory nhưng data độc lập. |
| `nioBuffer()` | View/representation NIO theo contract. | Không cấp một ownership Netty mới. | Giữ parent ByteBuf sống khi dùng view. |

**Đừng dùng NIO view sau khi parent ByteBuf đã bị release**. Một vùng pooled direct có thể được sử dụng lại cho connection khác. Nếu thư viện tiêu thụ ByteBuffer bất đồng bộ, giữ reference parent tới khi thư viện xong hoặc copy payload theo contract.

### 7.3. Không giả định direct ByteBuf có backing byte[]

```java
byte[] snapshot = new byte[buf.readableBytes()];
buf.getBytes(buf.readerIndex(), snapshot);
```

Đoạn này hoạt động với heap/direct và tạo heap copy độc lập. Tránh gọi `buf.array()` không kiểm tra: direct buffer thường không expose array; khi `hasArray()` true, cần xét thêm `arrayOffset()` và `readerIndex()`.

## 8. Reference counting trong ChannelPipeline

### 8.1. SimpleChannelInboundHandler tự release message đã chấp nhận

`SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release input đã được nó chấp nhận sau `channelRead0()`:

```java
public final class InspectHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        int size = msg.readableBytes();
        // Không giữ message sau callback.
        recordSize(size);
    }

    private void recordSize(int bytes) {
        // Chỉ cập nhật metrics nhẹ.
    }
}
```

Không gọi `msg.release()` thủ công trong ví dụ này; nền handler sẽ làm. Message **không khớp kiểu** được handler tự forward và không auto-release tại đó. Với `ChannelInboundHandlerAdapter` override để consume mà không forward, ứng dụng phải release.

### 8.2. Echo cùng direct ByteBuf cần retain

```java
public final class EchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.writeAndFlush(msg.retain());
    }
}
```

Reference inbound được auto-release, còn outbound sở hữu reference được retain cho tới khi ghi/cleanup. Không release cùng buffer lần nữa ngay sau `writeAndFlush` khi ownership đã chuyển cho pipeline.

Nếu protocol TCP yêu cầu length-prefix, thêm outbound encoder đúng vị trí; nếu có TLS, đảm bảo `SslHandler` nằm trên đường outbound. Ownership đúng **không tự chứng minh** bytes đã tới peer hoặc ứng dụng peer đã xử lý.

### 8.3. Async worker: copy hoặc giữ reference riêng

**Sai:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workers.execute(() -> process(msg)); // Input có thể đã auto-release.
}
```

**Cách copy sang heap snapshot:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        workers.execute(() -> process(snapshot));
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        ctx.close();
    }
}
```

**Cách giữ vùng direct mà không copy:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf owned = msg.retainedDuplicate();
    try {
        workers.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release();
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        owned.release();
        ctx.close();
    }
}
```

`workers` là bounded executor do ứng dụng cung cấp; `process(byte[])`/`processReadOnly(ByteBuf)` là các hàm minh họa. Production còn cần cleanup khi task bị cancel trước khi chạy, timeout, shutdown và bảo vệ dữ liệu chia sẻ giữa threads.

**Copy tăng heap pressure, retain kéo dài direct lifetime.** Cả hai đều cần giới hạn request in-flight và queue để tránh memory exhaustion.

## 9. Giới hạn bộ nhớ: heap, JVM direct và Netty allocator

### 9.1. Những cấu hình thường thấy

| Cấu hình | Phạm vi tác dụng | Điều không được hiểu nhầm |
| --- | --- | --- |
| `-Xms` và `-Xmx` | Heap ban đầu/tối đa của JVM. | Không phải giới hạn toàn process. |
| `-XX:MaxDirectMemorySize=...` | Ngân sách cho direct buffers theo cơ chế JVM/JDK. | Không khống chế mọi native/JNI/TLS allocations. |
| `-Xss` | Stack size liên quan mỗi Java thread. | Không tự giới hạn tổng thread count. |
| `-XX:MaxMetaspaceSize=...` | Giới hạn metaspace nếu có đặt. | Đặt quá thấp có thể gây lỗi class metadata. |
| `-XX:NativeMemoryTracking=summary` | Bật HotSpot NMT summary để quan sát. | Không phải memory limit và có chi phí runtime. |
| Các Netty system properties về allocator/direct memory | Ảnh hưởng một số allocation paths của Netty. | Default và cách hạch toán phụ thuộc Netty/JDK/platform. |

Ví dụ khởi động JVM mang tính **minh họa**:

```bash
java \
  -Xms256m \
  -Xmx384m \
  -XX:MaxDirectMemorySize=256m \
  -XX:NativeMemoryTracking=summary \
  -jar netty-service.jar
```

Cần kiểm thử theo đúng JDK, Netty version, transport, TLS provider và memory limit của môi trường. Không copy thông số này vào production mà không lập ngân sách process.

### 9.2. Cẩn trọng với Netty direct memory accounting

Không phải mọi direct allocation của Netty nhất thiết được cấp phát/tracked y hệt `ByteBuffer.allocateDirect()` trên mọi phiên bản. Một số đường có thể dùng no-cleaner allocations hoặc cơ chế đếm/giới hạn riêng của Netty. Có phiên bản hỗ trợ thuộc tính liên quan như `io.netty.maxDirectMemory`, nhưng **không được mặc định** rằng `-XX:MaxDirectMemorySize` luôn khống chế tuyệt đối tổng memory của Netty, OpenSSL và mọi JNI library.

Quy trình đúng:

1. Xác minh version Netty/JDK, OS, allocator và native transport đang sử dụng.
2. Xác minh effective JVM flags cùng các Netty properties được áp dụng.
3. Quan sát Netty allocator, Java NIO direct pool, NMT và RSS trong cùng workload.
4. Dùng **container/process budget thực tế**, có margin cho native overhead.
5. Test cách hệ thống từ chối/giảm tải khi chạm ngưỡng tài nguyên, không chỉ tăng limit.

### 9.3. Ví dụ lập ngân sách container 1 GiB

Bảng **giả định để lập kế hoạch**, không phải các giới hạn JVM tự áp lên từng vùng:

| Nguồn dự trù | Ví dụ phân bổ |
| --- | ---: |
| Heap max | 384 MiB |
| Direct buffers / allocator backing budget | 256 MiB |
| Metaspace + code cache | 96 MiB |
| Thread stacks + JVM internal threads | 64 MiB |
| Native TLS/JNI/transport + khác | 96 MiB |
| Khoảng dự phòng/OS/cgroup accounting | 128 MiB |
| **Tổng dự trù** | **1.024 MiB (1 GiB)** |

Đây chỉ là cách **phân bổ trước khi đo**, không phải bảo đảm memory.used sẽ đúng từng ô. Thread counts, TLS handshake peaks, mmap, fragmentation, direct allocations ngoài pool và cgroup kernel/file cache có thể làm sai dự tính. Với limit 1 GiB, phải có headroom đủ sau khi đo bằng workload cao điểm.

## 10. Heap OOME, direct allocation error và OOMKilled khác nhau

### 10.1. Ba nhóm triệu chứng

| Hiện tượng | Hệ quả có thể | Đường chẩn đoán |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | Heap không cấp phát thêm object. | Heap dump, GC, queue/POJO allocation. |
| `OutOfMemoryError: Direct buffer memory` | Đường direct buffer của JDK chạm limit hoặc không cấp phát được. | Direct buffer pool, JDK direct limit, RSS. |
| Netty direct allocation error | Allocator/path direct không cấp phát được. | RefCnt, active allocations, Netty limit và pool metrics. |
| Process **OOMKilled**, không có Java exception | Kernel/cgroup kill do memory pressure tổng thể. | cgroup memory.events, runtime/kernel logs. |
| Native malloc failure/JVM fatal error | Native allocations không thành công. | Fatal error logs, native libs, OS limits, NMT. |
| Heap ổn định nhưng RSS vẫn tăng | Direct pool, TLS/JNI, thread stacks, mappings, backlog. | OS maps, NMT, allocator metrics, thread counts. |

**Cùng một dòng chữ “out of memory” không có cùng nguyên nhân.** Tăng `-Xmx` có thể chữa một heap OOME khi còn headroom, nhưng lại làm giảm phần native memory còn có thể dùng trong container cố định.

### 10.2. Những kết luận cần tránh

- Heap used thấp không loại trừ native leak, pool reservation hoặc OOMKilled.
- RSS cao không tự chứng minh Netty ref count leak.
- Direct buffer pool metric thấp không chứng minh native allocation thấp.
- Một GC pause dài không tự chứng minh heap là nguồn gây RSS tăng.
- MaxDirectMemorySize cao không biến một worker queue không giới hạn thành an toàn.

## 11. Quan sát đúng công cụ, đúng hạng mục

### 11.1. Heap/JVM metrics

Trong môi trường có JMX/Micrometer/JFR, có thể theo dõi:

- Heap used/committed/max; allocation rate, GC pauses.
- Metaspace/code cache, thread count và class loading.
- Java NIO direct buffer pools qua `BufferPoolMXBean`.
- Netty allocator used heap/direct cùng counters nếu phiên bản hỗ trợ.
- Process RSS và container memory usage.
- Network in-flight, pending outbound, decoder cumulation và queue depths.

Ví dụ đọc NIO BufferPoolMXBean:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d capacity=%d used=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed()
    );
}
```

Các số trên mô tả **những BufferPoolMXBean được JDK expose**. Một số Netty no-cleaner/native allocations, TLS/OpenSSL hoặc JNI memory **không nhất thiết được đếm đầy đủ**. Không lấy tổng này làm “all native RAM used”.

### 11.2. Netty allocator metrics

```java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocator allocator =
    PooledByteBufAllocator.DEFAULT;
PooledByteBufAllocatorMetric metric = allocator.metric();

long directBytes = metric.usedDirectMemory();
long heapBytes = metric.usedHeapMemory();

System.out.println("Netty direct allocator=" + directBytes);
System.out.println("Netty heap allocator=" + heapBytes);
System.out.println("direct arenas=" + metric.numDirectArenas());
System.out.println("heap arenas=" + metric.numHeapArenas());
```

Đây là API thường gặp trong Netty 4.1.x; phải kiểm tra version thực tế. `usedDirectMemory()` là **metric của allocator**, có thể phản ánh chunks/capacity mà allocator đang quản lý, không phải đúng số payload bytes đang được business handler giữ. Nếu hệ thống tạo nhiều allocator instances, đo riêng một allocator không thể thay thế tổng quan toàn process.

Khi có thêm active allocation/caching metrics, đối chiếu chúng với `refCnt` ở đường code, số connections, request in-flight và pending writes.

### 11.3. Native Memory Tracking của HotSpot

Khi ứng dụng đã bật NMT lúc khởi động (trên JVM hỗ trợ):

```bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

Các lệnh chỉ là **ví dụ điều tra**, không phải bước được bài học thực thi. NMT có overhead và chỉ theo dõi allocations có khả năng được instrument bởi HotSpot/JVM. Nó **không bảo đảm** bao phủ mọi `malloc()` từ các native library/JNI hoặc tất cả vùng direct do cơ chế riêng cấp phát.

### 11.4. Theo dõi trên Linux/container

```bash
# Process resident memory, virtual memory và thread count.
ps -o pid,rss,vsz,nlwp,comm -p <pid>

# Một góc nhìn tổng hợp trang memory của process.
cat /proc/<pid>/smaps_rollup

# Các file ví dụ khi dùng cgroup v2.
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

Quyền truy cập, đường dẫn, đơn vị và accounting khác nhau theo hệ điều hành/cgroup/runtime. RSS là resident pages liên quan process; `memory.current` là cgroup usage có thể bao gồm kernel memory/file cache. Khi process bị OOMKilled, **memory.events và log kernel/container runtime** thường giải thích nguyên nhân rõ hơn một đường graph heap.

### 11.5. Dashboard tối thiểu nên có

| Nhóm | Metric | Câu hỏi cần trả lời |
| --- | --- | --- |
| Heap/GC | used, committed, max, allocation rate, GC pause | Heap có đang thiếu headroom? |
| NIO direct | direct buffer count/capacity/used | JDK đang thấy phần direct nào? |
| Netty allocator | used direct/heap, arenas/cache/active nếu có | Pool tăng vì traffic hay giữ reference? |
| Network | active/idle channels, pending outbound | Slow consumer có làm tăng buffers? |
| Application | in-flight, executor queue, payload sizes | Có copy/retain vô hạn không? |
| JVM native | thread count, NMT categories, metaspace | Native khác direct nằm ở đâu? |
| OS/cgroup | RSS, memory.current, memory.events | Process/container sắp chạm limit? |
| Quality | p50/p95/p99, throughput thành công, timeout | Tài nguyên có đang đổi lấy latency? |

## 12. TCP/UDP/TLS tạo các kiểu memory pressure khác nhau

### 12.1. TCP decoder cumulation: dữ liệu chưa hoàn chỉnh vẫn phải được giữ

TCP là **byte stream**; một lần đọc có thể nhận nửa frame. `ByteToMessageDecoder` có thể giữ cumulation `ByteBuf` cho tới khi frame hoàn chỉnh. Nếu peer khai báo frame dài 1 MiB nhưng chỉ gửi vài byte, decoder có thể tiếp tục giữ input chưa hoàn chỉnh cho kết nối đó.

Với hàng chục nghìn peers gửi chậm, **bộ nhớ được giữ bởi incomplete frames** có thể trở thành vấn đề dù throughput ứng dụng thấp. Cần:

- Maximum frame length và validation trước khi cấp phát lớn.
- Deadline nhận đủ header/body, idle policy.
- Giới hạn bytes in cumulation, active connections và in-flight requests.
- Observability cho malformed/incomplete frames và timeout.

`markReaderIndex()/resetReaderIndex()` đảm bảo tính đúng khi parser chưa đủ bytes, nhưng **không tự đặt timeout hay giảm memory của slow peer**.

### 12.2. UDP packet không phải TCP frame

Netty UDP thường đưa `DatagramPacket` chứa `ByteBuf content()` vào handler. Mỗi datagram giữ ranh giới packet nhưng UDP **không bảo đảm delivery/order**.

`SimpleChannelInboundHandler<DatagramPacket>` mặc định auto-release packet đã được nhận sau callback; tuy nhiên nếu ứng dụng copy mỗi payload vào worker queue không giới hạn, heap có thể tăng vô hạn dù không leak direct packet.

UDP overload thường cần rate limiting, bounded queues, drop policy và protocol feedback; TCP-style backpressure không xuất hiện tự động trên mọi UDP workload.

### 12.3. TLS thêm nhiều lớp buffering

TLS dùng plaintext và ciphertext representations; `SslHandler` có thể cần extra buffers. Nếu chọn OpenSSL provider, có thể có native allocations nằm ngoài Java heap/Netty direct allocator metrics. TLS handshake burst có footprint khác steady-state.

Khi đo, giữ nguyên ciphers, certificate verification, TLS provider, payload, số concurrent handshakes, timeout và connections. Không bỏ TLS validation để “tiết kiệm memory”; hãy điều chỉnh concurrency, queue/connection quotas và capacity planning.

## 13. Backpressure: release inbound đúng vẫn chưa đủ

### 13.1. Khi client đọc chậm

Nếu producer tạo response nhanh hơn client TCP có thể đọc, outbound pending bytes tích tụ. Netty cung cấp `isWritable()` và `channelWritabilityChanged()`; một TCP server có thể cấu hình:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Đây là ngưỡng **tín hiệu backpressure**, không phải giới hạn cứng toàn bộ direct/heap/RSS. Ứng dụng vẫn có thể gọi write tiếp sau khi channel không writable, nên cần bounded queues, giới hạn producer và deadline.

```mermaid
flowchart LR
    A["TCP request"] --> B["Decoder / frame cap"]
    B --> C["Business handler"]
    C --> D["Bounded worker queue"]
    D --> E["Response producer"]
    E --> F["Netty outbound buffer"]
    F --> G["TCP socket / peer"]
    F -. "isWritable=false" .-> H["Pause/reduce producer"]
    H -. "Resume có điều kiện" .-> E
    D -. "Quá tải" .-> I["Reject/timeout/admission control"]
```

### 13.2. Đếm backlog theo tầng

| Backlog | Bộ nhớ giữ ở đâu? | Cơ chế giới hạn |
| --- | --- | --- |
| Incomplete TCP frames | Decoder ByteBuf/cumulation. | Frame size, timeout, connection cap. |
| Business in-flight | Heap metadata, copy/retained payload. | Count/bytes/deadline. |
| Worker executor queue | Java task objects và dữ liệu giữ kèm. | Bounded queue, rejection. |
| Netty outbound pending writes | Heap/direct buffers và outbound entries. | Watermark + throttling. |
| TLS handshakes | Heap/direct/native theo provider. | Concurrent handshake quotas và timeout. |
| Kernel socket buffers | Kernel/cgroup memory. | Socket tuning theo phép đo, connection limits. |

`WriteBufferWaterMark` không giới hạn trực tiếp map request đang chờ, cũng như queue bounded ở business executor không khống chế direct memory nếu một response đơn lẻ quá lớn.

### 13.3. Không block EventLoop để “đợi memory rảnh”

`Thread.sleep()`, `Future.get()`, `ChannelFuture.sync()` trong handler có thể chặn EventLoop dùng chung cho nhiều Channel, làm I/O/timeout đến trễ và backlog xấu hơn. Hãy dùng listener/event, bounded offload, hoặc scheduling nhẹ; **không busy-wait** tới khi `isWritable()==true`.

## 14. Ước lượng capacity từ số request và memory mỗi request

### 14.1. Công thức tư duy không phải hard limit

Một mô hình khái quát:

\[
M_{\text{process}} \approx M_{\text{heap}} +
M_{\text{direct backing}} +
M_{\text{JVM native khác}} +
M_{\text{thread stacks}} +
M_{\text{TLS/JNI}} +
M_{\text{mappings và overhead}}
\]

Đây là danh sách **nguồn tiêu thụ độc lập về khái niệm**, không phải lời mời cộng các metric đang chồng lấp (ví dụ native tracking đã chứa một phần direct buffers).

Một ước lượng retained payload:

\[
M_{\text{payload in-flight}} \approx
N_{\text{in-flight}} \times
B_{\text{giữ trung bình/request}}
\]

Ví dụ 20.000 requests cùng giữ heap snapshot 8 KiB thì có khoảng **156 MiB** payload, chưa kể object metadata, queue, pooling, TLS và OS overhead. Nếu đồng thời giữ direct buffer gốc, bộ nhớ ở hai vùng có thể cùng tăng.

### 14.2. Little's Law và phản ứng dây chuyền của latency

Trong trạng thái tương đối ổn định:

\[
L \approx \lambda W
\]

- \(L\): số request trung bình trong hệ thống.
- \(\lambda\): arrival/completion rate theo mô hình ổn định, requests/giây.
- \(W\): thời gian trung bình request ở trong hệ thống, giây.

Nếu khoảng 8.000 requests/s với latency trung bình 0,25 s, có thể có khoảng 2.000 requests in-flight. Khi downstream chậm lên 2,5 s mà offered load không giảm, số request giữ buffer có thể tăng rất mạnh.

**Không dùng Little's Law để bảo đảm memory an toàn khi hệ thống đã quá tải và queue không ổn định**. Phải có admission control/in-flight cap trước khi memory vượt ngân sách.

### 14.3. Memory mỗi Channel là một phân phối, không phải hằng số

Một TCP connection idle không nhất thiết giữ full-size buffer; nhưng Channel, pipeline handler, session/TLS state, timer, socket resources và một phần cache vẫn tồn tại. Khi connection active hoặc client đọc chậm, memory có thể tăng mạnh.

Hãy đo riêng:

1. 50.000 connections idle với ít traffic.
2. Một tập connections active xử lý payload lớn.
3. TLS handshake burst.
4. Slow-reader/slow-sender workload.
5. Recovery sau traffic peak khi pooled allocator giữ vùng reuse.

Nhân memory của một idle connection với số connections **không đủ** để ước lượng footprint ở peak throughput.

## 15. Quy trình điều tra: RSS tăng nhưng heap vẫn ổn định

### 15.1. Thứ tự kiểm tra có hệ thống

1. **Xác nhận triệu chứng:** RSS/cgroup tăng, Java heap used/committed ra sao? JVM ném OOME hay OS OOMKilled?
2. **So baseline:** khi nào bắt đầu? Thay đổi JDK, Netty, TLS, transport, số connections, queue hoặc payload?
3. **Đo Netty allocator:** used direct/heap, arenas/cache, active nếu có; so nhiều chu kỳ tải.
4. **Đo JVM NIO direct:** `BufferPoolMXBean` và JDK direct memory config.
5. **Đo native còn lại:** NMT, thread count, metaspace, TLS/JNI và OS mappings.
6. **Đo backlog:** decoder cumulation, pending outbound bytes, in-flight requests, business queue.
7. **Rà soát ownership:** `retain()`/`release()`, failed writes, timeout, cancellation và channel close.
8. **Phân biệt pool retention với leak:** sau drain, active buffers có về không? Pool có reuse tốt không?
9. **Thay đổi nhỏ, có kiểm soát:** frame cap, queue bounds, direct limit, số threads, connection limits.
10. **Đo lại:** success throughput, p99, heap/direct/native/RSS, timeout/error và memory margin.

### 15.2. Bảng triệu chứng thường gặp

| Tín hiệu | Nghi vấn đầu tiên | Cách kiểm chứng |
| --- | --- | --- |
| Heap used tăng cùng RSS | Java objects/queue backlog hoặc heap leak. | Heap dump, allocation profiler, GC logs. |
| Heap ổn, direct allocator tăng theo active buffers | Retained ByteBuf, pending writes, connection growth. | Lifecycle refCt, in-flight, outbound queue. |
| Direct metric cao sau peak, active allocations thấp | Pool retention/reuse. | Thử vài chu kỳ peak/drain, xem plateau. |
| NIO direct metric thấp nhưng RSS cao | Native paths ngoài JVM direct MXBean. | NMT, TLS/JNI, OS mappings, Netty allocator. |
| NMT không giải thích hết RSS | Untracked native malloc/file maps/shared pages. | OS/cgroup accounting, library profiling. |
| RSS nhảy khi TLS handshake burst | Concurrent native TLS allocations. | Provider/concurrency/memory peaks. |
| OOMKilled không có Java OOME | cgroup memory usage chạm limit. | memory.events, OS logs. |
| Direct OOME khi client đọc chậm | Producer không điều tiết, pending outbound tăng. | isWritable, watermarks, queue. |
| Thread count tăng mạnh | Thread stacks/native overhead. | Thread dumps/executor configuration. |

### 15.3. Tình huống điều tra

Một server có heap used ~250 MiB, Netty pooled direct tăng từ 96 lên 300 MiB và RSS tăng từ 550 lên 850 MiB; số connections từ 5.000 lên 25.000, trong khi nhiều client đọc response chậm.

**Không kết luận ngay “Netty bị leak 204 MiB”.** Pool có thể cần thêm chunks để phục vụ tải; pending outbound cũng có thể giữ nhiều buffer đúng ownership nhưng quá lâu. Trước tiên hãy kiểm tra active allocations, request/backpressure metrics và thời gian drain. Nếu active allocation giảm mà pool ở plateau và tái sử dụng tốt, nghiêng về retention hợp lệ. Nếu active references vẫn tăng dù không còn request, cần tìm đường thiếu release.

## 16. Kiểm thử bằng EmbeddedChannel và bộ cấp phát

`EmbeddedChannel` giúp kiểm tra **lifetime và kiểu backing storage**, không đo được native RSS/kernels hay hiệu năng TCP thật. Các ví dụ sau dùng Netty 4.1.x và JUnit 5; mỗi class test độc lập.

### 16.1. Test 1 — cấp phát heap và direct

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class HeapDirectAllocationTest {
    @Test
    void allocatorCreatesHeapAndDirectData() {
        ByteBuf heap = PooledByteBufAllocator.DEFAULT.heapBuffer(128);
        ByteBuf direct = PooledByteBufAllocator.DEFAULT.directBuffer(128);
        try {
            assertFalse(heap.isDirect());
            assertTrue(direct.isDirect());
            assertEquals(1, heap.refCnt());
            assertEquals(1, direct.refCnt());

            heap.writeInt(123);
            direct.writeInt(123);
            assertEquals(heap.getInt(0), direct.getInt(0));
        } finally {
            heap.release();
            direct.release();
        }
    }
}
```

Test này không chứng minh `release()` làm RSS giảm: pooled allocator có thể giữ backing chunks.

### 16.2. Test 2 — retainedDuplicate giữ direct data sống

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RetainedDirectBufferTest {
    @Test
    void viewSurvivesOriginalRelease() {
        ByteBuf original = Unpooled.directBuffer(16);
        original.writeBytes(new byte[] {10, 20, 30});
        ByteBuf view = original.retainedDuplicate();

        try {
            assertEquals(2, original.refCnt());
            original.release();

            assertEquals(1, view.refCnt());
            assertEquals(20, view.getUnsignedByte(1));
        } finally {
            view.release();
        }
        assertEquals(0, original.refCnt());
    }
}
```

`retainedDuplicate()` giữ lifetime nhưng **không copy payload** và không tự biến memory chung thành thread-safe.

### 16.3. Test 3 — auto-release direct input

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DirectAutoReleaseTest {
    @Test
    void inboundDirectBufferIsReleased() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertTrue(msg.isDirect());
                    assertEquals(3, msg.readableBytes());
                }
            }
        );

        ByteBuf input = Unpooled.directBuffer(3);
        input.writeBytes(new byte[] {1, 2, 3});
        try {
            ch.writeInbound(input);
            assertEquals(0, input.refCnt());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Với `SimpleChannelInboundHandler<ByteBuf>` mặc định, lớp cơ sở release input đã được nhận sau callback; test không được release cùng input lần nữa.

### 16.4. Test 4 — outbound nhận một reference riêng

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DirectOutboundOwnershipTest {
    @Test
    void retainedEchoLivesUntilOutboundRelease() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.writeAndFlush(msg.retain());
                }
            }
        );

        ByteBuf input = Unpooled.directBuffer(4);
        input.writeBytes(new byte[] {5, 6, 7, 8});

        try {
            ch.writeInbound(input);
            ByteBuf outbound = ch.readOutbound();
            assertNotNull(outbound);
            try {
                assertTrue(outbound.isDirect());
                assertEquals(1, outbound.refCnt());
                assertEquals(7, outbound.getUnsignedByte(2));
            } finally {
                outbound.release();
            }
            assertEquals(0, input.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

`EmbeddedChannel` lưu outbound `ByteBuf` trong queue nội bộ, nên test phải release object đã `readOutbound()`. Không dùng test này để suy TCP kernel đã nhận byte.

### 16.5. Test 5 — copy tạo dữ liệu độc lập

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DirectCopyTest {
    @Test
    void copyingPayloadSeparatesDataMutation() {
        ByteBuf original = Unpooled.directBuffer(4);
        original.writeBytes(new byte[] {1, 2, 3, 4});
        ByteBuf copy = original.copy();

        try {
            original.setByte(0, 99);
            assertEquals(99, original.getUnsignedByte(0));
            assertEquals(1, copy.getUnsignedByte(0));
        } finally {
            original.release();
            copy.release();
        }
    }
}
```

Một `copy()` có vùng dữ liệu độc lập nhưng heap/direct type cụ thể của bản copy tùy allocator/implementation; không mặc định copy luôn đưa bytes về heap.

### 16.6. Integration/load tests bổ sung

Các bài kiểm tra cần làm thêm ngoài `EmbeddedChannel`:

1. TCP workload pooled direct vs pooled heap cùng payload/transport.
2. 20.000+ idle connections so với một tập connection active.
3. Slow-reading client làm outbound pending bytes tăng.
4. TLS handshake burst; so native providers khi có thể.
5. Leak detector trong test cô lập với một buffer bị giữ cố ý, rồi sửa release.
6. Nhiều chu kỳ tăng tải/drain: kiểm tra active allocations, pool reuse và RSS.
7. Container staging limit sát cấu hình thực tế, quan sát OOMKilled.
8. NIO và native transports với cùng thread count, TLS, allocator và options.

Không chạy thí nghiệm tạo leak cố ý trong production. Benchmark phải kiểm soát offered load, p95/p99, success rate và native metrics, không chỉ đo throughput trong vài giây.

## 17. Anti-pattern trong memory allocation

| Anti-pattern | Tại sao sai? | Hướng sửa |
| --- | --- | --- |
| “Heap còn 50%, không thể OOM” | Bỏ qua direct/native/cgroup. | Đo toàn process/container. |
| Tăng `-Xmx` tới sát limit | Native headroom không đủ. | Lập ngân sách và dự phòng. |
| Tăng direct limit để chữa leak | Leak/backlog vẫn còn, RSS có thể cao hơn. | Sửa ownership, đặt quotas. |
| Coi RSS không giảm ngay là leak | Pool giữ chunks để reuse. | Đo active refs vs pool reserved. |
| Coi Netty allocator metric là toàn native | Bỏ sót TLS/JNI/stacks/mmap. | NMT/OS + provider metrics. |
| Coi BufferPoolMXBean là tổng direct Netty | Có những allocation paths khác. | Đối chiếu Netty allocator/RSS. |
| Gọi `System.gc()` thay cho `release()` | Không bảo đảm refCnt/native cleanup đúng. | Ownership rõ ràng. |
| Dùng `buf.array()` với direct | Có thể không expose array. | Copy qua `getBytes()` khi cần. |
| Giữ NIO view sau release ByteBuf | Backing memory có thể bị pool dùng lại. | Giữ parent reference hoặc copy. |
| Auto-release rồi offload raw ByteBuf | Use-after-release. | Copy hoặc retain với finally release. |
| Vừa writeAndFlush vừa release cùng reference | Double-release/use-after-free. | Transfer ownership rõ. |
| Worker queue không giới hạn | Tích tụ copy/retained payload. | Bounded executor + deadline. |
| TCP decoder không giới hạn frame | Slow client giữ cumulation lớn. | Frame cap, timeout. |
| Cứ write dù `isWritable()==false` | Pending direct memory tăng. | Throttling và admission control. |
| Native/TLS tuning không đo peak handshake | Bỏ sót memory bursts. | Test peak concurrency. |

## 18. Thực hành và câu hỏi tự kiểm tra

### 18.1. Bài thực hành A — phân loại tài nguyên một request

Thiết kế một TCP+TLS server nhận length-prefixed JSON, decode POJO, gọi DB, tạo response. Ghi rõ cho từng bước: vùng heap/direct/native/kernel nào đang giữ dữ liệu, ai sở hữu buffer, khi nào release, metrics nào quan sát được. Phân biệt TLS plaintext/ciphertext, decoder cumulation, Java object, worker task và outbound buffer.

### 18.2. Bài thực hành B — pool retention

Trong test có giới hạn, cấp phát nhiều `PooledByteBufAllocator.DEFAULT.directBuffer(8192)`, release hết, quan sát `usedDirectMemory()` và RSS trước/during/after. Lặp lại để xem pool reuse. Giải thích vì sao RSS không nhất thiết trở về baseline và dấu hiệu nào mới gợi ý leak.

### 18.3. Bài thực hành C — ngân sách container

Cho container 1 GiB, heap max 384 MiB, 10.000 TCP channels, TLS handshake burst và 200 MiB pending outbound. Đề xuất connection caps, frame limits, bounded worker queue, timeout và native headroom. Dùng staging đo memory.current, RSS, heap/direct, p99 và error rate rồi điều chỉnh ngân sách.

### 18.4. Bài thực hành D — reference counting

Tạo `EmbeddedChannel` kiểm tra: direct input được auto-release; retained outbound buffer được consumer release; retainedDuplicate giữ lifetime; copy dữ liệu độc lập. Thử thêm executor rejection và timeout để chứng minh cleanup đúng một lần.

### 18.5. Bài thực hành E — RSS cao, heap ổn định

Số liệu: heap used 220 MiB, Netty pooled direct 250 MiB, RSS 900 MiB, NMT tracked native 300 MiB, BufferPoolMXBean direct 20 MiB. Giải thích vì sao **không thể cộng đơn giản** các giá trị này và nêu kế hoạch điều tra missing native memory, shared pages, TLS/JNI, pool retention và in-flight buffers.

### 18.6. Câu hỏi tự kiểm tra

1. Direct memory có phải nhóm hoàn toàn tách khỏi native memory không?
2. Vì sao `-Xmx` không khống chế process RSS?
3. Heap ByteBuf và direct ByteBuf khác nhau ở đâu?
4. Pooled và direct có phải cùng một thuộc tính không?
5. Release direct pooled ByteBuf có bắt buộc làm RSS giảm ngay không?
6. Phân biệt active allocation, pool reservation, fragmentation và reference leak thế nào?
7. `MaxDirectMemorySize` có chặn mọi OpenSSL/JNI malloc không?
8. Vì sao NIO BufferPoolMXBean có thể không đếm đủ Netty memory?
9. NMT có bảo đảm theo dõi mọi malloc của native library không?
10. RSS và cgroup memory.current có cùng định nghĩa không?
11. Vì sao tăng `-Xmx` có thể gây OOMKilled trong container?
12. `ByteBuf.isDirect()` và `ByteBuf.refCnt()` trả lời câu hỏi khác nhau thế nào?
13. Tại sao `nioBuffer()` không cấp reference Netty riêng cho view?
14. `copy()` và `retainedDuplicate()` khác nhau thế nào về backing bytes?
15. Khi SimpleChannelInboundHandler echo input ByteBuf, cần retain ở đâu?
16. Client TCP đọc chậm có thể khiến direct memory tăng như thế nào?
17. Vì sao UDP auto-release packet vẫn có thể heap OOM nếu queue unbounded?
18. TLS/OpenSSL và Epoll/KQueue ảnh hưởng footprint ngoài heap ra sao?
19. Vì sao cần đo connections, in-flight, pending bytes và allocator memory cùng nhau?
20. EmbeddedChannel kiểm chứng được gì và không kiểm chứng được gì về native RSS?
21. Process bị OOMKilled không có Java exception thì tìm bằng chứng ở đâu?
22. Khi benchmark heap và direct, những biến nào phải giữ cố định?

**Kết luận:** Heap memory, direct memory và native memory là **những góc nhìn liên quan đến cùng JVM/Netty process**; direct thường thuộc native/off-heap. Heap chứa Java objects do GC quản lý, direct chứa nhiều payload I/O ngoài heap, còn native footprint bao gồm cả thread stacks, metaspace, JIT, TLS/JNI, native transport và những thành phần khác. Muốn hệ thống bền vững, hãy **quản lý refCnt đúng, hiểu pooled allocator giữ memory để reuse, giới hạn backlog, đo heap/direct/RSS/cgroup theo đúng ý nghĩa và chừa native headroom**. Không chỉ nhìn heap dashboard hoặc tăng một memory limit mà kết luận đã giải quyết vấn đề.
