# Pool, arena, chunk và bộ nhớ đệm theo luồng

> **Chương:** Cấp phát bộ nhớ  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu EventLoop, Channel, pipeline handler, codec, TCP/UDP; thực hành quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop.

Một ứng dụng Netty có thể đồng thời phục vụ hàng chục nghìn kết nối. Mỗi kết nối liên tục đọc frame, giải mã, tạo response và giải phóng buffer. Nếu mọi lần nhận vài trăm byte đều cấp phát một vùng nhớ mới rồi trả ngay về hệ điều hành hoặc JVM, chi phí cấp phát/thu hồi, áp lực GC và phân mảnh bộ nhớ có thể trở thành nút thắt.

`PooledByteBufAllocator` giải quyết một phần vấn đề bằng cách **tái sử dụng vùng nhớ**. Để làm được điều đó, Netty tổ chức các vùng heap/direct memory thành **arena**, **chunk**, **page**, đôi khi có **subpage**, và sử dụng **cache theo luồng** cho một số kích thước cấp phát. Kiến trúc này giúp giảm chi phí nhiều phép cấp phát nhỏ, nhưng cũng khiến một câu hỏi vận hành khó hơn: **vì sao mọi `ByteBuf` đã `release()` mà tiến trình vẫn giữ nhiều direct memory?**

Điều cốt lõi là phải phân biệt: **buffer đang được ứng dụng sở hữu**, **bộ nhớ rảnh nhưng còn giữ trong pool/cache để tái sử dụng**, **fragmentation**, và **rò rỉ thật sự do quên release**. Bài viết tập trung vào những mô hình đó, các API người dùng nên biết, và cách kiểm tra bằng thử nghiệm thực tế. Những con số mặc định cụ thể như page size, số arena hay cache size có thể thay đổi theo phiên bản/configuration; **không coi chúng là hằng số bất biến của Netty**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `ByteBufAllocator`, `PooledByteBufAllocator` và `UnpooledByteBufAllocator`.
2. Phân biệt bộ nhớ **heap** và **direct**, cùng cách chọn `heapBuffer()`, `directBuffer()`, `ioBuffer()` và `buffer()`.
3. Mô tả mối quan hệ **allocator → arena → chunk → page/subpage → ByteBuf view**.
4. Giải thích tác dụng của **size classes**, các vùng cấp phát nhỏ, thông thường và lớn hơn khả năng pool.
5. Hiểu **thread-local cache** giảm contention như thế nào, vì sao cache không đồng nghĩa “mỗi Channel một arena”, và tại sao memory không giảm ngay sau `release()`.
6. Áp dụng allocator với `Bootstrap`, `ServerBootstrap`, pipeline, `ByteBuf` reference counting và offload worker.
7. Đọc allocator metrics, nhận biết memory giữ cho pool so với memory đang được ứng dụng sử dụng.
8. Viết thử nghiệm `EmbeddedChannel` và benchmark có kiểm soát, tránh kết luận sai từ một phép đo đơn lẻ.

## 2. Bức tranh tổng thể: allocator cấp phát gì?

Trong Netty, ứng dụng thường **không gọi `new ByteBuf(...)`**. Thay vào đó, lấy buffer từ `ByteBufAllocator`:

~~~java
ByteBufAllocator alloc = ctx.alloc(); // Trong ChannelHandler.

ByteBuf buffer = alloc.buffer(1024);
try {
    // Ghi/đọc dữ liệu khi còn sở hữu buffer.
    buffer.writeInt(42);
} finally {
    buffer.release();
}
~~~

`ctx.alloc()` lấy allocator của Channel hiện tại; `Channel.alloc()` có ý nghĩa tương tự. Allocator có thể pooled hoặc unpooled tùy cấu hình runtime/Channel. **Allocator là một công cụ quản lý vùng nhớ**, còn `ByteBuf` là đối tượng biểu diễn vùng dữ liệu cụ thể và có hợp đồng `refCnt()/retain()/release()`.

~~~mermaid
flowchart TB
    A["Netty application<br/>ChannelHandler / codec"]
    B["ByteBufAllocator"]
    P["PooledByteBufAllocator"]
    U["UnpooledByteBufAllocator"]
    H["Heap arenas"]
    D["Direct arenas"]
    C["Chunks / pages / subpages"]
    T["Thread-local memory cache"]
    BUF["ByteBuf được trả về"]
    A --> B
    B --> P
    B --> U
    P --> H
    P --> D
    H --> C
    D --> C
    P <--> T
    C --> BUF
    T --> BUF
    U --> BUF
    BUF -->|release| P
~~~

Sơ đồ là **mô hình khái niệm**: thực tế cache có liên hệ với arena và các memory region được tái sử dụng. Không phải mọi request đều đi qua tất cả các nút. Một cấp phát có thể hit cache, cần cấp phát từ chunk, hoặc phải cấp phát vùng riêng nếu kích thước không thể sử dụng pool.

### Pooled và unpooled khác nhau thế nào?

| Tiêu chí | `PooledByteBufAllocator` | `UnpooledByteBufAllocator` |
| --- | --- | --- |
| Mục tiêu | Tái sử dụng các vùng nhớ giữa nhiều vòng đời buffer. | Cấp phát không qua cơ chế arena/chunk pool của pooled allocator. |
| Hiệu quả khi cấp phát/giải phóng nhiều buffer | Thường giảm chi phí và áp lực cấp phát; phụ thuộc workload. | Đơn giản hơn nhưng có thể tốn chi phí cấp phát lớn hơn. |
| Bộ nhớ giữ lại sau `release()` | **Có thể vẫn lớn**, vì chunk/cache được giữ để tái sử dụng. | Thường ít giữ lại cho Netty pool, nhưng JVM/OS cũng không nhất thiết hoàn trả tức thì. |
| Khả năng quan sát | Có metric về arena, cache và bộ nhớ pool. | Ít cấu trúc pool để điều tra. |
| Có cần `release()`? | **Có**. | **Có** đối với message reference-counted. |
| Khi phù hợp | Dịch vụ I/O lâu dài, nhiều buffer lặp lại. | Benchmark đối chứng, thử nghiệm cụ thể hoặc workload cần kiểm soát sự giữ lại của pool. |

**Không có nghĩa “unpooled không bao giờ dùng direct memory”.** Hai allocator đều có thể trả heap hoặc direct buffer. “Pooled/unpooled” mô tả **tái sử dụng bộ nhớ**, còn “heap/direct” mô tả **vị trí lưu bytes**.

## 3. Heap và direct: hai miền cấp phát độc lập

`heapBuffer()` lưu bytes trong JVM heap hoặc cơ chế heap tương ứng; `directBuffer()` ưu tiên vùng direct/off-heap phù hợp với transport và triển khai hiện tại.

| Thuộc tính | Heap ByteBuf | Direct ByteBuf |
| --- | --- | --- |
| Dữ liệu nằm chủ yếu ở đâu? | Vùng JVM heap, được GC quản lý ở mức object/array. | Vùng direct/native memory ngoài Java heap. |
| `isDirect()` | Thường `false`. | Thường `true`. |
| `hasArray()` | Có thể `true`; không phải mọi heap ByteBuf đều bảo đảm expose array. | Thường `false`; không được giả định có `array()`. |
| I/O với Java NIO/native | Một số đường I/O phải copy hoặc tạo view tùy transport. | Có thể giảm copy trong một số đường network I/O, nhưng **không mặc nhiên zero-copy**. |
| Chẩn đoán memory | Heap dump/GC metrics hữu ích. | Theo dõi direct/native memory, Netty metrics và giới hạn tiến trình. |
| Leak/reference counting | Vẫn phải release theo hợp đồng Netty. | Đặc biệt quan trọng vì có thể tích lũy native memory ngoài heap. |

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;

public final class HeapAndDirectDemo {
    public static void main(String[] args) {
        ByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
        ByteBuf heap = allocator.heapBuffer(256);
        ByteBuf direct = allocator.directBuffer(256);
        try {
            heap.writeByte(10);
            direct.writeByte(20);
            System.out.println("heap.isDirect = " + heap.isDirect());
            System.out.println("direct.isDirect = " + direct.isDirect());
            System.out.println("heap.capacity = " + heap.capacity());
            System.out.println("direct.capacity = " + direct.capacity());
        } finally {
            heap.release();
            direct.release();
        }
    }
}
~~~

