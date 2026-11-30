# Pooling giảm chi phí cấp phát và giữ lại bộ nhớ như thế nào

Trong một server Netty có hàng nghìn kết nối, mỗi lần nhận frame, giải mã protocol hoặc tạo response có thể cần cấp phát một hay nhiều `ByteBuf`. Nếu mỗi lần đều xin một vùng nhớ mới từ hệ thống rồi trả ngay, chi phí allocation/deallocation và áp lực quản lý bộ nhớ có thể tăng đáng kể. Netty giải quyết một phần bài toán bằng **pooling**: duy trì các vùng nhớ đã cấp phát để tái sử dụng cho các buffer tiếp theo.

Tuy nhiên, **giảm chi phí cấp phát không đồng nghĩa giảm lượng bộ nhớ đang được hệ điều hành thấy là ứng dụng sử dụng**. Sau khi mọi `ByteBuf` đã được `release()` đúng cách, bộ cấp phát dùng pool vẫn có thể **giữ lại** một phần bộ nhớ để phục vụ yêu cầu mới. Nếu nhìn một biểu đồ resident memory tăng rồi không giảm, ta chưa thể kết luận có memory leak; ngược lại, nếu cứ lấy lý do “pool giữ lại” để bỏ qua lượng bộ nhớ tăng vô hạn thì cũng nguy hiểm.

Bài thuộc chương **Cấp phát bộ nhớ** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Ta sẽ hiểu vòng đời cấp phát theo Netty 4.x, vai trò của `PooledByteBufAllocator`, sự khác nhau giữa vùng nhớ **đang được sở hữu**, **đã được giải phóng về pool** và **còn được hệ thống dự trữ**, cùng cách kiểm tra hiệu năng, giới hạn tài nguyên, quản lý `ByteBuf` và kiểm thử `EmbeddedChannel` trong ứng dụng mạng bất đồng bộ.

## 1. Chi phí của cấp phát lặp lại trong đường I/O

Hãy hình dung một gateway nhận 20.000 request/giây. Mỗi request có thể tạo buffer cho payload, một buffer giải mã và một buffer response. Ngay cả khi từng buffer chỉ tồn tại trong vài mili-giây, số lần cấp phát trong một phút đã rất lớn.

~~~text
Không pooling (mô hình đơn giản):

request A ── allocate vùng nhớ A ── xử lý ── trả vùng nhớ A
request B ── allocate vùng nhớ B ── xử lý ── trả vùng nhớ B
request C ── allocate vùng nhớ C ── xử lý ── trả vùng nhớ C
                          ...
Mỗi lượt có thể tốn chi phí allocator/GC/native memory.

Có pooling:

                       PooledByteBufAllocator
                              |
                 +------------+-------------+
                 |                          |
             vùng nhớ X                  vùng nhớ Y
                 |                          |
request A ── mượn X ── xử lý ── release ── X trở về pool
request B ── mượn Y ── xử lý ── release ── Y trở về pool
request C ── mượn X ── xử lý ── release ── X trở về pool
                 |
         Vùng nhớ có thể được giữ lại
         và dùng cho các request sau.
~~~

Pooling có thể giảm:

- Số lần phải thực hiện cấp phát/thu hồi vùng nhớ đắt đỏ từ cơ chế nền.
- Chi phí quản lý số lượng lớn allocation nhỏ trong workload lặp lại.
- Một phần áp lực GC do allocation của các đối tượng backing memory trên heap, tùy implementation.
- Độ biến thiên thời gian cấp phát trong đường xử lý I/O khi pool có sẵn vùng nhớ phù hợp.

Pooling **không** làm các công việc khác biến mất: copy byte, mã hóa TLS, protocol parsing, tạo object nghiệp vụ, scheduling và kernel/network I/O vẫn tiêu thụ CPU. Bản thân cơ chế pool cũng cần metadata, phân phối vùng nhớ, cache và đồng bộ.

**Mục tiêu của pool là tái sử dụng hiệu quả, không phải bảo đảm sử dụng ít byte nhất ở mọi thời điểm.**

## 2. Hai khái niệm cần tách: allocation đang dùng và reservation của allocator

Một cách đọc đúng về bộ nhớ là phân biệt ba trạng thái:

1. **Đang được ứng dụng/Netty sở hữu (live allocations):** có buffer chưa hoàn thành vòng đời `release()`, ví dụ frame đang parse hoặc outbound write còn pending.
2. **Đã trả về pool nhưng pool giữ lại (reusable memory):** buffer không còn thuộc quyền sở hữu của request cũ; allocator có thể dùng vùng nhớ ấy cho request mới.
3. **Được hệ điều hành/JVM tính là đã cấp cho tiến trình:** có thể bao gồm cả vùng đang dùng lẫn vùng dự trữ, metadata, heap và những allocation khác; không đồng nhất với số live `ByteBuf`.

~~~text
Bộ nhớ allocator đã dự trữ hoặc cam kết:
+-------------------------------------------------------------+
| Vùng đang được ByteBuf sống sử dụng | Vùng đã rảnh trong pool |
+-------------------------------------------------------------+
                 ^                                  ^
                 |                                  |
             request A còn dùng               request B đã release
                                              nhưng vùng nhớ chưa
                                              nhất thiết trả về OS
~~~

### Một ví dụ có số liệu giả định

| Mốc thời gian | Buffer đang được request giữ | Vùng nhớ allocator còn dự trữ |
| --- | --- | --- |
| Server vừa chạy | Gần 0 | Có thể còn thấp hoặc đã có phần khởi tạo |
| Sau đợt tải tăng | 200 MiB | 256 MiB |
| Sau khi tải giảm và các buffer được release | 10 MiB | 256 MiB |
| Sau một giai đoạn vận hành/thu hồi do allocator quyết định | 10 MiB | Có thể giảm, nhưng không cam kết giảm ngay |

**Các con số chỉ là minh họa**, không phải kích thước chunk hay chính sách thu hồi cố định của Netty. Chúng diễn tả một trường hợp hợp lệ: số buffer live đã giảm nhưng vùng nhớ từng được xin vẫn nằm trong pool.

Do đó:

- `ByteBuf.release()` **không** có nghĩa hệ điều hành sẽ giảm RSS ngay.
- `refCnt() == 0` của một buffer không có nghĩa allocator đã trả mọi page/chunk về OS.
- Biểu đồ RAM tiến trình không thể tự tách được “buffer leak” khỏi “memory retained for reuse”.
- Pooling không ngăn bộ nhớ tăng nếu throughput cao hơn tốc độ xử lý, client nhận chậm hoặc các callback giữ buffer quá lâu.

## 3. PooledByteBufAllocator và UnpooledByteBufAllocator

Netty có hai hướng cấp phát thường gặp:

| Bộ cấp phát | Hành vi chính | Khi nào cân nhắc |
| --- | --- | --- |
| `PooledByteBufAllocator` | Quản lý các vùng nhớ có thể tái sử dụng, có cấu trúc pool/cache | Server chạy lâu, nhiều allocation tương tự, workload I/O liên tục |
| `UnpooledByteBufAllocator` | Không dùng pool tái sử dụng kiểu pooled allocator | Workload đơn giản/khác biệt, phép đo hoặc trường hợp cần quan sát hành vi không pooling |
| `Unpooled.heapBuffer(...)` | Tạo buffer trên heap bằng helper unpooled | Ví dụ nhỏ, test hoặc tích hợp `byte[]` |
| `Unpooled.directBuffer(...)` | Tạo direct buffer theo helper unpooled | Ví dụ/test direct; tránh allocation native lặp quá mức |
| `ctx.alloc().buffer(...)` | Lấy buffer theo allocator của Channel | Cách thường dùng trong handler để tuân theo cấu hình runtime |

Một ứng dụng không cần tự gọi `new PooledByteBufAllocator(...)` ở mọi handler. Thông thường, allocator được tạo/chọn lúc bootstrap và **dùng lại**, còn handler gọi `ctx.alloc()` để mượn buffer theo chính sách đã cấu hình.

### Pooled và direct không phải cùng một trục phân loại

Có thể có **pooled heap buffer** hoặc **pooled direct buffer**; đồng thời cũng có thể có **unpooled heap** và **unpooled direct**.

~~~text
                     Buffer allocation
                           |
             +-------------+-------------+
             |                           |
          Pooled                      Unpooled
             |                           |
        +----+----+                 +----+----+
        |         |                 |         |
       Heap     Direct             Heap     Direct
~~~

`isDirect()` hỏi bộ đệm nằm ở loại storage nào; nó không cho biết buffer có thuộc pool hay không. `hasArray()` hỏi có mảng `byte[]` Java truy cập được hay không; cũng không phải dấu hiệu chắc chắn của pooling. **Đừng dùng tên lớp cụ thể của `ByteBuf` làm API nghiệp vụ.**

Các lựa chọn mặc định và thuật toán bên trong allocator có thể khác theo phiên bản Netty, cấu hình runtime, transport và nền tảng. Hãy dựa vào hợp đồng public API và chỉ tinh chỉnh sau khi đo.

## 4. Pool tìm và tái sử dụng vùng nhớ như thế nào?

Về mặt khái niệm, một pooled allocator tổ chức vùng nhớ thành các **arena** và những đơn vị cấp phát lớn/nhỏ hơn; trong một số dòng Netty 4.x, cách mô tả thường gặp là **chunk, page/subpage và size classes**. Một số bản cũng dùng **thread-local caches** để tăng khả năng tái sử dụng ở những thread cấp phát thường xuyên.

~~~text
                   PooledByteBufAllocator
                             |
                 +-----------+-----------+
                 |                       |
             Heap arenas             Direct arenas
                 |                       |
             chunks/pages            chunks/pages
                 |                       |
           nhiều allocation        nhiều allocation
           kích thước khác nhau    kích thước khác nhau
                 |                       |
                 +-----------+-----------+
                             |
                 Free slots / reuse metadata
                             |
                 Thread-local cache (nếu bật)
                             |
                  EventLoop / handler mượn buffer
~~~

### Arena, chunk và các đơn vị nhỏ hơn

- **Arena:** một vùng quản lý allocator theo loại bộ nhớ và chiến lược phân phối, cho phép nhiều thread thao tác trên pool với mức cạnh tranh thấp hơn một cấu trúc khóa toàn cục.
- **Chunk:** một allocation lớn mà allocator có thể chia thành nhiều phần nhỏ để cấp cho `ByteBuf`; các phần đã rảnh có thể tái sử dụng.
- **Page/subpage hoặc size class:** cơ chế chia/quản lý vùng nhớ cho các kích thước nhỏ hơn, tránh mỗi lần xin một vùng native mới.
- **Allocation lớn/đặc biệt:** nếu yêu cầu không phù hợp với đơn vị trong pool, allocator có thể chọn đường cấp phát khác. Không phải mọi `ByteBuf` đi qua pool đều dùng cùng một chunk.

Sơ đồ trên giúp hiểu nguyên lý, **không phải cam kết** về một công thức kích thước page/chunk hoặc chính xác mọi bước thuật toán trên tất cả các bản Netty. Chi tiết tổ chức bộ nhớ là phần có thể thay đổi khi Netty nâng cấp.

### Thread-local cache và EventLoop