Trong pipeline thật, dùng `ctx.alloc()` thay vì hard-code allocator singleton khi muốn tôn trọng cấu hình của Channel. Nếu chỉ cần cấp phát một `ByteBuf` phục vụ I/O, `ioBuffer()` có thể chọn loại buffer tối ưu cho mục đích I/O theo allocator/transport; đừng giả định mọi môi trường đều cho cùng kết quả.

### Các kích thước cần phân biệt

- **`readableBytes()`:** số byte đã ghi và sẵn sàng đọc.
- **`writableBytes()`:** khoảng còn có thể ghi trong capacity hiện tại.
- **`capacity()`:** dung lượng logic hiện tại của ByteBuf.
- **`maxCapacity()`:** giới hạn tăng trưởng logic của buffer.
- **Kích thước được pool cấp thực tế:** có thể **lớn hơn capacity yêu cầu** vì allocator làm tròn theo size class và quản lý chung cả chunk.

Do đó `readableBytes()==100` không có nghĩa allocator đang chiếm đúng 100 byte physical memory. Một buffer 100 byte có thể dùng một vùng được chuẩn hóa lớn hơn, trong khi chunk chứa cả những vùng rảnh khác.

## 4. Arena: miền quản lý nhiều chunk

`PoolArena` là thành phần quản lý vùng cấp phát trong pooled allocator. Mỗi arena thuộc miền **heap** hoặc **direct**, theo dõi các chunk, subpage và vùng rảnh để phân phối cho yêu cầu allocation.

~~~mermaid
flowchart TB
    ALL["PooledByteBufAllocator"]
    ALL --> HA["Heap arenas<br/>arena H1 ... Hn"]
    ALL --> DA["Direct arenas<br/>arena D1 ... Dm"]
    DA --> D1["Arena D1"]
    D1 --> C1["Chunk A"]
    D1 --> C2["Chunk B"]
    D1 --> C3["Chunk C"]
    C1 --> P1["Page / subpage / allocated runs"]
    C2 --> P2["Page / allocated runs"]
    C3 --> P3["Free regions"]
~~~

**Tại sao cần nhiều arena?** Nếu tất cả EventLoop đều tranh một khóa cấp phát duy nhất, allocator có thể trở thành điểm nóng. Nhiều arena giúp phân tán công việc, tạo miền quản lý vùng nhớ độc lập và hạn chế contention.

Nhưng đừng nhầm:

- **Một arena không đồng nghĩa một Channel.** Một arena có thể phục vụ rất nhiều Channel.
- **Một arena không bắt buộc bằng một EventLoop.** Ánh xạ thread–arena phụ thuộc chính sách allocator và runtime.
- **Số arena càng nhiều không phải càng nhanh**: nhiều arena có thể tăng memory footprint và làm rải rác free space giữa các arena, ảnh hưởng khả năng tái sử dụng.
- Heap arenas và direct arenas là hai tập khác nhau; giảm số direct arena không tự thay đổi số heap arena.

Thread-local cache thường gắn một thread với lựa chọn arena phù hợp; điều này giúp các lần cấp phát từ cùng thread có cơ hội dùng lại vùng nhớ và giảm tranh chấp. **Không dùng con số arena để suy ra số kết nối tối đa**: capacity thực tế còn phụ thuộc EventLoop, CPU, network, giới hạn file descriptor, số message pending và ngân sách memory.

## 5. Chunk và page: bộ nhớ được chia và tái sử dụng

Một `PoolChunk` là vùng nhớ lớn do arena quản lý, thường được chia thành những đơn vị nhỏ hơn. Mô hình truyền thống dùng **page** làm đơn vị cơ sở; allocator còn quản lý các run liên tiếp nhiều page và **subpage** cho những allocation nhỏ hơn page.

~~~text
Arena direct D1
  |
  +-- Chunk A (một vùng nhớ đủ lớn)
  |     +-- Page 0    → chia thành các phần nhỏ (subpage)
  |     +-- Page 1    → cấp phát cả page
  |     +-- Page 2-3  → run gồm nhiều page
  |     +-- Page 4-7  → free, có thể tái sử dụng
  |
  +-- Chunk B
        +-- các page/run khác
~~~

Trong các phiên bản có tham số `pageSize` và `maxOrder`, kích thước chunk cơ sở thường liên quan công thức:

\[
\text{chunkSize} = \text{pageSize} \times 2^{\text{maxOrder}}
\]

Ví dụ **giả định để minh họa**, với page 8 KiB và maxOrder 9 thì chunk khoảng 4 MiB. **Đây không phải cam kết về cấu hình mặc định** của bản Netty đang chạy; phiên bản, constructor, JVM properties và giới hạn alignment có thể thay đổi thông số thực tế.

| Khái niệm | Chức năng | Lưu ý |
| --- | --- | --- |
| **Chunk** | Một khối backing memory lớn được pool quản lý. | Một chunk có thể chứa nhiều allocation của các Channel khác nhau. |
| **Page** | Đơn vị cấp phát cơ sở trong chunk. | Không đồng nghĩa một Page là một ByteBuf. |
| **Run** | Nhiều page liên tiếp được cấp phát chung cho allocation có kích thước phù hợp. | Giúp tránh tạo các vùng nhỏ rời rạc. |
| **Subpage** | Chia page thành nhiều phần nhỏ cho các request nhỏ. | Cần metadata để theo dõi slot đã dùng/chưa dùng. |
| **Chunk utilization** | Mức sử dụng của chunk để quản lý vùng còn trống. | Free space phân tán không luôn ghép được thành run liên tiếp đủ lớn. |

### Vì sao fragmentation xuất hiện dù không leak?

Giả sử chunk còn nhiều slot nhỏ rảnh nhưng ứng dụng cần một run lớn liên tục. Tổng free bytes có thể đủ nhưng không đúng **kiểu/kích thước vùng cần cấp**. Arena có thể phải dùng chunk khác hoặc cấp phát thêm chunk. Cơ chế pool giúp tái sử dụng, nhưng không tự động “nén” mọi ByteBuf còn sống sang vùng khác như một garbage collector có thể di chuyển object.

Khi `ByteBuf.release()` trả về 0, vùng được trả cho cơ chế quản lý pool; pool **có thể giữ lại cả backing chunk** để các allocation sau dùng lại. Quan sát RSS không giảm ngay sau mỗi release là hiện tượng có thể bình thường.

## 6. Size classes: nhỏ, thông thường và vùng quá lớn

Allocator không cần tạo một allocation physical có kích thước chính xác cho mọi giá trị từ 1 byte đến hàng MiB. Nó phân loại và **chuẩn hóa (normalize)** kích thước để tái sử dụng slot/region trong các size class phù hợp.

| Loại request theo khái niệm | Cách pool có thể xử lý | Tác động |
| --- | --- | --- |
| **Nhỏ hơn page** | Subpage chia một page thành nhiều slot, quản lý bitmap/metadata. | Phù hợp frame/header nhỏ; cần cân bằng internal fragmentation và tốc độ cấp phát. |
| **Vừa và lớn nhưng vẫn trong giới hạn chunk** | Dùng run gồm một hoặc nhiều page, hoặc region chuẩn hóa. | Dung lượng cấp thực có thể lớn hơn số byte yêu cầu. |
| **Rất lớn, vượt khả năng pooling của chunk** | Có thể cấp một vùng riêng, không qua chunk pool thông thường. | Không nên cho rằng mọi buffer đều hit thread cache hoặc được pool reuse. |

Tài liệu ở các thời kỳ khác nhau có thể gọi size class là *tiny, small, normal, huge* hoặc tổ chức chúng khác. **Đừng áp nguyên một bảng size class của Netty 4.0/4.1 lên Netty 4.2 mà không kiểm tra đúng API/implementation của phiên bản**. Với ứng dụng, các bất biến cần nhớ là: **làm tròn kích thước**, **cache chỉ bao phủ một tập size class** và **vùng rất lớn có thể đi đường khác**.

### Sizing bất hợp lý làm tăng bộ nhớ giữ lại

Một handler chỉ cần 300 byte nhưng luôn gọi `alloc.directBuffer(16 * 1024 * 1024)` sẽ tạo áp lực memory rất khác so với buffer vừa phải và được giới hạn. Ngược lại, cấp phát quá nhỏ rồi phải tăng `capacity()` liên tục có thể làm tăng realloc/copy. Hãy ước lượng frame size, sử dụng `maxFrameLength` phù hợp và đo phân phối kích thước message.