Netty thường có nhiều request cấp phát liên tiếp trên một **worker `EventLoop`**. Nếu mỗi lần trả buffer phải đi vào cấu trúc pool chung, việc cạnh tranh giữa nhiều thread có thể tốn chi phí. Một thread cache, khi được bật và có chỗ phù hợp, giúp thread sử dụng lại nhanh một số allocation gần đây.

~~~text
Worker EventLoop A                         Worker EventLoop B
      |                                          |
  alloc / release                           alloc / release
      |                                          |
  local reuse cache                         local reuse cache
       \                                        /
        \                                      /
               Shared allocator arenas
                         |
                    Memory chunks
~~~

Đây là **sơ đồ khái niệm**, không có nghĩa một Channel sở hữu một arena hay thread cache của riêng mình. Nhiều Channel được điều phối bởi cùng EventLoop; một pool allocator có thể phục vụ nhiều EventLoop.

**Hệ quả vận hành:** tăng số lượng worker thread hoặc tăng cấu hình cache có thể làm tăng tổng lượng memory còn được giữ để tái sử dụng. Vì vậy “thêm worker để nhanh hơn” không phải lúc nào cũng có lợi về RAM, CPU và latency. Thread cache cũng không phải giới hạn bảo đảm rằng mọi lần allocation đều không cần chạm arena chung.

## 5. Vòng đời buffer: release trả quyền sở hữu, không chắc trả RAM về OS

Phần quan trọng nhất để dùng pooling an toàn là **reference counting**. Một buffer được cấp phát có ownership; sau khi xử lý xong, owner phải chuyển tiếp hoặc trả reference đúng hợp đồng.

~~~text
ctx.alloc().buffer(n)
       |
       v
  ByteBuf mới được caller sở hữu
       |
       +---- xử lý tại chỗ ----> release()
       |                            |
       |                            v
       |                    trở thành vùng tái sử dụng
       |                     của allocator (nếu pooled)
       |
       +---- ctx.fireChannelRead(buf) --> handler sau sở hữu
       |
       +---- ctx.writeAndFlush(buf) ---> outbound pipeline sở hữu
       |
       +---- retainedSlice() / retain()
                          |
                  có thêm owner/lifetime
                          |
                     release() tương ứng
~~~

`release()` trả về `boolean`. Khi giá trị là `true`, số tham chiếu của đối tượng đã về mức cho phép giải phóng theo contract; **đó không phải chứng nhận native pages đã được giải phóng về hệ điều hành**.

### Các nguyên tắc phải giữ

1. **Cấp phát rồi chỉ đọc/ghi tại chỗ:** caller có trách nhiệm `release()`, tốt nhất trong `finally`.
2. **Forward `ByteBuf` cho handler tiếp theo:** ownership chuyển theo lời gọi `ctx.fireChannelRead(msg)`; đừng vừa forward vừa release chính message đó.
3. **Ghi outbound bằng `ctx.writeAndFlush(buf)`:** ownership được chuyển cho Netty/pipeline. Không gọi `buf.release()` thêm ngay sau thao tác chỉ vì muốn “trả pool sớm”.
4. **`SimpleChannelInboundHandler<ByteBuf>`:** mặc định tự release inbound message sau `channelRead0()`. Muốn giữ qua callback phải copy hoặc retain view.
5. **`slice()`/`duplicate()`:** thường chia sẻ storage và không tự giữ thêm reference; không coi chúng là bản copy.
6. **`retainedSlice()`/`retainedDuplicate()`:** có lifetime được giữ thêm; bên nhận phải release hoặc chuyển ownership đúng.
7. **Async task:** nếu task giữ buffer, có chính sách cleanup ở đường thành công, lỗi, timeout và bị từ chối.

Pooling làm hậu quả của use-after-release nghiêm trọng hơn về mặt kiểm soát dữ liệu: vùng nhớ đã trả có thể được cấp lại cho request khác. Không dùng một `ByteBuf` đã hết lifetime dù lúc đó giá trị byte “có vẻ còn đọc được”.

### Mẫu cấp phát an toàn

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;

static int readMagic(ByteBufAllocator allocator) {
    ByteBuf buf = allocator.buffer(4);
    try {
        buf.writeInt(0x12345678);
        return buf.readInt();
    } finally {
        buf.release();
    }
}
~~~

Đoạn mã hoạt động trên pooled/unpooled allocator. Vì method không forward buffer đi đâu, caller tự release. Không gọi `refCnt()` để phỏng đoán “khi nào mới cần release”; hợp đồng ownership mới là điều quyết định.

## 6. Có pooling mà memory vẫn tăng: các nguyên nhân khác nhau

Một biểu đồ bộ nhớ tăng có thể là một hoặc nhiều tình huống sau.

| Quan sát | Giải thích có thể xảy ra | Cách phân biệt |
| --- | --- | --- |
| Memory tăng khi tải đầu tiên đến, sau đó ổn định dù tải giảm | Pool đã mở rộng và giữ vùng nhớ để reuse | Chạy nhiều chu kỳ tải; đối chiếu live workload, allocator metrics và OS memory |
| Memory tăng theo peak concurrency, không giảm ngay | Các chunk/free slots vẫn được giữ | Xem quy luật plateau, thời gian và chính sách thu hồi của allocator |
| Memory tăng cùng số pending writes | Client nhận chậm, outbound buffer còn sở hữu message | Theo dõi `Channel.isWritable()`, pending bytes, số client chậm |
| Memory tăng cùng task in-flight | Task/CompletableFuture giữ payload hoặc retained view | Đo queue, completion, timeout và ownership cleanup |
| Memory tăng không ngừng qua các chu kỳ tải giống nhau | Có thể leak, cache tăng, fragmentation hoặc workload thực tế thay đổi | Điều tra allocation/release, leak detector, metrics và heap/native memory |
| Heap ổn nhưng RSS/direct tăng | Direct allocator, TLS/native memory, page cache hoặc tài nguyên ngoài heap | Phân tích direct metrics, native memory và metric OS |
| Sau shutdown có memory chưa giảm ngay | JVM, native allocator, thread cache hoặc tiến trình còn giữ vùng khác | Xem vòng đời các group/executor, metrics và trạng thái thực của process |

**Không kết luận “memory leak” chỉ vì `usedDirectMemory()` hoặc RSS không trở về 0.** Nhưng cũng không chấp nhận mọi đường tăng như một đặc tính tự nhiên của pool. Cần điều tra bằng mối quan hệ giữa **lưu lượng, concurrency, in-flight data, quyền sở hữu buffer và vùng allocator đang giữ**.

### In-use khác với retained/cached memory

Một allocator metric có thể phản ánh lượng memory pool đã dự trữ/quản lý, không hoàn toàn trùng với tổng số byte của `ByteBuf` đang sống. Tùy lớp metric và phiên bản, ý nghĩa số liệu có thể khác. Không quy đổi trực tiếp “allocator dùng 256 MiB” thành “256 MiB dữ liệu người dùng chưa release” mà không xem định nghĩa metric.

Bên cạnh đó, một `ByteBuf` có `capacity() == 4096` không có nghĩa cả 4096 byte đều là payload hợp lệ; payload thực tế là `readableBytes()`. Dữ liệu ở các vùng khác có thể là phần đã tiêu thụ hoặc capacity dự phòng. Việc một allocator giữ vùng nhớ rảnh lại là câu chuyện khác nữa.

## 7. So sánh pooling và không pooling bằng ví dụ cấp phát

Ví dụ Java Netty 4.x dưới đây thể hiện ý tưởng **dùng lại cùng một allocator** thay vì tạo allocator mới trong mỗi request. Nó không phải benchmark đáng tin cậy; nó chỉ cho thấy cách gọi API và ownership.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;

public final class AllocationOwnershipDemo {
    private AllocationOwnershipDemo() {}

    static long checksum(ByteBufAllocator allocator, int rounds) {
        long sum = 0;
        for (int i = 0; i < rounds; i++) {
            ByteBuf buf = allocator.buffer(64);
            try {
                buf.writeInt(i);
                buf.writeLong(0x0102030405060708L);

                // Dùng API ByteBuf, không phụ thuộc heap/direct.
                sum += buf.getInt(buf.readerIndex());
                sum += buf.getUnsignedByte(buf.readerIndex() + 4);
            } finally {
                buf.release();
            }
        }
        return sum;
    }

    public static void main(String[] args) {
        ByteBufAllocator pooled = PooledByteBufAllocator.DEFAULT;
        ByteBufAllocator unpooled = UnpooledByteBufAllocator.DEFAULT;

        System.out.println("Pooled checksum: "
                + checksum(pooled, 100_000));
        System.out.println("Unpooled checksum: "
                + checksum(unpooled, 100_000));
    }
}
~~~

**Phân tích:**

- `PooledByteBufAllocator.DEFAULT` là một allocator có thể dùng chung; không tạo một instance mới trong từng vòng lặp.
- Mỗi lần `allocator.buffer(64)` vẫn tạo/trả về một đối tượng `ByteBuf` tương ứng với allocation request. Pooling chủ yếu giúp **tái sử dụng backing memory**, không hứa hẹn loại bỏ tất cả object allocation của JVM.
- `release()` cần được gọi dù allocator pooled hay unpooled.
- Vòng lặp checksum trên chỉ minh họa contract; nó **không** đủ đo tốc độ thực: cần warmup, đo ổn định, workload đại diện, phân biệt heap/direct và độ cạnh tranh nhiều thread.

Nếu benchmark không quản lý lifecycle của allocator và load thật, một kết luận như “pooled luôn nhanh hơn 10 lần” là không có cơ sở. Kết quả có thể thay đổi theo kích thước buffer, allocator, JVM, CPU, GC, contention và TLS/codec.

## 8. Quan sát bộ nhớ allocator bằng metrics

`PooledByteBufAllocator` có thể cung cấp thông tin qua `metric()`. Trong Netty 4.x, `ByteBufAllocatorMetric` có các phép đo như `usedHeapMemory()` và `usedDirectMemory()`, dùng để quan sát dấu hiệu cấp phát/giữ lại bộ nhớ.

~~~java
import io.netty.buffer.ByteBufAllocatorMetric;
import io.netty.buffer.PooledByteBufAllocator;

public final class AllocatorMetrics {
    private AllocatorMetrics() {}

    public static void logAllocatorMemory(
            PooledByteBufAllocator allocator) {

        ByteBufAllocatorMetric metric = allocator.metric();

        long heap = metric.usedHeapMemory();
        long direct = metric.usedDirectMemory();

        System.out.println("allocator.heap.bytes=" + heap);
        System.out.println("allocator.direct.bytes=" + direct);
    }
}
~~~

Một số cách triển khai metric có thể báo giá trị không sẵn có theo quy ước API; cần tham khảo contract phiên bản đang dùng trước khi xem số liệu là một giới hạn tuyệt đối. Quan trọng hơn: **hai số này không tự đo được live payload bytes, không thay thế kiểm tra leak và không bao quát toàn bộ RSS của JVM**.

Để vận hành, nên quan sát đồng thời:

- Memory allocator heap/direct được ghi nhận.
- JVM heap used/committed, GC pauses, tổng số connection và request in-flight.
- Process RSS hoặc native-memory metrics ở môi trường chạy.
- Kích thước và thời gian chờ của outbound queue, trạng thái writable của Channel.
- Số lượng frame size theo histogram, error/rejection, timeout và số task ở business executor.
- EventLoop latency/lag, thời gian decoder/handler và lượng traffic vào/ra.