**Một `ByteBuf` có thể tăng capacity** nếu vượt dung lượng hiện tại và chưa chạm max capacity; pooled buffer không bảo đảm mọi lần tăng dung lượng đều là thao tác không copy. Tránh mặc định “pool = zero-copy”.

## 7. Thread-local cache: tái sử dụng gần nơi cấp phát

Nếu mỗi request cấp phát/giải phóng một frame nhỏ đều cần thao tác lên cấu trúc quản lý chung của arena, nhiều EventLoop có thể cạnh tranh. `PoolThreadCache` giảm chi phí cho một số size class bằng cách **giữ lại các vùng vừa được trả để tái sử dụng** theo ngữ cảnh thread.

~~~mermaid
flowchart LR
    EL1["EventLoop thread A"] --> TC1["Thread cache A"]
    EL2["EventLoop thread B"] --> TC2["Thread cache B"]
    WORK["Worker thread C"] --> TC3["Thread cache C (nếu bật)"]
    TC1 <--> ARENA["PoolArena<br/>heap hoặc direct"]
    TC2 <--> ARENA
    TC3 <--> ARENA
    ARENA <--> CHUNKS["PoolChunks"]
    TC1 --> BUFA["ByteBuf allocations A"]
    TC2 --> BUFB["ByteBuf allocations B"]
~~~

Thread cache là **cấu trúc tối ưu**, không phải nơi ứng dụng được phép giữ `ByteBuf` sau `release()`. Khi buffer được trả lại cache, đối với ứng dụng **reference đã hết lifetime**, dù vùng nhớ vật lý vẫn được pool giữ.

### Những điều kiện quan trọng

- Cache thường áp dụng cho **một số size class có giới hạn**, không có nghĩa mọi allocation lớn đều được cache.
- Việc một thread có cache và dung lượng cache cụ thể phụ thuộc **phiên bản, loại thread, cấu hình allocator và chính sách cache**.
- Netty có các thread được tối ưu cho `FastThreadLocal` trong nhiều triển khai I/O; không nên giả định mọi Java thread đều có cùng cache hoặc cùng kích thước cache.
- **Thread cache không bằng arena**: nhiều thread/cache có thể liên kết với cùng arena. Một arena chứa nhiều chunk.
- Thread sống lâu có thể giữ khả năng tái sử dụng vùng nhớ lâu; thread ngắn hạn hoặc nhiều thread phát sinh có thể làm footprint/cache churn tăng nếu cấu hình không phù hợp.
- Release buffer ở một thread **khác** thread cấp phát không mặc nhiên là lỗi; Netty thiết kế cơ chế pooled buffer cho môi trường concurrent. Tuy nhiên, luồng ownership của ứng dụng vẫn cần đúng, và hiệu quả cache có thể khác tùy đường release.

### Câu hỏi thường gặp: “Đã release mà sao direct memory vẫn cao?”

Hãy xét ba lớp:

1. `ByteBuf.refCnt()==0`: **application reference** đó đã được trả và không được truy cập tiếp.
2. Thread cache hoặc arena có thể còn giữ **physical region** để cấp cho lần sau. Đây là **retained capacity**, không nhất thiết là leak.
3. JVM/runtime và OS có thể không trả RSS/direct mapping về ngay khi allocator giải phóng vùng nhớ lớn.

Vì vậy, **không** dùng duy nhất `usedDirectMemory()` hoặc RSS không giảm sau 1 giây để kết luận leak. Cần xem xu hướng dưới **tải ổn định**, số active allocations, cache/arena metrics, memory budget, số kết nối và kết quả leak detector.

## 8. Đường cấp phát: cache hit, arena hit và cấp vùng mới

Một allocation có thể trải qua các bước khái niệm:

~~~mermaid
flowchart TD
    A["ctx.alloc().directBuffer(requested)"] --> B["Chuẩn hóa kích thước<br/>theo size class"]
    B --> C{"Có region phù hợp<br/>trong thread cache?"}
    C -->|Có| H["Cache hit<br/>tái sử dụng region"]
    C -->|Không| D["Tìm PoolArena"]
    D --> E{"Arena có vùng phù hợp<br/>trong chunk/subpage?"}
    E -->|Có| F["Lấy slot hoặc run"]
    E -->|Không| G["Cấp thêm chunk hoặc<br/>vùng lớn theo policy"]
    F --> R["Khởi tạo ByteBuf view<br/>reader/writer indexes"]
    G --> R
    H --> R
    R --> APP["Ứng dụng sử dụng<br/>refCnt > 0"]
~~~

Không phải mọi cấu hình đều có cache, và allocator có thể dùng các nhánh nội bộ khác nhau khi kích thước vượt ngưỡng pool. Điều quan trọng về mặt thực hành là **pool cố giảm chi phí cấp phát vùng nhớ mới**, chứ không làm mọi request mất chi phí bằng 0.

### Hit cache và pool không đồng nghĩa dữ liệu cũ vẫn còn hợp lệ

Khi cùng vùng nhớ được tái sử dụng, bytes có thể còn mang nội dung của allocation trước cho đến khi được ghi đè. **Không bao giờ giả định ByteBuf được zero-fill khi cấp phát.** Chỉ đọc `readableBytes()` sau khi đã chủ động ghi dữ liệu, và không dùng nội dung ngoài vùng đã khởi tạo làm kết quả nghiệp vụ.

Ví dụ:

~~~java
ByteBuf buf = allocator.directBuffer(128);
try {
    buf.writeInt(0x12345678);
    int value = buf.readInt();
    System.out.println(value);
} finally {
    buf.release();
}
~~~

Một buffer mới có `readerIndex() == writerIndex() == 0` theo cách khởi tạo thông dụng; nội dung bộ nhớ **không vì thế được phép đọc** cho tới khi writer index được tiến hợp lệ. Đây là nguyên tắc đúng kể cả khi backing memory được lấy từ chunk đã qua nhiều lần tái sử dụng.

## 9. Đường release: reference count, cache và arena

Nhìn từ ứng dụng:

~~~java
ByteBuf buf = ctx.alloc().ioBuffer(512);
try {
    buf.writeLong(System.nanoTime());
} finally {
    buf.release();
}
~~~

`release()` giảm reference count; khi số reference về 0, vùng nhớ có thể được **trả cho cơ chế allocator**. Nếu buffer pooled và đủ điều kiện cache, vùng memory có thể được cache giữ lại để phục vụ allocation khác; nếu không, allocator quản lý việc trả vùng cho arena/chunk hoặc giải phóng backing region phù hợp.

~~~text
Ứng dụng
  |
  +-- buf.release() ──> refCnt còn >0?
  |                       |
  |                    Có → reference khác vẫn sở hữu
  |                       |
  |                    Không → vùng có thể hoàn trả cho allocator
  |                               |
  |                  +------------+--------------+
  |                  |                           |
  |             Thread cache                 Arena / chunk
  |          (nếu được chấp nhận)       (slot hoặc run rảnh)
  |                  |                           |
  |                  +----------> Tái sử dụng <---+
  |
  +-- KHÔNG dùng lại reference đã release về 0
~~~

**`release()` không có nghĩa ngay lập tức trả bytes về OS.** Nó còn không có nghĩa bạn có quyền tái sử dụng object buffer sau khi đã chuyển ownership cho pipeline, ngay cả khi `refCnt()` quan sát được vẫn lớn hơn 0 do một consumer khác đang giữ.

### Ví dụ retain một lần rồi release hai lần

~~~java
ByteBuf owned = PooledByteBufAllocator.DEFAULT.directBuffer(64);
owned.retain(); // Có hai quyền sở hữu.
try {
    owned.writeInt(99);
    // Ví dụ minh họa lifecycle; không handoff ở đây.
} finally {
    owned.release(); // Trả quyền sở hữu thứ nhất.
    owned.release(); // Trả quyền sở hữu thứ hai.
}
~~~

Đây **không phải khuyến nghị retain bừa bãi**. Trong code production, tốt hơn là để mỗi consumer nhận một retained reference riêng và tự release ở đúng nhánh của mình. Gọi release hai lần mà không có retain tương ứng có thể dẫn tới `IllegalReferenceCountException` hoặc lỗi ownership.

## 10. Thread cache và lifecycle EventLoopGroup

Netty thường gắn nhiều Channel vào một số EventLoop chạy lâu dài. Các EventLoop này có thể liên tục tái sử dụng các size class tương tự cho packet header, frame và outbound response; thread cache giúp giảm chi phí cấp phát trong luồng I/O nóng.