**Một đường tăng của `allocator.direct.bytes` khi bộ nhớ ứng dụng vẫn ổn không đủ để chứng minh rò rỉ.** Tương tự, một allocator metric ổn định không chứng minh tất cả đối tượng nghiệp vụ/queue đều được giải phóng.

## 9. Vì sao thread cache có thể giữ memory sau khi traffic giảm?

Một worker EventLoop thường chạy lâu và xử lý nhiều `Channel`. Nếu allocator có cơ chế cache theo thread, một phần vùng nhớ trả lại có thể tiếp tục nằm trong cache để lần cấp phát tiếp theo nhanh hơn. Nhờ đó throughput ổn định nhưng mức memory cao nhất có thể giữ lâu.

Các yếu tố cần cân nhắc:

1. **Số EventLoop threads:** càng nhiều thread có cache thì có thể càng nhiều memory dành cho cache, tùy cấu hình.
2. **Phân bố kích thước buffer:** nhiều size class khác nhau có thể làm tỷ lệ tái sử dụng không đồng đều.
3. **Tải theo đợt:** peak ngắn có thể khiến pool mở rộng; sau khi giảm tải chưa chắc memory lập tức trả OS.
4. **Các thread nghiệp vụ:** allocation trên nhiều thread ngoài EventLoop có thể tạo thêm hành vi cache/arena contention tùy allocator.
5. **Cross-thread ownership:** buffer cấp phát ở thread A có thể được release ở thread B. Netty hỗ trợ những mẫu sử dụng này, nhưng đường trả memory/cache và độ cạnh tranh có thể khác với reuse hoàn toàn trên cùng thread.

Đừng tối ưu bằng cách tạo hàng trăm EventLoop chỉ để “đủ thread cho số client”. Một EventLoop có thể xử lý nhiều Channel và thread count lớn làm tăng overhead scheduling, context switching và footprint. **Thread-affinity của handler và pooling có liên quan về hiệu năng, nhưng là hai hợp đồng khác nhau.**

Nếu cần tuning cache/arena, hãy kiểm tra cấu hình public của phiên bản Netty đang dùng và thử nghiệm dưới tải đại diện. Không hard-code kích thước chunk/page, số arena hoặc tham số system property chỉ vì thấy trong một bài benchmark của phiên bản khác.

## 10. Pooling và giới hạn bộ nhớ: điều gì không được tự giải quyết?

**Một pool không phải memory quota.** Nếu mọi request đều giữ buffer, allocator không thể tái sử dụng các vùng đó; ứng dụng có thể tiếp tục xin thêm memory hoặc bị từ chối khi chạm giới hạn tài nguyên.

Ví dụ server có 5.000 client, mỗi client còn một outbound buffer 256 KiB chưa gửi xong:

~~~text
5.000 clients × 256 KiB pending payload
        = khoảng 1,22 GiB payload chờ ghi

Chưa kể:
  - allocator overhead và vùng rảnh trong pool
  - decoder cumulation / inbound frames
  - TLS buffers
  - request objects, futures, queues
  - thread stacks, JVM heap, native libraries
~~~

Con số này là **bài toán ngân sách minh họa**, không phải số liệu của Netty trong mọi cấu hình. Pooling giúp reuse khi buffer được release; nó không làm biến mất dữ liệu mà các client đang nhận chậm chưa thể nhận.

### Các lớp giới hạn cần kết hợp

| Tầng | Cơ chế | Giới hạn điều gì? |
| --- | --- | --- |
| Frame decoder | `LengthFieldBasedFrameDecoder` với max frame length | Tối đa một frame hợp lệ được tích lũy/giải mã |
| Inbound demand | `AUTO_READ`, read-on-demand hoặc admission control | Dòng input tạo việc mới |
| In-flight workload | Counter/semaphore và bounded executor | Số tác vụ giữ payload và tài nguyên |
| Outbound Netty | `WriteBufferWaterMark` và `isWritable()` | Tín hiệu pending bytes; ứng dụng phải phản ứng |
| Business producer | Queue có hạn và reject/backoff | Tránh tích lũy vô hạn trước Netty |
| Connection | Quota/rate limit/timeout | Tổng phiên và tài nguyên theo client |
| Memory | Container/JVM/native budgets | Hạn mức thực tế của tiến trình |
| Lifecycle | Deadline, cancel, cleanup | Buffer giữ quá lâu khi timeout/close |

`Channel.isWritable()` chỉ phản ánh khả năng nhận thêm outbound theo các ngưỡng buffer, **không** có nghĩa client đã xử lý message. Khi `isWritable() == false`, producer phải giảm tốc, dừng gửi hoặc áp dụng chính sách drop/close phù hợp, không chỉ xếp thêm buffer vào một queue nghiệp vụ vô hạn.

### Backpressure không thay thế release

Vẫn có thể leak dù đã bật watermark; vẫn có thể đúng reference counting nhưng hết memory vì giữ quá nhiều pending writes. Hai loại vấn đề phải được kiểm soát **đồng thời**:

- **Ownership correctness:** không mất reference, không release hai lần.
- **Volume/lifetime control:** không giữ số lượng buffer vô hạn, không giữ buffer vượt deadline cần thiết.

## 11. Ví dụ TCP server dùng pooled allocator đúng vòng đời

Ví dụ Netty 4.x sau dựng một TCP echo server theo giao thức: **4 byte length big-endian + payload**, payload tối đa 64 KiB. Server khai báo pooled allocator cho **child Channel**, nhận frame, cấp phát một outbound buffer mới thông qua `ctx.alloc()`, copy nội dung readable rồi trả kết quả.