Tuy nhiên, hai tình huống cần lưu ý:

**Một — nhiều pool hoặc nhiều EventLoopGroup được tạo tùy tiện.** Mỗi bộ allocator và mỗi nhóm thread có thể mở rộng footprint riêng. Tạo EventLoopGroup/allocator mới cho từng kết nối thường làm mất lợi ích tái sử dụng, tăng số thread và khả năng phân mảnh.

**Hai — worker thread không có vòng đời rõ ràng.** Một ứng dụng có thể tạo nhiều executor để xử lý tác vụ blocking. Nếu các thread đó dùng allocator pooled và cache theo luồng, footprint có thể thay đổi theo chính sách cache và số thread. Không tối ưu bằng cách tắt cache toàn cục mà không đo; trước hết hãy giới hạn worker concurrency, tránh tạo thread ngắn hạn liên tục, và xem xét nơi buffer được cấp/phát đi.

### Sự khác nhau giữa “dừng cache” và “dừng network service”

`EventLoopGroup.shutdownGracefully()` là thao tác quản lý vòng đời **thread/executor của group**, không phải API thay thế `ByteBuf.release()`. Ngay cả khi group dừng:

- Message đã giao cho outbound pipeline được xử lý theo lifecycle của Channel.
- Buffer mà ứng dụng giữ trong queue, map, future hoặc closure vẫn phải được **ứng dụng release**.
- Allocator dùng chung có thể còn phục vụ các group khác; không xem shutdown của một group là bằng chứng mọi arena/cache toàn tiến trình đã giải phóng.

Allocator có API và cơ chế dọn cache nội bộ phụ thuộc phiên bản; ví dụ `trimCurrentThreadCache()` của `PooledByteBufAllocator` có thể chủ động giảm mục cache của **thread hiện tại** khi phù hợp. Đây là **công cụ tuning/điều tra**, không phải “force GC/free all direct memory”; không gọi từ mọi request hay EventLoop khi chưa có benchmark.

## 11. Quan sát allocator bằng metric chính thức

Netty cung cấp `PooledByteBufAllocatorMetric` và các metric arena/chunk để hiểu footprint pool. Nên bắt đầu bằng API công khai trước khi dựa vào chi tiết private implementation.

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class AllocatorMetricDemo {
    public static void main(String[] args) {
        PooledByteBufAllocator pool = PooledByteBufAllocator.DEFAULT;
        PooledByteBufAllocatorMetric metric = pool.metric();

        System.out.println("heap arenas: " + metric.numHeapArenas());
        System.out.println("direct arenas: " + metric.numDirectArenas());
        System.out.println("thread caches: " + metric.numThreadLocalCaches());
        System.out.println("pooled heap bytes: " + metric.usedHeapMemory());
        System.out.println("pooled direct bytes: " + metric.usedDirectMemory());
    }
}
~~~

Đây là **ảnh chụp thống kê**, không phải một phép đo atomic đồng nhất trên toàn bộ arena trong khi các EventLoop cùng cấp phát. Phương thức `usedDirectMemory()` phản ánh cách allocator tính dung lượng bộ nhớ của pool; nó không được hiểu như tổng `readableBytes()` của các buffer đang sống, cũng không nhất thiết bằng **RSS của process**.

### Mỗi chỉ số trả lời câu hỏi khác nhau

| Tín hiệu | Câu hỏi phù hợp | Hạn chế |
| --- | --- | --- |
| `numHeapArenas()`, `numDirectArenas()` | Allocator có bao nhiêu arena được cấu hình? | Không biểu thị số Channel hay số request. |
| `numThreadLocalCaches()` | Có bao nhiêu cache theo luồng hiện được metric ghi nhận? | Phụ thuộc runtime và chính sách tạo/dọn cache. |
| `usedHeapMemory()` / `usedDirectMemory()` | Pool đang quản lý bao nhiêu dung lượng theo metric của nó? | Không tương đương active payload hoặc memory toàn JVM. |
| `PoolArenaMetric` active allocations/bytes | Có bao nhiêu allocation/bytes còn active theo cách tính của arena? | Đọc hiểu định nghĩa của phiên bản; không kết luận tuyệt đối từ một thời điểm. |
| `ResourceLeakDetector` | Có buffer reference-counted bị quên release không? | Sampling/overhead và độ trễ phát hiện; không bắt được mọi lỗi đồng thời. |
| RSS/native memory của OS/JVM | Tiến trình đang chiếm footprint bao nhiêu? | Gồm thread stacks, code, TLS/native libs, JVM metaspace và nhiều vùng khác. |
| Throughput, p95/p99 latency, allocation rate | Pool có giúp performance không? | Cần đo trong workload đại diện và kiểm soát warm-up. |

### Quan sát động, không chỉ một ảnh chụp

Thử ghi metric tại các mốc: **trước tải**, **sau warm-up**, **khi tải ổn định**, **sau khi đóng các Channel**, và **sau thời gian idle**. Phần pool giữ lại có thể tạo plateau mới khi warm-up; chỉ một spike không chứng minh leak.

Một dấu hiệu đáng điều tra là **active allocations hoặc footprint tăng liên tục sau nhiều vòng tải tương tự mà không ổn định**, đặc biệt khi số Channel và pending work không tăng tương ứng. Nhưng trước khi quy kết memory leak, cần loại trừ retained caches, fragmentation, vùng khác của JVM, và việc ứng dụng giữ buffered request có chủ đích.

## 12. Kiểm soát cấu hình allocator mà không quá tối ưu sớm

Các tham số thường thấy trong Netty gồm số **heap/direct arena**, page/chunk geometry, cache size theo size class, cache trim policy và việc cache có dùng cho mọi thread hay chỉ một số thread. Tên constructor hoặc system property cụ thể có thể khác giữa các bản Netty.

Một số property được gặp trong nhiều bản Netty 4.x:

~~~text
io.netty.allocator.numHeapArenas
io.netty.allocator.numDirectArenas
io.netty.allocator.pageSize
io.netty.allocator.maxOrder
io.netty.allocator.smallCacheSize
io.netty.allocator.normalCacheSize
io.netty.allocator.useCacheForAllThreads
~~~

**Đây là danh mục để tra cứu**, không phải profile tuning sẵn dùng. Trước khi thiết lập, đối chiếu đúng tài liệu API/version JAR triển khai; mặc định và giới hạn hợp lệ có thể thay đổi. Một số hệ thống cấu hình từ system property lúc khởi tạo class, nên thay property **sau khi allocator đã được khởi tạo** có thể không có hiệu lực như mong đợi.

| Điều muốn cải thiện | Hướng thử nghiệm | Rủi ro |
| --- | --- | --- |
| Giảm contention trong allocate | Đo arena distribution và số EventLoop, cân nhắc số arena hợp lý. | Tăng nhiều arena có thể làm memory footprint lớn hơn. |
| Giảm bộ nhớ giữ khi idle | Thử cache size/trim phù hợp hoặc giảm thread phụ không cần thiết. | Giảm cache quá mạnh có thể tăng allocation latency. |
| Hạn chế direct memory | Giới hạn buffer/pending queue; kiểm soát frame size và allocator config; theo dõi direct memory budget. | Chuyển toàn bộ sang heap có thể tăng copying/GC. |
| Workload nhiều allocation rất nhỏ | Tối ưu giao thức, batching/framing, size distribution và pooling hiệu quả. | Batching quá lớn có thể tăng latency hoặc memory. |
| Workload có buffer cực lớn | Giới hạn kích thước message và streaming; tránh giữ đồng thời nhiều payload lớn. | Pool thường không giúp mọi allocation vượt chunk; có thể OOM. |

**Đừng thay đổi nhiều biến cùng lúc.** Hãy giữ một baseline, thay đúng một nhóm cấu hình, lặp benchmark với warm-up và ghi cả throughput, p99 latency lẫn memory footprint.

## 13. Chọn allocator cho Channel và pipeline

`ByteBufAllocator` là thuộc tính có thể cấu hình trên Channel thông qua `ChannelOption.ALLOCATOR`. Với `ServerBootstrap`:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.ALLOCATOR, PooledByteBufAllocator.DEFAULT)
    .childOption(ChannelOption.ALLOCATOR, PooledByteBufAllocator.DEFAULT)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new BusinessHandler());
        }
    });
~~~