Ví dụ cố ý **copy vào một buffer mới** để minh họa lượt allocation–ownership–release; với echo tối ưu hơn có thể dùng `retainedDuplicate()` nếu contract cho phép chia sẻ storage. Không nên cho rằng pooled allocator bắt buộc phải copy dữ liệu.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class PooledEchoServer {
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bosses = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;

        try {
            Channel listening = new ServerBootstrap()
                    .group(bosses, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.ALLOCATOR, allocator)
                    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(
                                    32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            installPipeline(ch.pipeline());
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync()  // Main thread; không chặn EventLoop.
                    .channel();

            System.out.println("Pooled Echo on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            bosses.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void installPipeline(ChannelPipeline p) {
        p.addLast("frameIn", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + 4, 0, 4, 0, 4));

        // Outbound từ EchoHandler đi ngược qua encoder.
        p.addLast("lengthOut", new LengthFieldPrepender(4));
        p.addLast("echo", new EchoHandler());
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf received) {

            // Chỉ cấp phát vừa đủ readable payload hiện tại.
            ByteBuf response = ctx.alloc().buffer(
                    received.readableBytes());

            // Đọc từ buffer inbound theo index, không đổi readerIndex.
            response.writeBytes(
                    received,
                    received.readerIndex(),
                    received.readableBytes());

            // Sau writeAndFlush, outbound pipeline sở hữu response.
            ctx.writeAndFlush(response)
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // SimpleChannelInboundHandler auto-release received.
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable error) {
            // Production: log/metric có kiểm soát, đóng khi I/O lỗi.
            ctx.close();
        }
    }
}
~~~

### Đường đi của memory trong ví dụ

~~~text
TCP socket
    |
    v
LengthFieldBasedFrameDecoder
    |
    v
received ByteBuf (ownership inbound)
    |
    | EchoHandler: ctx.alloc().buffer(n)
    v
response ByteBuf (pooled backing memory nếu allocator hỗ trợ)
    |
    | writeBytes(...): copy đúng readable region
    v
ctx.writeAndFlush(response)
    |
    v
LengthFieldPrepender / outbound transport
    |
    | khi message được xử lý/giải phóng theo contract
    v
response reference được trả
    |
    v
allocator có thể giữ memory cho lần cấp phát tiếp theo
~~~

`SimpleChannelInboundHandler<ByteBuf>` sẽ tự release `received` sau callback; handler không được tự release inbound lần hai. Với `response`, khi đã chuyển ownership bằng `writeAndFlush` thì không release ngay. Nếu một bước tạo/copy xảy ra lỗi **trước khi buffer được giao cho outbound**, code thực tế cần có `try/finally` hoặc cơ chế cleanup để release buffer do mình vẫn sở hữu.

**Lưu ý về backpressure:** server minh họa thiết lập watermark nhưng chưa có policy đầy đủ để ngừng nhận request hoặc điều tiết producer khi Channel không writable. Production phải bổ sung `channelWritabilityChanged`, giới hạn request và chiến lược pause/resume/drop/close phù hợp. Watermark không có tác dụng “giới hạn tổng RAM pool”.

## 12. Xử lý lỗi giữa allocation và transfer ownership

Một pattern cần thiết khi xử lý dữ liệu có thể ném exception là giữ rõ trạng thái **buffer đã giao đi chưa**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelFuture;

static void sendCopy(ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf output = ctx.alloc().buffer(input.readableBytes());

    // Nếu lỗi trong bước copy, output vẫn do method này sở hữu.
    try {
        output.writeBytes(
                input, input.readerIndex(), input.readableBytes());
    } catch (RuntimeException error) {
        output.release();
        throw error;
    }

    // Thành công: từ đây Netty sở hữu outbound message.
    ChannelFuture write = ctx.writeAndFlush(output);
    write.addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
        }
    });
    // Không release output sau lệnh write.
}
~~~

Ví dụ tập trung vào lỗi **trong bước copy**; thực tế cần xem hợp đồng exception của `writeAndFlush` khi cấu hình pipeline, thiết kế cleanup theo ownership được chuyển và theo dõi write failure. Không nên dùng `refCnt()` như một cách đoán xem có nên release hay không sau một exception: điều đó dễ che lỗi ownership hoặc tạo double-release.

Khi code xử lý async, thêm tình huống executor từ chối task hoặc task bị hủy trước khi chạy. Một `retainedSlice()` giữ cho task phải được release bởi task/coordinator ngay cả khi task không bao giờ xử lý thành công.

## 13. Kiểm thử bằng EmbeddedChannel: reuse không thay đổi hợp đồng ownership