Đoạn này là **mảnh cấu hình**; `bossGroup`, `workerGroup`, `BusinessHandler` và các import do ứng dụng cung cấp. `option(...)` tác động đến listener Channel, còn `childOption(...)` áp dụng cho Channel TCP được accept. Với `Bootstrap` phía client, thường dùng `option(ChannelOption.ALLOCATOR, ...)` cho Channel được tạo.

Thực tế nên lấy allocator từ Channel/Context:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        // Tạo response qua allocator được cấu hình cho Channel.
        ByteBuf response = ctx.alloc().buffer(Integer.BYTES);
        try {
            response.writeInt(200);
        } catch (RuntimeException | Error prepareError) {
            response.release(); // Chưa handoff nên phải tự release.
            throw prepareError;
        }
        ctx.writeAndFlush(response);
        // Đã handoff response cho outbound: KHÔNG release lại.
    } finally {
        ReferenceCountUtil.release(msg); // Handler tiêu thụ inbound.
    }
}
~~~

**Lưu ý:** ví dụ trên minh họa **lựa chọn allocator và bàn giao ownership**, không phải protocol hoàn chỉnh. Nó tách rõ bước **prepare buffer** (lỗi trước handoff thì tự release) khỏi bước **handoff** (Netty chịu trách nhiệm). Không áp dụng `finally { response.release(); }` sau khi đã `writeAndFlush(response)`; trong code production phải còn xử lý write failure qua `ChannelFuture`.

## 14. Ví dụ TCP server Netty 4.2 dùng allocator pooled

Chương trình sau dùng **Java 17 + Netty 4.2 + NIO**. Nó chia sẻ `PooledByteBufAllocator.DEFAULT` giữa các TCP child Channel; mỗi khi nhận dữ liệu, handler cấp phát một `ByteBuf` response mới, **copy** nội dung sang vùng do allocator quản lý, rồi bàn giao response cho outbound pipeline.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class AllocatorEchoServer {
    private static final int MAX_RECEIVED_CHUNK = 64 * 1024;

    static final class EchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
            int size = input.readableBytes();
            if (size > MAX_RECEIVED_CHUNK) {
                ctx.close(); // Base handler auto-release input sau callback.
                return;
            }

            // Tạo response từ allocator của Channel này.
            ByteBuf response = ctx.alloc().ioBuffer(size);
            try {
                response.writeBytes(input, input.readerIndex(), size);
            } catch (RuntimeException | Error prepareError) {
                response.release(); // Lỗi trước handoff.
                throw prepareError;
            }

            // Outbound pipeline nhận ownership của response.
            ChannelFuture written = ctx.writeAndFlush(response);
            written.addListener(f -> {
                if (!f.isSuccess()) {
                    System.err.println("Write failed: " + f.cause());
                    f.channel().close();
                }
                // KHÔNG release(response) trong listener.
            });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Pipeline error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) {
        PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.ALLOCATOR, allocator)
                .childOption(ChannelOption.ALLOCATOR, allocator)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new EchoHandler());
                    }
                });

            Channel listener = server.bind(9004)
                .syncUninterruptibly().channel();
            System.out.println("TCP echo :9004 (Ctrl+C để dừng JVM)");
            listener.closeFuture().syncUninterruptibly();
        } finally {
            io.netty.util.concurrent.Future<?> workerDone =
                workers.shutdownGracefully();
            io.netty.util.concurrent.Future<?> bossDone =
                boss.shutdownGracefully();
            try {
                workerDone.syncUninterruptibly(); // Main thread mới được chờ.
            } finally {
                bossDone.syncUninterruptibly();
            }
        }
    }
}
~~~

**Thử nghiệm:** biên dịch với dependencies Netty 4.2 tương thích, chạy server, rồi gửi dữ liệu từ một TCP client như `nc 127.0.0.1 9004`. Khi gõ dữ liệu, server phản hồi lại các bytes tương ứng.

**Những điểm phải đọc đúng:**

1. `MAX_RECEIVED_CHUNK` chỉ giới hạn **một callback nhận byte**, **không** phải giới hạn độ dài của một TCP message nghiệp vụ. TCP là byte stream: một request có thể bị chia/gộp qua nhiều `channelRead`. Protocol thực phải có frame decoder và giới hạn frame.
2. `SimpleChannelInboundHandler<ByteBuf>` auto-release **input**. Vì response là **một buffer khác được cấp phát qua allocator**, không cần `input.retain()`.
3. `response.writeBytes(...)` hoàn tất việc chuẩn bị trước handoff. Nếu lỗi ở giai đoạn này, application release response. Sau `ctx.writeAndFlush(response)`, outbound pipeline chịu trách nhiệm reference đã giao.
4. `PooledByteBufAllocator.DEFAULT` thường được dùng chung ở cấp runtime. Việc mỗi Channel dùng cùng allocator **không có nghĩa** mọi ByteBuf thuộc cùng thread cache hoặc cùng arena.
5. `ChannelFuture` write success không có nghĩa peer đã xử lý một request; ví dụ này chỉ echo byte stream.
6. Chương trình chỉ chờ `closeFuture()` trên **main thread**, không chặn EventLoop. Ứng dụng thực phải thêm lifecycle draining và shutdown hook phù hợp khi nhận tín hiệu dừng.

Với TLS, thêm `SslHandler` đúng vị trí pipeline, tạo `SslHandler` riêng cho từng Channel và bảo đảm buffer ownership của handler/codec; đừng dùng cùng một `SslHandler` cho nhiều kết nối chỉ vì allocator dùng chung.

## 15. EmbeddedChannel: kiểm tra ownership, không suy đoán cache hit

`EmbeddedChannel` giúp kiểm tra một Channel đã cấu hình allocator và giải phóng message đúng hợp đồng. Nó **không mô phỏng đầy đủ** native memory allocator, network send buffer hay nhiều EventLoop cùng chạy.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;

public final class AllocatorOwnershipTest {
    static final class Forward extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            ctx.fireChannelRead(msg); // Không release sau handoff.
        }
    }

    static void exercise(ByteBufAllocator allocator) {
        EmbeddedChannel channel = new EmbeddedChannel(new Forward());
        channel.config().setAllocator(allocator);
        try {
            ByteBuf input = channel.alloc().directBuffer(128);
            input.writeInt(2026);

            channel.writeInbound(input); // Ownership chuyển cho pipeline.
            ByteBuf actual = channel.readInbound();
            if (actual == null) {
                throw new AssertionError("Không nhận được buffer");
            }
            try {
                if (actual.readInt() != 2026) {
                    throw new AssertionError("Dữ liệu không khớp");
                }
            } finally {
                actual.release(); // Test đã lấy ownership ra khỏi queue.
            }

            if (input.refCnt() != 0) {
                throw new AssertionError("Reference chưa được giải phóng");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        exercise(PooledByteBufAllocator.DEFAULT);
        exercise(new UnpooledByteBufAllocator(false));
        System.out.println("Pooled/unpooled ownership: PASS");
    }
}
~~~

**Điều test xác nhận:** cả pooled và unpooled buffer đều phải tuân hợp đồng reference counting: message được forward một lần, sau `readInbound()` test release, và `refCnt()==0`.

**Điều test không xác nhận:** pooled buffer đã tái sử dụng **cùng địa chỉ native**, hit thread cache, giảm RSS, hoặc cấp phát nhanh hơn. Không viết assertion `usedDirectMemory()==0` ngay sau `release()`: với pool, memory có thể được giữ lại hợp lệ.

## 16. Thiết kế phép đo đúng: so sánh pooled và unpooled

Benchmark allocator phải tách được **chi phí cấp phát** khỏi chi phí TCP, codec và GC; đồng thời giữ workload đại diện cho hệ thống thật. Chỉ đo một vòng `System.nanoTime()` quanh một lần `allocate()` rồi kết luận pooled nhanh hơn thường không đáng tin.

Một phương án có hệ thống:

1. **Chọn workload:** phân phối kích thước frame thực tế (ví dụ 128 B, 1 KiB, 16 KiB và payload lớn), tỷ lệ heap/direct, số Channel, số EventLoop và số allocation/giây.
2. **Giữ hai cấu hình:** `PooledByteBufAllocator` và `UnpooledByteBufAllocator`, các yếu tố khác không đổi.
3. **Warm-up đủ lâu:** JIT và pool đều cần đạt điều kiện tương đối ổn định. Không so sánh run cold của pooled với run warmed-up của unpooled.
4. **Đo cùng lúc:** throughput, p50/p95/p99 allocation/response latency, GC pause, direct/heap footprint, RSS và thread count.
5. **Kiểm tra correctness:** mọi buffer được release; không có `IllegalReferenceCountException`, leak detector warning hoặc message sai.
6. **Lặp nhiều lần:** tránh quyết định chỉ từ một benchmark nhiễu do background CPU, JIT hoặc GC.
7. **Đánh giá chi phí-retained-memory:** pooled có thể nhanh hơn nhưng giữ lại memory cao hơn. Quyết định cần dựa trên ngân sách memory và SLA, không chỉ average latency.

### Tại sao workload nhỏ và lớn cho kết quả khác?

Với nhiều buffer nhỏ lặp lại, cache/arena có thể tối ưu tốt. Với buffer rất lớn chỉ xuất hiện vài lần, cơ chế pool có thể ít lợi hơn. Nếu ứng dụng giữ hàng loạt response trong outbound queue do peer đọc chậm, vấn đề chính là **backpressure**, không phải tốc độ `PooledByteBufAllocator.allocate()`.

**Không chạy benchmark nặng trong chính EventLoop đang phục vụ production**. Tách test môi trường, ghi version/OS/JDK và không thay nhiều biến trong cùng phép đo.

## 17. Phân biệt memory pool retention, fragmentation và leak

| Hiện tượng | Đặc điểm quan sát | Bước xác minh |
| --- | --- | --- |
| **Pool warm-up retention** | Dung lượng tăng lúc đầu rồi ổn định qua các vòng tải tương tự. | So sánh metric trước/sau warm-up, số arena/cache và active allocations. |
| **Thread cache giữ region** | Sau release, allocator footprint vẫn cao khi thread sống lâu. | Quan sát `numThreadLocalCaches()`, chính sách trim/cache và hoạt động thread. |
| **Chunk fragmentation** | Nhiều vùng rảnh nhỏ nhưng allocation lớn vẫn cần thêm chunk. | Xem size distribution, arena/chunk metrics và thay đổi kích thước/streaming. |
| **Application ByteBuf leak** | Active reference tăng theo thời gian; cảnh báo leak detector/`refCnt` chưa về 0 khi lẽ ra đã xong. | Trace ownership, tìm buffer giữ trong map/queue/closure, kiểm tra mọi nhánh lỗi. |
| **Outbound backlog** | Có rất nhiều ByteBuf còn sống vì client nhận chậm, `isWritable()==false`. | Quan sát pending bytes, write futures, per-Channel queue và admission control. |
| **GC/heap retention** | Heap tăng do objects/arrays/DTO, không nhất thiết direct pool. | Heap dump, heap usage và GC metrics. |
| **Native memory khác** | RSS tăng nhưng Netty pool metric tương đối ổn định. | Kiểm tra thread stacks, TLS/native libraries, JVM native memory và thành phần khác. |

**Pool retention không phải leak**, nhưng vẫn có thể gây **vượt giới hạn memory của container**. Cần tối ưu cả memory được giữ hợp lệ lẫn memory bị rò rỉ. Tương tự, leak detector không báo lỗi không có nghĩa toàn hệ thống đã đạt memory budget.

### Ba câu hỏi trước khi kết luận có leak

**Thứ nhất:** Có bao nhiêu message hoặc Channel đang thực sự active? Nếu 10.000 kết nối giữ outbound pending, memory cao có thể phản ánh tải thật.

**Thứ hai:** Bộ nhớ có tiếp tục tăng sau nhiều vòng tải lặp lại và warm-up, hay dừng ở một plateau? Plateau cao vẫn cần budget nhưng khác xu hướng tăng vô hạn.

**Thứ ba:** Tăng trưởng nằm ở Netty pooled metric, heap, direct/native hay queue của ứng dụng? Chọn công cụ điều tra đúng miền, tránh “fix” bằng cách giảm `maxOrder` khi nguyên nhân là handler quên release một buffer.

## 18. Sự liên quan với reference counting và codec

Pool **chỉ quản lý vùng backing memory**; nó **không thay đổi ownership contract** của pipeline. Các quy tắc quan trọng:

| Tình huống | Người chịu trách nhiệm |
| --- | --- |
| `ChannelInboundHandlerAdapter` chỉ quan sát và `ctx.fireChannelRead(msg)` | Downstream tiếp nhận ownership; upstream không release lại. |
| Handler tự tiêu thụ `ByteBuf` | Handler release nếu không forward. |
| `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release rồi echo cùng buffer | `ctx.writeAndFlush(msg.retain())` để outbound có reference riêng. |
| Handler tạo buffer mới từ `ctx.alloc()` rồi write | Trước handoff, handler chịu trách nhiệm; sau handoff, outbound pipeline chịu trách nhiệm. |
| `MessageToMessageDecoder`/`Encoder` tự quản lý input theo contract | Đọc Javadoc codec; output phải có ownership đúng và input không được release trùng. |
| Một retained buffer được giữ cho worker async | Worker/task owner cần release cả khi thành công, exception, cancel hoặc không bao giờ bắt đầu. |
| `ByteBufHolder` như `DatagramPacket`/`HttpContent` | Release theo holder contract; không double-release cả holder và content. |

### Derived buffers cũng chia sẻ backing pool

`slice()` và `duplicate()` thường **không tự tăng refCnt**; `retainedSlice()`/`retainedDuplicate()` tăng thêm ownership. Một derived buffer có thể dùng lại backing memory của pooled chunk. **Retain bảo vệ lifetime nhưng không tự bảo đảm thread safety** của bytes được chia sẻ. Khi cần lifetime và nội dung độc lập, dùng `copy()` và chấp nhận chi phí copy.

Ví dụ một server muốn broadcast một payload đến hai Channel phải cấp **một reference riêng cho mỗi outbound path**, nếu dùng chung backing bytes. Không gửi cùng một reference-counted message cho hai Channel rồi chờ hai transport cùng release một reference duy nhất.

## 19. Thread cache, EventLoop và an toàn đa luồng

Nhiều EventLoop có thể cùng cấp phát từ một `PooledByteBufAllocator` dùng chung, mỗi Channel vẫn có state và pipeline riêng. **Allocator được thiết kế để dùng chung**, nhưng:

- Không dùng `ByteBuf` từ một request của Channel A làm field mutable dùng chung cho Channel B.
- Không truy cập chung cùng reader/writer index từ nhiều thread mà không có quy tắc đồng bộ.
- Đừng tạo `EventLoopGroup` cho mỗi request chỉ với mục đích “có cache riêng”.
- Khi offload blocking work, tránh chạy các callback dài trên EventLoop; dùng executor có giới hạn và trả kết quả về đúng `ctx.executor()`/`channel.eventLoop()`.
- Khi có `ByteBuf` retained trong queued task, phải dọn **cả task chưa bắt đầu** nếu bị hủy hoặc từ chối. `finally` nằm trong task sẽ không chạy nếu task chưa được thực thi.

**Cross-thread release không đồng nghĩa lỗi reference counting**, nhưng ownership cần rõ và không còn thread nào truy cập buffer sau khi reference cuối đã release. Nếu muốn gửi dữ liệu bất đồng bộ sau callback, copy hoặc retain **trước** khi callback kết thúc, rồi release reference của tác vụ riêng ở mọi nhánh.

## 20. Giới hạn memory, backpressure và bảo vệ dịch vụ

Pool có thể làm allocation nhanh hơn, vì vậy một hệ thống thiếu backpressure còn có khả năng **tích lũy pending buffers nhanh hơn**. Không dùng pool như một cách thay thế giới hạn request/response.

Một ngân sách memory đơn giản cần xét:

~~~text
Total memory budget
  ≈ JVM heap
  + Netty direct allocator footprint (active + retained/fragmented)
  + thread stacks, TLS/native/JVM overhead
  + ứng dụng và thư viện native khác

Bytes đang chờ trong ứng dụng
  ≈ activeChannels × averagePendingBytesPerChannel
  + queue của worker / request registry
  + TLS/codec cumulation
~~~

Đây là mô hình **ước lượng**, không phải phép cộng chính xác hoặc giới hạn tự động của Netty. `WRITE_BUFFER_WATER_MARK` giúp kiểm soát writable state trên Channel, nhưng **không bao phủ** mọi queue riêng của ứng dụng, buffer đang nằm trong decoder hoặc temporary allocation.

### Các cơ chế bảo vệ hữu ích

1. **Giới hạn frame size:** `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder` hoặc codec tương ứng; không tạo buffer khổng lồ cho input không tin cậy.
2. **Giới hạn pending writes:** theo dõi `isWritable()` và `channelWritabilityChanged`; tạm dừng producer/read theo protocol đúng cách.
3. **Giới hạn worker queue:** tránh offload không giới hạn rồi để message/copy nằm chờ trong bộ nhớ.
4. **Giới hạn số kết nối và request đồng thời:** một pool chung không miễn trừ admission control.
5. **Timeout, cancellation và cleanup:** xử lý cả Channel close, task reject/cancel, session timeout và late responses.
6. **Đo heap/direct/native memory:** không chỉ số lượng object Java, cũng không chỉ riêng `PooledByteBufAllocatorMetric`.

Với TLS, `SslHandler` có thể cần buffer cho handshake, mã hóa/giải mã và pending writes. Các chi phí đó nằm bên cạnh codec/application buffers; không suy rằng một giới hạn `MAX_FRAME` tự động giới hạn mọi TLS/native memory trong kết nối.

### An toàn dữ liệu khi tái sử dụng chunk

Pool có thể tái sử dụng backing memory từng chứa thông tin nhạy cảm. **Không giả định bytes được zero-fill**; luôn ghi/khởi tạo nội dung trước khi đọc hoặc gửi, kiểm tra reader/writer indexes, không log direct buffer ngoài phạm vi dữ liệu hợp lệ. Đối với thông tin đặc biệt nhạy cảm, xác định rõ yêu cầu xóa dữ liệu và cơ chế thực hiện phù hợp; `release()` tự nó **không phải thao tác xóa bí mật khỏi physical memory**.

## 21. Những lỗi và ngộ nhận thường gặp

| Dấu hiệu / nhận định | Vấn đề thật sự | Hướng xử lý |
| --- | --- | --- |
| “`release()` xong RSS phải giảm ngay” | Pool/cache/JVM có thể giữ backing memory cho lần sau. | Quan sát xu hướng memory và allocator metrics; phân biệt retained với leaked. |
| “Mỗi EventLoop có một arena, mỗi Channel có một cache” | Arena/cache ánh xạ theo allocator, thread và policy; không phải quan hệ 1–1 bắt buộc. | Đọc metric số arena/cache và kiểm tra thread model thực. |
| “Càng nhiều arena càng tốt” | Giảm contention có thể đổi lại footprint và fragmentation lớn hơn. | Benchmark theo CPU, số EventLoop và hạn mức memory. |
| “Pooled nghĩa là luôn direct memory” | Pooling và heap/direct là hai trục độc lập. | Chọn `heapBuffer()` hoặc `directBuffer()` theo mục đích, kiểm tra `isDirect()`. |
| “Direct buffer lúc nào cũng zero-copy” | Codec, TLS, resize, transport có thể copy. | Đo pipeline cụ thể; không suy từ `isDirect()`. |
| “`refCnt()==0` thì pool không còn giữ bytes nào” | Reference của ứng dụng đã hết, allocator vẫn có thể giữ chunk/cache. | Không truy cập buffer nữa; dùng pool metric để đo retained memory. |
| “`capacity()==100` thì pool tốn đúng 100 bytes” | Size class và backing chunk có overhead/làm tròn. | So requested capacity với allocated class, tránh buffer lớn bất hợp lý. |
| “Memory tăng đều nên phải giảm số arena” | Có thể là leak, pending queue, decoder cumulation hoặc active connections. | Phân loại nguồn memory trước khi tuning allocator. |
| “Allocator pooled sẽ tự release ByteBuf khi Java GC” | Reference counting vẫn cần cleanup chính xác. | Release hoặc forward/write đúng ownership. |
| “Có thể dùng một ByteBuf cho hai outbound writes mà không retain” | Hai consumers sẽ giải phóng cùng một ownership. | `retainedDuplicate()`/`copy()` cho từng consumer. |
| “Thread cache khiến mọi allocation đều hit cache” | Cache chỉ dành một số size class; có miss và giới hạn. | Đo cache/arena, profile phân phối kích thước buffer. |
| “`PooledByteBufAllocator.DEFAULT` do ứng dụng tự tạo per request cũng được” | Tạo allocator mới per request làm mất cơ hội reuse và tăng memory overhead. | Reuse allocator theo vòng đời service/Channel config. |
| “Dừng EventLoopGroup là release tất cả ByteBuf” | Application queue, map, worker closure và retained reference vẫn có thể giữ buffer. | Cleanup từng ownership, chờ pending tasks, có test refCnt/leak. |
| “Thay pooled bằng unpooled sẽ luôn giảm RSS” | Runtime/GC/direct memory có cơ chế giữ lại khác; workload có thể tăng allocation rate. | Đối chứng có warm-up và đo cả latency/GC/memory. |
| “Metric memory của Netty bằng tổng memory tiến trình” | RSS còn gồm heap, thread stacks và nhiều native allocations khác. | Kết hợp nguồn đo JVM/OS và Netty metrics. |
| “Buffer mới luôn chứa các byte 0” | Pool tái sử dụng backing memory; nội dung cũ không được phép đọc. | Chỉ đọc phần đã ghi hợp lệ; không xuất bytes chưa khởi tạo. |

## 22. Tình huống ứng dụng

### Tình huống A — 30.000 TCP connections giữ lâu

Một server có nhiều Channel idle, mỗi Channel chỉ thường xuyên nhận frame nhỏ. **Không tạo một allocator, một arena hoặc một thread riêng cho từng Channel.** Dùng EventLoopGroup có số luồng đo theo CPU/I/O, allocator pooled dùng chung, frame decoder có giới hạn, per-Channel state đúng ownership và chỉ cấp phát khi cần. Đo đồng thời throughput, p99 latency, số active Channel và direct memory.

### Tình huống B — API gateway với client đọc chậm

Gateway trả response lớn, client đọc chậm khiến outbound pending tăng. `PooledByteBufAllocator` có thể vẫn cấp phát nhanh, nhưng không làm peer đọc nhanh hơn. Cần giảm sinh response, kiểm tra `isWritable()`, giới hạn queue và áp dụng backpressure. Nếu queue của gateway giữ các `ByteBuf` chưa handoff, gateway phải release khi request hủy hoặc client ngắt.

### Tình huống C — direct memory cao sau khi ngừng tải

Sau warm-up, Netty allocator metric/direct RSS vẫn lớn. Trước khi kết luận leak:

1. Xác nhận các buffer đã release đúng và Channel đang active giảm.
2. Đọc số arena, thread caches và active allocations theo thời gian.
3. Lặp lại nhiều vòng tải giống nhau: memory **ổn định** hay tăng tiếp?
4. Kiểm tra phân phối kích thước buffer, fragmentation, cached chunks và memory ngoài Netty pool.
5. Nếu retention vượt ngân sách, mới thử tuning cache/arena hoặc giảm số thread trên môi trường test.

### Tình huống D — UDP datagram burst

Một UDP server nhận gói nhanh hơn khả năng xử lý nghiệp vụ. `DatagramPacket` mang `ByteBuf` reference-counted; handler cần release hoặc forward theo contract. Allocator pooled có thể làm nhiều cấp phát nhỏ hiệu quả, nhưng **không tự chống được datagram drops** hoặc queue overflow. Giới hạn request, xử lý gọn trên EventLoop, offload có bounded queue và không giữ packet sau callback nếu chưa retain/copy.

### Tình huống E — worker xử lý ảnh hoặc payload lớn

Một worker pool xử lý vài payload hàng MiB mỗi request. Những allocation lớn có thể không đi qua cache như frame nhỏ. Hãy cân nhắc xử lý streaming/chunking, giới hạn số job song song, cấu hình max frame size và xác định memory budget. Nếu copy sang `byte[]` trước khi offload, phải tính thêm heap footprint; nếu retain direct `ByteBuf`, cần cleanup cả khi worker bị hủy **trước khi chạy**.

### Tình huống F — dịch vụ bật TLS

TLS handshake và encryption có thể thêm buffering/temporary allocations. Đặt `SslHandler` trước codec ứng dụng theo chiều inbound, đồng thời bảo đảm outbound mã hóa ở vị trí phù hợp. Dùng allocator của Channel cho buffer ứng dụng, không chia sẻ `SslHandler` giữa các Channel và không cho rằng direct memory chỉ gồm những buffer do business handler tạo.

## 23. Bài tập thực hành

1. **So sánh allocator:** tạo `ByteBuf` 1 KiB bằng `PooledByteBufAllocator.DEFAULT` và `new UnpooledByteBufAllocator(false)`. Kiểm tra `isDirect()`, `capacity()`, `refCnt()` và giải phóng đúng. Giải thích vì sao hai allocator đều cần release.
2. **Vẽ sơ đồ:** mô tả request đi từ `ctx.alloc().directBuffer(300)` qua thread cache, arena, chunk/subpage rồi tới ByteBuf. Chỉ ra vị trí có thể xảy ra cache miss và vì sao kích thước cấp thực có thể lớn hơn 300 byte.
3. **Theo dõi metric:** in `numHeapArenas()`, `numDirectArenas()`, `numThreadLocalCaches()`, `usedDirectMemory()` ở ba thời điểm: trước cấp phát, sau 10.000 vòng cấp phát/giải phóng, và sau idle. Giải thích nếu memory pool không trở về 0.
4. **Tái sử dụng:** thử vòng lặp cấp phát/release nhiều buffer 256 B rồi nhiều buffer 8 MiB trên môi trường benchmark. So sánh footprint và throughput; không mặc định cùng hit cache.
5. **TCP echo:** chạy `AllocatorEchoServer`, mở nhiều kết nối đồng thời và bảo đảm không có leak. Thay `ioBuffer(size)` bằng `heapBuffer(size)` rồi đo trên môi trường test để so sánh I/O latency và GC.
6. **EmbeddedChannel:** chạy `AllocatorOwnershipTest` với pooled/unpooled. Bổ sung test intentionally không release một message đã `readInbound()`, quan sát leak detector rồi sửa.
7. **Resize:** tạo buffer capacity nhỏ, gọi `ensureWritable` hoặc ghi thêm để tăng capacity trong giới hạn `maxCapacity`. Đo allocation/memory, thảo luận khả năng realloc/copy.
8. **Tranh chấp arena:** tăng số EventLoop và số client; quan sát throughput, active memory và số arena theo cấu hình khác nhau. Giữ mọi tham số khác không đổi để đánh giá contention so với footprint.
9. **Backpressure:** dùng queue ứng dụng có giới hạn số bytes, thử client đọc chậm. Khi drop một item **chưa handoff**, release; khi đã `writeAndFlush`, không release lại.
10. **Thread cache:** thử các cấu hình cache/trim được phiên bản Netty hỗ trợ trong môi trường kiểm thử. Đo cold start, memory plateau sau warm-up và p99 latency; giải thích trade-off.
11. **Security:** tạo buffer mới, ghi chính xác 4 byte rồi chỉ gửi 4 byte đã khởi tạo. Chứng minh không được đọc/đưa ra network các bytes ngoài readable range; đánh giá chính sách làm sạch dữ liệu nhạy cảm nếu có.

## 24. Câu hỏi tự đánh giá

1. **Pooled khác direct thế nào?** Pooled là chiến lược tái sử dụng; direct là vị trí lưu dữ liệu. Cả heap và direct đều có thể pooled.
2. **Arena có phải một Channel không?** Không. Một arena quản lý nhiều chunk và có thể phục vụ nhiều Channel/thread.
3. **Chunk có phải mỗi ByteBuf là một chunk riêng?** Không. Nhiều ByteBuf nhỏ thường chia sẻ các region trong một chunk.
4. **Page và subpage khác gì?** Page là đơn vị quản lý cơ sở; subpage chia page thành slot nhỏ hơn.
5. **Thread cache để làm gì?** Giảm chi phí/contension khi cấp phát và tái sử dụng một số size class gần thread.
6. **Mọi allocation đều hit cache không?** Không. Cache có giới hạn, có miss và có kích thước không được cache.
7. **`release()` có bắt Netty trả memory ngay cho OS không?** Không. Nó trả quyền sở hữu reference; pool có thể giữ backing memory.
8. **`refCnt()==0` mà `usedDirectMemory()` vẫn cao có nhất thiết là leak?** Không. Pool retention/fragmentation và active allocations khác vẫn tồn tại.
9. **Tại sao nhiều arena có thể tăng footprint?** Vùng nhớ rảnh có thể phân tán giữa nhiều miền quản lý và cache; contention giảm nhưng memory reuse không hoàn hảo.
10. **`directBuffer()` luôn zero-copy không?** Không. Pipeline, TLS, resize và transport có thể copy.
11. **Khi cấp buffer từ `ctx.alloc()` rồi `writeAndFlush(buf)`, ai release?** Outbound pipeline quản lý reference đã được bàn giao, không release lại ở caller.
12. **Thread cache có làm `ByteBuf` thread-safe không?** Không. Cache tối ưu allocation; thread safety và ownership của message là vấn đề riêng.
13. **`capacity()` có bằng dung lượng pooled thật không?** Không nhất thiết; allocator chuẩn hóa size class và giữ chunk lớn.
14. **Một `ByteBuf` từ pool có bảo đảm zero-fill không?** Không. Chỉ đọc vùng đã được khởi tạo và nằm trong readable range.
15. **`EmbeddedChannel` có chứng minh hiệu năng allocator trên socket thật không?** Không. Nó chủ yếu kiểm thử hợp đồng pipeline và ownership.
16. **Vì sao không chỉ giảm cache size khi OOM?** Vì nguồn OOM có thể là active buffers, application queue, TLS/native memory hoặc leak; phải đo và xác định nguồn.
17. **Có thể dùng cùng allocator ở nhiều EventLoop không?** Có; allocator pooled được thiết kế cho việc dùng chung, còn từng Channel có pipeline/state riêng.
18. **Khi worker giữ retained buffer rồi bị cancel trước khi chạy, ai dọn?** Owner của queue/task phải có cleanup riêng; `finally` trong task có thể chưa bao giờ chạy.

**Tiêu chí hoàn thành:** Bạn giải thích được các lớp pool–arena–chunk–page/subpage–thread cache, phân biệt heap/direct và pooled/unpooled, viết code dùng `ctx.alloc()` với ownership đúng, quan sát metric trước/sau warm-up, và không nhầm **bộ nhớ pool giữ hợp lệ** với **memory leak thực sự**.

## 25. Tài liệu tham khảo chính thức

- [Netty 4.2 — `ByteBufAllocator`](https://netty.io/4.2/api/io/netty/buffer/ByteBufAllocator.html): `buffer()`, `ioBuffer()`, `heapBuffer()` và `directBuffer()`.
- [Netty 4.2 — `PooledByteBufAllocator`](https://netty.io/4.2/api/io/netty/buffer/PooledByteBufAllocator.html): cơ chế pooled allocation, constructor, allocator metrics và cấu hình.
- [Netty 4.2 — `UnpooledByteBufAllocator`](https://netty.io/4.2/api/io/netty/buffer/UnpooledByteBufAllocator.html): lựa chọn allocator không dùng chunk pool.
- [Netty 4.2 — `PooledByteBufAllocatorMetric`](https://netty.io/4.2/api/io/netty/buffer/PooledByteBufAllocatorMetric.html): số arena, thread caches và memory của pool.
- [Netty 4.2 — `PoolArenaMetric`](https://netty.io/4.2/api/io/netty/buffer/PoolArenaMetric.html) và [`PoolChunkMetric`](https://netty.io/4.2/api/io/netty/buffer/PoolChunkMetric.html): theo dõi allocation/chunk utilization.
- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html), [`ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): capacity, direct/heap, retained views và reference counting.
- [Netty Wiki — Reference counted objects](https://netty.io/wiki/reference-counted-objects.html): memory lifetime, ownership, derived buffers và leak detection.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): cấu hình `ALLOCATOR` cho Channel.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html) và [`ResourceLeakDetector`](https://netty.io/4.2/api/io/netty/util/ResourceLeakDetector.html): kiểm thử reference-counting và theo dõi leak.
- [Netty 4.2 migration guide](https://netty.io/wiki/netty-4.2-migration-guide.html): tham khảo thay đổi API và đối chiếu phiên bản khi dùng `MultiThreadIoEventLoopGroup`.

> **Ghi nhớ:** Pool giúp **tái sử dụng**, arena giúp **phân tán quản lý và giảm contention**, chunk/page/subpage tổ chức **vùng cấp phát**, còn thread cache giúp **tăng cơ hội tái sử dụng nhanh**. `ByteBuf.release()` kết thúc quyền sở hữu ứng dụng, **không phải lệnh ép memory về OS**. Hãy đo allocator cùng tải, queue, GC và native memory trước khi tuning.