`EmbeddedChannel` cho phép kiểm tra codec và quyền sở hữu message khi cấp phát output, không cần mở socket thật. Ta có thể gắn một `PooledByteBufAllocator` cho channel thử nghiệm.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PooledEchoServerTest {

    @Test
    void pooledAllocatorVaFramingVanEchoDung() {
        PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
        EmbeddedChannel ch = new EmbeddedChannel();
        ch.config().setAllocator(allocator);
        PooledEchoServer.installPipeline(ch.pipeline());

        try {
            // 4-byte length = 4, payload = "PING".
            ByteBuf half1 = allocator.buffer();
            half1.writeBytes(new byte[] {0, 0, 0});
            ch.writeInbound(half1); // Chuyển ownership vào pipeline.
            assertNull(ch.readOutbound());

            ByteBuf half2 = allocator.buffer();
            half2.writeBytes(new byte[] {4, 'P'});
            ch.writeInbound(half2);
            assertNull(ch.readOutbound());

            ByteBuf half3 = allocator.buffer();
            half3.writeBytes(new byte[] {'I', 'N', 'G'});
            ch.writeInbound(half3);

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals("PING",
                        response.toString(StandardCharsets.UTF_8));
            } finally {
                // readOutbound() trao ownership cho test.
                response.release();
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test xác nhận frame bị chia thành nhiều mảnh vẫn được decoder ghép đúng, output đi qua length encoder, outbound `ByteBuf` do test lấy ra được release. Test **không** xác minh pooled allocator luôn nhanh hơn unpooled, không đo RSS/direct memory và không bảo đảm mọi route lỗi của ứng dụng không leak.

### Kiểm thử allocation và release riêng

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AllocatorLifecycleTest {

    @Test
    void releaseTraQuyenSoHuuNhungKhongBatBuocGiamRss() {
        PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
        ByteBuf buf = allocator.directBuffer(128);

        assertTrue(buf.refCnt() > 0);
        buf.writeInt(123);

        assertTrue(buf.release());
        assertEquals(0, buf.refCnt());

        // KHÔNG assert allocator.metric().usedDirectMemory() == 0:
        // bộ nhớ có thể vẫn được allocator giữ để reuse.
    }
}
~~~

Trong một dự án thực tế, hãy thêm kiểm thử nhánh exceptional, cancellation, shutdown, write failure và kiểm tra leak detection. Không phụ thuộc vào việc lần allocation thứ hai trả **cùng địa chỉ bộ nhớ** như lần đầu: allocator có thể chọn vùng phù hợp khác mà vẫn pooling đúng.

## 14. Khi nào nên điều chỉnh allocator?

Mặc định Netty thường là điểm xuất phát hợp lý; không nên mở rộng hàng chục tham số arena/cache chỉ vì một bài benchmark trên môi trường khác.

Quy trình tuning thực tế:

1. **Xác định workload:** số connection hoạt động, kích thước frame, tần suất allocation, tỷ lệ heap/direct, thời gian buffer bị giữ.
2. **Đo baseline:** throughput, latency, heap/direct, RSS, EventLoop lag, pending outbound và GC.
3. **Kiểm tra correctness trước:** loại trừ leak/giữ buffer quá lâu, hàng đợi vô hạn, decode frame sai giới hạn, blocking trên EventLoop.
4. **Xem allocator metrics:** phân biệt mức mở rộng theo peak với xu hướng tăng bền vững qua tải lặp lại.
5. **Chỉ thay một nhóm tham số mỗi lần:** allocator choice, thread count, cache hoặc buffer sizes theo API của bản Netty đang dùng.
6. **Đo lại cùng workload:** bao gồm burst, steady state, peer chậm, TLS và giai đoạn idle/shutdown.
7. **Kiểm tra tổng memory budget:** heap, direct, metaspace, thread stacks, TLS/native resources và giới hạn container.
8. **Lưu lại cấu hình/điều kiện đo:** tránh dựa trên kết quả không tái lập hoặc cho rằng một tối ưu có lợi cho mọi môi trường.

### Pooling có thể không có lợi khi nào?

Pooling không phải lựa chọn tốt tuyệt đối:

- Process sống rất ngắn, gần như không tái sử dụng buffer.
- Workload có phân bố kích thước rất bất thường, khiến pool giữ memory nhưng khó reuse.
- Hạn mức RAM cực nhỏ, ưu tiên footprint thấp hơn latency cấp phát.
- Bài toán chủ yếu là dữ liệu dạng object/array không đi qua `ByteBufAllocator`.
- Thiết kế hiện tại giữ buffer qua callback quá lâu; pooling chỉ trì hoãn triệu chứng mà không sửa nguyên nhân.

Cần đo đối chứng với unpooled allocator và cẩn thận khác biệt về default direct/heap, JVM warmup, concurrency và chính sách cleanup. Không dùng một vòng `for` đơn giản làm kết luận hiệu năng production.

## 15. Phân biệt memory pooling với memory leak

Một **memory leak** theo nghĩa thực tế là vùng nhớ/tài nguyên lẽ ra đã hết cần thiết nhưng vẫn bị giữ hoặc không trả quyền sở hữu đúng cách. Pooling chủ đích giữ vùng nhớ **đã được trả** để tái sử dụng. Hai tình huống cùng khiến memory tiến trình không giảm ngay, nhưng cách xử lý khác nhau.

~~~text
Mẫu pooling hợp lệ:
  workload tăng -> allocator mở rộng -> request release -> pool giữ
  workload lặp lại -> memory gần mức trước, allocation được reuse

Mẫu nghi ngờ leak hoặc unbounded retention:
  workload A -> memory tăng
  lặp lại A  -> memory tiếp tục tăng
  lặp lại A  -> memory tiếp tục tăng
  không thấy plateau trong điều kiện đã kiểm soát
~~~

Không có quy tắc “cứ tăng qua ba chu kỳ là leak”: cache application, concurrent tasks, kích thước message và native memory cũng có thể thay đổi. Nhưng **không thấy xu hướng ổn định** sau những vòng tải tương đương là tín hiệu đủ để kiểm tra sâu.

### Các lỗi điển hình

| Lỗi | Triệu chứng có thể thấy | Cách sửa |
| --- | --- | --- |
| Quên release buffer sau khi parse | Memory tăng cùng số request | `try/finally`, quy định ownership |
| Retain trong callback async nhưng timeout không cleanup | Memory tăng theo request quá hạn | Cleanup mọi đường success/failure/cancel |
| Release cả parent và view không retained | `IllegalReferenceCountException`, lỗi bất thường | Phân biệt borrowed view và retained view |
| Release outbound ngay sau `writeAndFlush` | Dữ liệu ghi sai hoặc double release | Giao ownership đúng cho Netty |
| Tạo allocator mới mỗi request | Nhiều pool/cache, memory footprint tăng | Dùng allocator dùng chung theo lifecycle |
| Pooling nhưng queue vô hạn | Memory tăng dù ref count từng message đúng | Backpressure và bounded queue |
| Trả về pool nhưng vẫn giữ `byte[]`/NIO view | Use-after-release hoặc dữ liệu bị thay đổi | Copy dữ liệu có ownership riêng |
| Không dừng EventLoop/executor khi shutdown | Tài nguyên tiếp tục tồn tại | Lifecycle coordinator và shutdown có kiểm tra |

**Lưu ý bảo mật:** `release()` không có nghĩa byte trong pooled memory sẽ được xóa sạch. Dữ liệu nhạy cảm không nên bị log hoặc lưu vô hạn trong retained view; cần chính sách giữ/xóa dữ liệu theo mức nhạy cảm và khả năng của stack thực tế.

## 16. Tình huống thiết kế: gateway Netty xử lý dữ liệu IoT

Một gateway có 10.000 kết nối TCP, mỗi thiết bị gửi frame nhị phân liên tục. Ở giờ cao điểm, lượng frame tăng gấp bốn; gateway phải xác thực, ghi vào storage và gửi ACK. Một số thiết bị đọc phản hồi chậm, trong khi giới hạn memory container khá chặt.

Một thiết kế an toàn:

1. **Pipeline:** `SslHandler` (nếu TLS), frame decoder có max length, validation/auth, business handler và outbound encoder.
2. **Allocator:** dùng chung `PooledByteBufAllocator` theo lifecycle server, cấp buffer từ `ctx.alloc()`, không tạo pool mới mỗi request.
3. **Decode:** nhận đủ frame trước khi giải mã; copy DTO nhỏ hoặc retained view có ownership phù hợp nếu offload.
4. **Business:** API async hoặc executor có giới hạn; không chạy JDBC blocking trên `EventLoop`.
5. **ACK:** chỉ tạo khi storage xác nhận theo hợp đồng; `ChannelFuture` ghi thành công không đồng nghĩa storage đã commit hoặc client đã nhận ACK.
6. **Backpressure:** giới hạn in-flight, bật watermark và thực sự ngừng/giảm producer khi child không writable; xử lý reconnect và timeout có idempotency.
7. **Metrics:** theo dõi allocator heap/direct, RSS, heap GC, connection counts, pending writes và memory theo đỉnh tải.
8. **Shutdown:** dừng accept, ngừng tạo việc mới, drain/cancel có deadline, đóng child rồi shutdown boss/worker và executor nghiệp vụ.
9. **Điều tra memory:** nếu RSS không giảm sau burst, đối chiếu với allocator memory và số buffer live; không vội kết luận leak hay mặc định pool luôn vô hại.

### Câu hỏi tự kiểm tra

1. **Pooling giúp giảm chi phí gì?** Chủ yếu giảm chi phí cấp phát và thu hồi backing memory lặp lại bằng cách tái sử dụng vùng nhớ.
2. **`ByteBuf.release()` có buộc RSS giảm ngay không?** Không. Pooled allocator có thể giữ vùng nhớ để phục vụ yêu cầu sau.
3. **Pooling có loại bỏ mọi Java object allocation không?** Không. Vẫn có đối tượng `ByteBuf`, metadata, handler và các object ứng dụng khác.
4. **Pooled đồng nghĩa direct không?** Không; có pooled heap và pooled direct.
5. **`isDirect()` cho biết buffer có thuộc pool không?** Không. Nó phân loại loại storage.
6. **Vì sao tăng worker threads có thể tăng memory footprint?** Tùy allocator, thread cache và các cấu trúc liên quan có thể giữ thêm vùng nhớ.
7. **`usedDirectMemory()` luôn bằng tổng payload ByteBuf đang sống?** Không; cần xem định nghĩa metric và memory dự trữ/quản lý của allocator.
8. **Reference counting đúng có đủ ngăn hết memory không?** Không. Hàng nghìn pending writes hợp lệ vẫn giữ buffer thật.
9. **Một retained slice 10 byte có thể giữ vùng memory lớn không?** Có thể: nó giữ lifetime của backing storage chứa slice.
10. **Pool tự điều tiết khi client đọc chậm không?** Không. Cần watermark, quota và chính sách backpressure.
11. **Có nên tạo `PooledByteBufAllocator` mới trong mỗi `channelRead0()`?** Không. Hãy dùng allocator được quản lý và tái sử dụng theo lifecycle.
12. **Làm sao phân biệt pool giữ memory với leak?** Xem xu hướng qua các chu kỳ tải tương đương, ownership, backlog, allocator metrics và memory toàn process.
13. **Vì sao không gọi `release()` sau khi đã giao buffer vào `writeAndFlush`?** Vì ownership đã chuyển cho outbound Netty; release thêm có thể làm hỏng dữ liệu hoặc double-release.
14. **Tại sao phải đo cả CPU và EventLoop lag khi tuning allocator?** Vì chi phí cấp phát chỉ là một phần; contention, decode, TLS và blocking trong handler cũng ảnh hưởng latency.
15. **Khi nào `UnpooledByteBufAllocator` có thể đáng thử?** Khi đo chứng minh reuse thấp hoặc footprint pooled cache không phù hợp với workload/hạn mức memory.

**Ghi nhớ:** `PooledByteBufAllocator` giảm chi phí bằng cách **tái sử dụng backing memory**. `release()` trả lại quyền sở hữu buffer; allocator có thể **giữ bộ nhớ đã rảnh** thay vì trả ngay về hệ điều hành. Đó là đặc tính hữu ích nhưng phải được giám sát cùng với **live allocations, reference counting, EventLoop, direct memory, queue/in-flight limits và backpressure**. Muốn phân biệt pooling tốt với leak hoặc memory pressure, hãy dựa vào quan sát có ngữ cảnh và phép đo qua nhiều chu kỳ tải, không dựa vào một con số RSS đơn lẻ.
