# Đo direct buffer, cache, queue và tổng byte đang giữ

## Mục tiêu

Một JVM có thể có heap usage thấp nhưng process vẫn tiến gần giới hạn memory của container. Direct buffer, mapped buffer, cache, queue và các request đang xử lý có thể giữ một lượng lớn byte ngoài heap hoặc giữ object graph trong heap. Chỉ nhìn số entry, queue depth hay heap used sẽ bỏ sót nhiều phần của memory footprint.

Đo tài nguyên theo byte giúp trả lời:

- Bao nhiêu byte direct buffer đang được sử dụng?
- Allocator đang giữ lại bao nhiêu capacity để tái sử dụng?
- Cache giữ bao nhiêu dữ liệu và metadata?
- Queue đang giữ bao nhiêu payload đang chờ?
- Bao nhiêu byte đang được các operation in-flight giữ?
- Tổng lượng memory có thể quy cho các nhóm này là bao nhiêu?
- Các con số có bị đếm trùng giữa view, cache, queue và allocator không?

Sau bài học, người học có thể:

- Phân biệt requested, allocated, capacity, in-use và retained bytes.
- Đọc BufferPoolMXBean cho direct và mapped buffer.
- Theo dõi pooled allocator memory và phân biệt active với reserved memory.
- Đo cache theo weight thay vì chỉ đếm entry.
- Đo queue và in-flight payload theo byte.
- Thiết kế byte budget có acquire/release theo lifecycle.
- Tránh cộng trùng ByteBuffer view và shared object graph.
- Đối chiếu JVM metrics với RSS và cgroup memory.
- Xây dashboard, alert và runbook cho memory retention.

Các ví dụ dùng Java/JMX, Linux và pseudocode. Metric cụ thể phụ thuộc JDK, allocator, cache library, queue implementation và container runtime; hãy kiểm tra semantics của phiên bản đang chạy.

## 1. Vì sao cần đo theo byte?

Số lượng object hoặc entry không thể hiện chính xác memory cost. Một cache có 10.000 entry nhỏ có thể nhẹ hơn cache có 500 entry chứa payload lớn. Một queue có 100 task có thể giữ 1 MiB hoặc 1 GiB tùy payload và object graph.

Ví dụ:

| Cấu trúc | Số lượng | Kích thước giữ trung bình | Payload ước tính |
| --- | ---: | ---: | ---: |
| Cache A | 10.000 entries | 1 KiB | 9,77 MiB |
| Cache B | 500 entries | 256 KiB | 125 MiB |
| Queue A | 100 tasks | 4 KiB | 0,39 MiB |
| Queue B | 100 tasks | 2 MiB | 200 MiB |

Count vẫn hữu ích để đo cardinality và overhead per-entry, nhưng phải kết hợp với byte weight để hiểu memory.

## 2. Phân biệt các loại byte

Các metric memory thường có semantics khác nhau:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Requested bytes | Số byte caller yêu cầu |
| Allocated bytes | Số byte allocator thực sự cấp cho allocation |
| Capacity bytes | Dung lượng buffer có thể chứa |
| In-use bytes | Capacity đang được caller hoặc operation giữ |
| Idle/cached bytes | Capacity pool giữ để tái sử dụng |
| Retained bytes | Memory còn được cấu trúc giữ hoặc quản lý |
| Reserved/committed bytes | Memory đã được dành hoặc commit cho một vùng |
| Resident bytes | Trang memory hiện có mặt trong RAM theo cách đo của OS |

Không thay thế các metric này cho nhau. Một pool có thể có in-use thấp nhưng retained capacity cao; process RSS có thể thấp hơn reserved capacity nếu một phần page chưa resident.

## 3. Direct buffer không nằm trong Java heap

Java NIO cho phép tạo direct buffer:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);
~~~

Vùng dữ liệu của direct buffer nằm ngoài Java heap và có thể phù hợp với native I/O. Tuy vậy, direct memory vẫn tiêu thụ memory của process/container.

Direct buffer có thể giảm một số bước copy, nhưng không bảo đảm mọi I/O path đều zero-copy. Chi phí cấp phát, page fault, native allocation và lifecycle cleanup vẫn cần được tính.

Heap buffer và direct buffer có vòng đời khác nhau:

- Heap buffer: object và backing array nằm trong heap, được GC quản lý.
- Direct buffer: object wrapper nằm trong heap nhưng vùng dữ liệu nằm ngoài heap; reclamation do JVM quản lý theo cơ chế nội bộ.
- Pooled direct buffer: allocator có thể giữ lại chunk/page để tái sử dụng sau khi caller trả buffer.

## 4. Đọc BufferPoolMXBean

JVM cung cấp BufferPoolMXBean để quan sát các buffer pool như direct và mapped:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    String name = pool.getName();
    long count = pool.getCount();
    long capacity = pool.getTotalCapacity();
    long memoryUsed = pool.getMemoryUsed();

    System.out.printf(
        "%s count=%d capacity=%d memoryUsed=%d%n",
        name, count, capacity, memoryUsed
    );
}
~~~

Các field chính:

- getCount(): số buffer trong pool.
- getTotalCapacity(): tổng capacity của các buffer.
- getMemoryUsed(): memory JVM ước tính được dùng cho pool.

Một số implementation có thể trả -1 khi không ước lượng được một giá trị. Giữ trạng thái unknown/unavailable riêng; không đổi -1 thành 0 vì điều đó sẽ làm dashboard báo memory bằng 0 một cách sai lệch.

Tên pool thường là direct và mapped trên HotSpot, nhưng không nên hardcode giả định tên hoặc tập pool cho mọi JVM vendor.

## 5. Capacity không đồng nghĩa memory used

getTotalCapacity() cộng capacity của các buffer. getMemoryUsed() là memory JVM ước tính được sử dụng cho pool; hai số có thể khác nhau do alignment, allocation granularity và implementation.

Không diễn giải:

- totalCapacity là RSS chính xác.
- memoryUsed là toàn bộ native memory của process.
- count là số request đang sử dụng buffer.

BufferPoolMXBean quan sát pool do JVM expose. Nó không tự tổng hợp mọi native allocation từ JNI, thư viện C/C++, Netty allocator hoặc memory mapping của ứng dụng.

Đo cả direct và mapped pool, đồng thời đối chiếu native memory và container memory.

## 6. Direct buffer capacity và memory limit

JVM có thể giới hạn direct buffer allocation qua MaxDirectMemorySize:

~~~text
-XX:MaxDirectMemorySize=512m
~~~

Giới hạn này không phải container memory limit. Process còn cần heap, metaspace, code cache, thread stacks, native libraries, mapped memory và các vùng native khác.

Không đặt MaxDirectMemorySize bằng toàn bộ memory limit của container. Chừa headroom cho các vùng khác và xác minh allocator cụ thể có tuân theo giới hạn này hay có native allocation budget riêng.

Khi direct buffer allocation thất bại, JVM có thể ném OutOfMemoryError liên quan direct buffer. Hãy phân biệt lỗi này với Java heap space và container OOM kill.

## 7. Pooled allocator: active và reserved memory

Pooled allocator có thể giữ các chunk/page sau khi caller release buffer để phục vụ lần acquire tiếp theo.

Các khái niệm:

- Active/in-use: capacity đang được caller giữ.
- Pooled/idle: capacity không có caller hiện tại nhưng allocator giữ lại.
- Reserved/allocated: vùng nhớ allocator đã xin từ hệ điều hành hoặc native allocator.
- Unused capacity trong chunk: phần chưa được gán cho allocation hiện tại.

Một pool có thể báo reserved memory cao sau khi traffic giảm nhưng in-use bytes đã thấp. Đây có thể là retention theo thiết kế, không nhất thiết là leak.

Điều quan trọng là có maximum retained capacity, eviction policy và metric phân biệt active với idle.

## 8. Netty allocator metrics

Nếu ứng dụng dùng Netty PooledByteBufAllocator, allocator cung cấp metric qua PooledByteBufAllocatorMetric và các arena metrics. Ví dụ minh họa:

~~~java
PooledByteBufAllocatorMetric metric =
    PooledByteBufAllocator.DEFAULT.metric();

long usedHeap = metric.usedHeapMemory();
long usedDirect = metric.usedDirectMemory();
int heapArenas = metric.numHeapArenas();
int directArenas = metric.numDirectArenas();
int threadLocalCaches = metric.numThreadLocalCaches();
~~~

API metric và tên method cần đối chiếu đúng phiên bản Netty. usedDirectMemory/usedHeapMemory phản ánh memory allocator quản lý theo implementation; không mặc định đó là byte đang được application payload sử dụng.

Để hiểu fragmentation và retention, cần thêm arena/chunk/subpage metrics nếu phiên bản cung cấp, cùng số buffer đang active và allocation/deallocation rate.

## 9. Không nhầm pool retention với leak

| Hiện tượng | In-use | Idle/reserved | Xu hướng sau khi tải giảm |
| --- | --- | --- | --- |
| Pool retention | Giảm | Có thể vẫn cao | Ổn định ở mức cache cap |
| Leak | Tăng hoặc không giảm | Không giải thích được phần tăng | Tiếp tục tăng qua nhiều chu kỳ |
| Allocation churn | Dao động | Có thể tăng/giảm liên tục | Allocation rate cao |
| Fragmentation | Có thể thấp hơn capacity | Capacity phân bổ kém hiệu quả | Memory cao dù requested thấp |

Một pool được cấu hình giữ chunk để reuse có thể không trả memory ngay cho OS. Cần xem in-use, allocator retained, leak detector và memory limit trước khi kết luận.

## 10. Cache cần được đo theo weight

Cache entry count không phản ánh memory khi value có kích thước khác nhau.

Ước lượng cache weight:

\[
W_{\text{cache}} =
\sum_{i=1}^{N}
W(\text{key}_i,\text{value}_i)
\]

Weight có thể bao gồm:

- Key bytes hoặc object estimate.
- Value payload bytes.
- Metadata/entry overhead ước tính.
- Các cấu trúc phụ mà cache sở hữu.

Weight không nhất thiết bằng heap retained size chính xác. Nếu value tham chiếu tới object dùng chung ở nơi khác, cộng toàn bộ object graph vào từng cache entry sẽ đếm trùng.

## 11. Caffeine maximumWeight

Với Caffeine, có thể dùng weigher để giới hạn cache theo trọng số:

~~~java
Cache<String, Payload> cache = Caffeine.newBuilder()
    .maximumWeight(256L * 1024 * 1024)
    .weigher((String key, Payload value) ->
        estimateBytes(key, value))
    .recordStats()
    .build();
~~~

Ví dụ dùng 256 MiB làm maximum weight minh họa. Weigher của Caffeine trả về int cho từng entry; thiết kế phải xử lý entry quá lớn và không để estimate âm hoặc overflow.

Weight là estimate theo model của ứng dụng, không phải heap profiler. MaximumWeight giới hạn tổng weight do cache quản lý theo semantics của thư viện; nó không giới hạn toàn bộ object graph mà cache có thể gián tiếp tham chiếu trong mọi cấu hình.

## 12. TTL không phải memory cap

Expire after write/access kiểm soát tuổi entry nhưng không đảm bảo peak memory thấp:

- Một burst có thể tạo hàng triệu entry trước khi TTL hết.
- Expire after access có thể giữ entry được truy cập liên tục.
- Cleanup có thể diễn ra theo maintenance cycle.
- Một entry mới có thể rất lớn dù tuổi còn ngắn.

Kết hợp:

- Maximum size hoặc maximum weight.
- TTL phù hợp với freshness.
- Admission policy để không cache dữ liệu ít reuse.
- Giới hạn kích thước value.
- Eviction metrics.

Không dựa vào TTL đơn lẻ để bảo vệ container memory.

## 13. Ước lượng cache object graph

Java object có header, alignment, reference và metadata. Payload size không bằng retained heap size.

Ví dụ một cache value giữ:

~~~text
Cache entry
  +-- key String
  +-- value wrapper
  |     +-- byte[] payload
  |     +-- List
  |     |    +-- element objects
  |     +-- Map
  |          +-- nodes and values
  +-- cache node / policy metadata
~~~

Nếu chỉ cân byte[] payload, estimate sẽ thấp hơn retained heap. Dùng heap dump, JOL hoặc profiler phù hợp để hiệu chỉnh model trên workload đại diện.

Nếu nhiều entry tham chiếu chung một object, không cộng object đó như thể mỗi entry sở hữu bản sao riêng. Xác định ownership và shared graph trước khi ước lượng.

## 14. Queue depth không đủ để đo queue memory

Một queue có 1.000 task có thể giữ rất ít hoặc rất nhiều memory. Mỗi task có thể giữ:

- Payload byte array.
- Direct buffer.
- Request/response object.
- Closure và captured variables.
- Trace context.
- Future và callback.
- Reference tới session, connection hoặc cache entry.

Vì vậy, theo dõi cả:

- Queue depth.
- Queue retained bytes.
- Queue age.
- Estimated task weight.
- Rejected task count.

Queue depth giúp hiểu số công việc; queue bytes giúp hiểu memory pressure; queue age giúp hiểu latency và deadline risk.

## 15. Đo queue theo byte

Mỗi task cần một estimate byte weight tại lúc được enqueue. Khi task được dequeue, chuyển accounting từ queued bytes sang in-flight bytes; chỉ giảm total retained bytes khi operation kết thúc và không còn giữ payload.

~~~text
Producer
   |
   | reserve byte budget
   v
Bounded queue
   |  queued bytes
   |
   | dequeue / ownership transfer
   v
In-flight worker
   |  in-flight bytes
   |
   | completion / cleanup
   v
Release byte budget
~~~

Không giảm total retained bytes ngay khi dequeue nếu worker vẫn giữ payload. Việc chuyển từ queue sang worker thay đổi trạng thái ownership, không làm byte biến mất.

## 16. Byte budget cho queue và in-flight work

Một budget đơn giản giới hạn tổng byte đang được queue hoặc worker giữ:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

final class ByteBudget {
    private final long limit;
    private final AtomicLong used = new AtomicLong();

    ByteBudget(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("negative limit");
        }
        this.limit = limit;
    }

    Lease tryAcquire(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("negative bytes");
        }
        while (true) {
            long current = used.get();
            if (bytes > limit - current) {
                return null;
            }
            if (used.compareAndSet(current, current + bytes)) {
                return new Lease(this, bytes);
            }
        }
    }

    private void release(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("negative bytes");
        }
        while (true) {
            long current = used.get();
            if (bytes > current) {
                throw new IllegalStateException("byte budget underflow");
            }
            if (used.compareAndSet(current, current - bytes)) {
                return;
            }
        }
    }

    long usedBytes() {
        return used.get();
    }

    static final class Lease implements AutoCloseable {
        private final ByteBudget budget;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(ByteBudget budget, long bytes) {
            this.budget = budget;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                budget.release(bytes);
            }
        }
    }
}
~~~

Nếu không đủ budget, tryAcquire trả null; nếu thành công, nó trả một Lease chứa đúng số byte đã reserve. Release được giữ private và chỉ Lease có thể gọi. AtomicBoolean giúp close idempotent, tránh một owner đóng cùng lease hai lần rồi trừ nhầm reservation của owner khác.

Chuyển lease cùng ownership của task qua queue và worker; đóng lease khi operation thực sự không còn giữ payload.

Không đóng lease trong caller timeout nếu worker vẫn đang sử dụng dữ liệu. Nếu ownership chuyển sang async callback, callback đó phải chịu trách nhiệm đóng lease.

## 17. Lease và ownership của byte reservation

Ví dụ admission:

~~~java
ByteBudget.Lease lease = budget.tryAcquire(estimatedBytes);
if (lease == null) {
    rejectAsOverloaded();
    return;
}

boolean offered;
try {
    offered = queue.offer(new WorkItem(payload, lease));
} catch (RuntimeException | Error failure) {
    lease.close();
    throw failure;
}
if (!offered) {
    lease.close();
    rejectAsQueueFull();
}
~~~

Worker nhận WorkItem và đóng lease trong finally sau khi xử lý xong, hoặc chuyển lease sang callback nếu công việc bất đồng bộ. Mẫu này cần bảo đảm chỉ một thành phần sở hữu lease tại mỗi thời điểm.

## 18. Admission vào queue có byte budget

Trình tự cơ bản:

1. Validate payload và tính estimated retained bytes.
2. Kiểm tra maximum task count.
3. Reserve byte budget.
4. Enqueue task.
5. Nếu enqueue thất bại, release reservation ngay.
6. Khi worker dequeue, chuyển queued gauge sang in-flight gauge.
7. Khi xử lý xong và payload được thả, giảm in-flight bytes và release lease.

Nếu bước enqueue bị reject sau khi reserve, đóng lease để trả reservation. Nếu worker có thể dequeue ngay khi producer vừa enqueue, cập nhật queue/in-flight gauges bằng một wrapper đồng bộ hoặc một state transition nguyên tử để tránh metric âm hoặc đếm trùng tạm thời.

Queue capacity theo số task và byte budget phải cùng được kiểm tra. Một task rất lớn có thể vượt byte budget dù queue còn slot.

## 19. In-flight request bytes

Payload đang xử lý cũng chiếm memory:

- Request body đã đọc vào heap/direct buffer.
- Decompressed body có thể lớn hơn compressed payload.
- Response buffer.
- Serialization copy.
- TLS/network buffers.
- Các bản sao trong transformation pipeline.

Một request có payload 2 MiB có thể tạm thời giữ nhiều bản sao. Nếu có 100 request đồng thời, peak payload memory có thể lớn hơn nhiều so với 200 MiB.

Ước lượng:

\[
B_{\text{in-flight}} =
\sum_i
N_i \times S_i \times K_i
\]

Trong đó:

- N_i: số request đồng thời của loại i.
- S_i: payload size trung bình hoặc percentile bảo thủ.
- K_i: số bản sao/buffer-equivalent đồng thời.

Dùng max body size, concurrency cap và streaming để kiểm soát peak.

## 20. Streaming và byte accounting

Streaming giảm nhu cầu materialize toàn bộ payload nhưng vẫn cần giới hạn bytes outstanding:

- Chunk đang được đọc.
- Chunk đang được transform.
- Chunk đang chờ downstream.
- Chunk đang được ghi.

Nếu pipeline có nhiều stage, cùng một chunk có thể được giữ bởi nhiều stage. Đếm theo unique backing allocation hoặc theo lease ownership, không cộng mỗi reference như một allocation mới.

Backpressure cần dừng producer khi outstanding bytes đạt budget. Chỉ giới hạn số chunk là chưa đủ nếu chunk size thay đổi.

## 21. Tránh đếm trùng ByteBuffer view

ByteBuffer.slice() và duplicate() tạo view chia sẻ vùng nhớ nền với buffer gốc. Hai view không phải hai allocation độc lập.

~~~java
ByteBuffer parent = ByteBuffer.allocateDirect(4096);
ByteBuffer slice = parent.slice();
ByteBuffer duplicate = parent.duplicate();
~~~

Nếu parent, slice và duplicate đều được tham chiếu, không cộng 4 KiB ba lần khi ước lượng direct memory. Đếm allocation backing một lần; theo dõi số view/owner riêng nếu cần đo lifecycle.

Nếu pool trả backing memory về reuse trong khi view cũ còn được dùng, có thể xảy ra use-after-release hoặc dữ liệu bị ghi đè. Ownership phải bảo đảm mọi view đã hết lifetime trước khi release.

## 22. Netty ByteBuf và reference counting

Netty ByteBuf có reference count và derived views. Một view thông thường có thể chia sẻ reference count với parent; retained view tăng count theo API contract.

Để đo byte đang được giữ:

- Đếm allocation capacity một lần.
- Không cộng thêm capacity cho mỗi slice/duplicate dùng chung memory.
- Giữ lease tới khi reference count/lifecycle cho phép release.
- Theo dõi leak detector và allocator metrics.

Không dùng refCnt() như metric chính xác tổng memory: nó là trạng thái reference của từng buffer, không phải tổng byte và có thể thay đổi đồng thời.

## 23. Tổng hợp retained bytes mà không cộng trùng

Một mô hình tổng hợp:

\[
B_{\text{tracked}} =
B_{\text{direct active}} +
B_{\text{pool idle}} +
B_{\text{cache owned}} +
B_{\text{queue}} +
B_{\text{in-flight}}
\]

Chỉ cộng các nhóm có ownership riêng biệt và không overlap. Ví dụ:

- Nếu queue giữ ByteBuf được cấp từ pool, byte đó đã nằm trong direct active; không cộng lần nữa vào total tracked.
- Queue bytes là một phân loại theo owner/lifecycle, còn allocator active bytes là phân loại theo allocator.
- Nếu cache giữ object có byte[] payload, cache weight là cách phân loại payload heap, nhưng heap used cũng bao gồm nó.

Do đó nên có hai dashboard:

1. **Ownership/accounting view**: byte thuộc cache, queue, request, pool active/idle theo lifecycle.
2. **Process/container view**: heap, direct/mapped, RSS, cgroup memory.

Không cộng tất cả gauge từ hai view thành một con số nếu chúng đo cùng allocation ở các góc nhìn khác nhau.

## 24. Heap retained memory và heap used

Heap used là số byte heap đang được JVM xem là đã sử dụng tại thời điểm đo. Nó không nói rõ object nào giữ memory.

Cache, queue và in-flight request có thể giữ object graph khiến GC không thu hồi được. Để tìm owner:

- Theo dõi cache weight và queue/in-flight byte counters.
- Dùng heap dump khi cần phân tích dominator tree và retained size.
- Dùng JFR allocation events hoặc profiler để xem allocation rate.
- Xác định object graph lớn và reference path tới GC root.

Không cộng cache weight trực tiếp vào heap used để tạo total heap; cache weight là phân loại một phần của heap.

## 25. Direct, mapped và native memory

Process memory có nhiều vùng:

| Vùng | Ví dụ |
| --- | --- |
| Java heap | Object, cache, queue task |
| Direct buffer | ByteBuffer.allocateDirect |
| Mapped memory | FileChannel.map, memory-mapped index |
| Metaspace | Class metadata |
| Code cache | JIT compiled code |
| Thread stacks | Stack của platform threads |
| JNI/native libraries | Native allocation ngoài JVM heap |
| Other runtime memory | GC structures, compiler, JVM internals |

BufferPoolMXBean có thể expose direct và mapped pool nhưng không phải công cụ tổng hợp toàn bộ native memory.

Native Memory Tracking (NMT) của HotSpot có thể hỗ trợ phân loại một số native memory:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Sau khi bật từ lúc JVM khởi động, có thể dùng jcmd VM.native_memory summary hoặc baseline/diff tùy phiên bản. NMT có overhead và không bao quát mọi allocation của thư viện native bên ngoài JVM.

## 26. RSS và cgroup memory

RSS phản ánh resident pages của process theo cách OS báo cáo. Cgroup memory usage có thể bao gồm anonymous memory, file cache, shared memory và các loại charge khác tùy kernel/cgroup version.

Trong cgroup v2:

- memory.current: memory hiện đang được charge cho cgroup.
- memory.max: hard limit nếu có.
- memory.high: ngưỡng pressure/throttling reclaim.
- memory.stat: phân rã các loại memory.
- memory.events: sự kiện high/max/oom.
- memory.pressure: PSI memory pressure nếu được expose.

Không coi RSS của JVM bằng cgroup memory.current. Shared pages, page cache, tmpfs và memory của process khác trong cgroup có thể làm hai số khác nhau.

## 27. Tổng memory budget của container

Một mô hình budget:

\[
B_{\text{container}} =
B_{\text{heap}} +
B_{\text{direct}} +
B_{\text{mapped}} +
B_{\text{stacks}} +
B_{\text{metaspace/code}} +
B_{\text{native}} +
B_{\text{file/shmem}} +
B_{\text{headroom}}
\]

Đây là mô hình hoạch định, không phải phép cộng chính xác từ metric runtime. Một số vùng overlap hoặc được accounting khác nhau; cần hiệu chỉnh với cgroup memory.stat và profiler.

Heap max không được đặt bằng container memory limit. Chừa headroom cho direct/mapped, thread stack, metaspace, native libraries và file/shmem.

## 28. Queue memory và container OOM

Một queue vô hạn có thể giữ request context, payload và object graph. Heap dump có thể cho thấy hàng triệu task hoặc closure đang được giữ bởi queue.

Ngay cả queue count bounded, payload size có thể không bounded. Cần:

- Max queue item count.
- Max retained bytes.
- Max payload size.
- Max queue age.
- Admission/rejection policy.
- Cleanup khi cancel hoặc hết deadline.

Nếu queue chứa direct buffer, memory có thể tăng ngoài heap. Theo dõi cả queue ownership bytes và direct allocator metrics, nhưng tránh cộng trùng backing allocation trong tổng accounting.

## 29. Cache memory và eviction

Cache cần có:

- Maximum size hoặc maximum weight.
- TTL/TTI phù hợp freshness.
- Admission policy.
- Eviction policy.
- Hit/miss/eviction metrics.
- Ước lượng weight và giới hạn value size.

Cache hit rate cao không chứng minh cache hiệu quả nếu weight quá lớn hoặc eviction gây churn. Đo cả memory saved/latency benefit và retained bytes.

Khi tải giảm, cache có thể giữ memory tới maximum weight hoặc expiry. Đó là retention có chủ đích nếu nằm trong budget; nếu cache weight tiếp tục tăng qua cap, kiểm tra weigher và cache implementation.

## 30. Direct buffer pool và cache interaction

Cache có thể giữ ByteBuffer hoặc ByteBuf. Khi đó cache entry giữ reference tới buffer và ngăn buffer được release hoặc trả về pool.

Rủi ro:

- Cache giữ direct buffer lâu hơn dự kiến.
- Eviction không gọi release nếu cache lifecycle không có cleanup hook.
- Buffer bị release nhưng cache vẫn giữ reference.
- Cache và allocator cùng báo memory, dẫn tới cộng trùng.

Nếu cache sở hữu reference-counted ByteBuf, eviction/removal phải release đúng reference theo contract. Với direct ByteBuffer chuẩn, không có release API tường minh; cần cân nhắc có nên cache backing object hay dùng allocator có lifecycle rõ.

## 31. Đo allocation rate và retention

Một snapshot cho biết mức hiện tại; rate cho biết xu hướng:

- Direct buffer allocation count/bytes per second.
- Deallocation/release rate.
- Cache insert/evict rate.
- Queue admitted/completed bytes per second.
- In-flight bytes growth.
- Pool reserved capacity growth.

Nếu allocation rate cao nhưng in-use ổn định, có thể là churn. Nếu in-use/retained tăng đều qua nhiều chu kỳ và không giảm sau khi tải hạ, điều tra leak hoặc cache growth.

So sánh trước, trong và sau tải; chạy soak test để xem memory plateau hay tiếp tục tăng.

## 32. Metrics cần thu thập

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| direct_buffer_capacity_bytes | Gauge | Capacity của direct buffer pool |
| direct_buffer_memory_used_bytes | Gauge | Memory JVM báo cho direct pool |
| mapped_buffer_capacity_bytes | Gauge | Capacity mapped buffer |
| mapped_buffer_memory_used_bytes | Gauge | Memory JVM báo cho mapped pool |
| allocator_active_bytes | Gauge | Buffer capacity đang active |
| allocator_reserved_bytes | Gauge | Memory allocator giữ/cấp |
| allocator_allocations_total | Counter | Tổng allocation |
| allocator_deallocations_total | Counter | Tổng deallocation |
| cache_weight_bytes | Gauge | Weight cache đang giữ |
| cache_entries | Gauge | Số entry |
| cache_evictions_total | Counter | Số eviction |
| queue_retained_bytes | Gauge | Byte queue đang giữ |
| in_flight_payload_bytes | Gauge | Byte payload đang xử lý |
| retained_work_bytes | Gauge | Tổng byte theo ownership model |
| cgroup_memory_current_bytes | Gauge | Memory cgroup đang charge |
| process_resident_memory_bytes | Gauge | RSS process |

Tên metric là gợi ý. Định nghĩa và đơn vị phải ổn định, đặc biệt khi đổi allocator hoặc exporter.

## 33. Metric cardinality và aggregation

Không tạo metric theo raw request ID, session ID, URL đầy đủ hoặc arbitrary cache key. Mỗi key mới có thể tạo time series mới và chính hệ thống monitoring trở thành nguồn memory growth.

Aggregate theo:

- Pool name.
- Cache name.
- Queue name.
- Workload class.
- Dependency name.
- Buffer type (direct/mapped/heap).
- Outcome.

Nếu cần tìm entry lớn, dùng top-N có giới hạn, sampled log hoặc profiler. Không biến mọi cache key thành label.

## 34. Dashboard memory ownership

Dashboard nên có các panel:

1. Direct/mapped buffer capacity và memory used.
2. Allocator active và reserved bytes.
3. Cache weight, entry count, hit/miss và eviction.
4. Queue count, retained bytes và oldest age.
5. In-flight payload bytes và request concurrency.
6. Heap used/committed và allocation rate.
7. RSS và cgroup memory.current/max/high.
8. Container memory headroom và growth rate.

Đặt các panel theo cùng timeline để biết memory tăng ở đâu trước. Ví dụ queue bytes tăng trước heap, hoặc direct pool reserved tăng sau traffic burst rồi giữ ổn định.

## 35. Alert theo budget và time-to-limit

Không chỉ alert khi một gauge vượt phần trăm cố định. Kết hợp:

- Utilization so với budget.
- Growth rate trong cửa sổ.
- Time-to-limit ước tính.
- OOM/eviction/rejection events.
- SLO impact.

Ước lượng:

\[
T_{\text{to limit}} =
\frac{B_{\text{limit}} - B_{\text{used}}}
{R_{\text{growth}}}
\]

Chỉ dùng khi growth rate dương và tương đối ổn định. Đây là ước lượng để cảnh báo sớm, không phải dự báo chính xác khi workload thay đổi.

Alert ví dụ:

- Direct memory tăng liên tục và headroom giảm.
- Cache weight chạm maximum và eviction tăng mạnh.
- Queue retained bytes tăng cùng oldest age.
- In-flight bytes tăng nhưng completion rate giảm.
- Cgroup memory.current tiến gần memory.max.
- memory.events báo high/max/oom.

## 36. Runbook khi direct memory tăng

1. Xác định direct, mapped hay native memory đang tăng.
2. Đọc BufferPoolMXBean count/capacity/memoryUsed.
3. Đọc allocator active/reserved metrics nếu dùng Netty hoặc pool khác.
4. So sánh in-use với idle/retained capacity.
5. Kiểm tra số request/stream và in-flight payload bytes.
6. Kiểm tra buffer release/reference-count lifecycle.
7. Tìm cache hoặc queue đang giữ buffer reference.
8. Kiểm tra direct memory limit và cgroup headroom.
9. Dùng NMT/JFR/profiler khi cần xác định allocation source.
10. Xác minh memory plateau sau khi tải giảm.

Không kết luận leak chỉ vì direct memory không giảm ngay; pool có thể giữ capacity để reuse.

## 37. Runbook khi cache hoặc queue bytes tăng

1. Xác định cache/queue nào tăng.
2. So sánh entry count với weight/retained bytes.
3. Xem size distribution của value/task.
4. Kiểm tra maximum weight, queue byte budget và payload limit.
5. Kiểm tra TTL, eviction và admission policy.
6. Tìm task hết deadline hoặc consumer chậm.
7. Kiểm tra producer/consumer rate và queue age.
8. Kiểm tra cache giữ shared object hoặc direct buffer.
9. Xác nhận cleanup khi cancel, reject và exception.
10. Giảm admission hoặc shed work nếu memory headroom thấp.

Không tăng queue capacity chỉ để giảm rejection. Queue lớn hơn có thể làm heap/direct retention và latency xấu hơn.

## 38. Kiểm thử memory accounting

Kiểm thử cần bao gồm:

- Direct buffer allocate/release và pool reuse.
- ByteBuffer slice/duplicate không bị đếm trùng.
- Netty retained view release đúng một lần.
- Cache weight phản ánh payload size distribution.
- Cache eviction giải phóng reference-counted resource đúng contract.
- Queue byte budget từ chối task vượt cap.
- Reservation được rollback khi enqueue thất bại.
- Queue-to-in-flight transition không giảm total retained bytes sớm.
- Cancellation/timeout không release lease khi worker còn dùng payload.
- Streaming giữ outstanding bytes trong budget.
- Container memory accounting được đối chiếu với RSS và cgroup.
- Soak test cho thấy memory plateau sau peak.

Đối chiếu byte counters của ứng dụng với profiler/heap dump và allocator metrics. Sai lệch có thể đến từ metadata, object overhead, shared pages hoặc estimate model; ghi rõ sai số thay vì giả vờ có một con số chính xác tuyệt đối.

## 39. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đo heap used | Bỏ sót direct/mapped/native | Đọc buffer pools và cgroup |
| Chỉ đo queue depth | Không biết payload bytes | Theo dõi weighted queue bytes |
| Chỉ đếm cache entry | Bỏ sót value lớn | Maximum weight và size distribution |
| Coi totalCapacity là RSS | So sánh sai semantics | Tách capacity, memoryUsed và resident |
| Coi pool reserved là leak | Kết luận sai khi allocator giữ cache | So sánh active với idle/reserved |
| Cộng queue bytes với allocator active bytes | Đếm trùng cùng ByteBuf | Dùng ownership view và process view riêng |
| Cộng mỗi ByteBuffer slice như allocation mới | Phóng đại direct memory | Đếm backing allocation một lần |
| TTL là memory cap | Burst tạo peak không giới hạn | Maximum size/weight và admission |
| Release byte budget khi dequeue | Bỏ sót in-flight payload | Release khi operation kết thúc |
| Timeout caller là release resource | Worker vẫn dùng buffer | Gắn lease với actual completion |
| Cache giữ ByteBuf mà không release khi eviction | Direct memory leak | Cleanup hook theo ownership contract |
| Dùng raw key làm metric label | Monitoring cardinality tăng | Aggregate label và top-N bounded |

## 40. Checklist đo direct buffer, cache, queue và tổng byte đang giữ

- [ ] Đã phân biệt requested, allocated, capacity, in-use, idle và retained bytes.
- [ ] Đọc BufferPoolMXBean direct và mapped pool.
- [ ] Không coi BufferPoolMXBean là toàn bộ native memory.
- [ ] Theo dõi allocator active và reserved memory riêng.
- [ ] Có maximum direct/pooled memory phù hợp container budget.
- [ ] Cache có maximum weight hoặc size cùng TTL.
- [ ] Weigher được hiệu chỉnh với object graph thực tế.
- [ ] Queue có cả count cap và byte budget.
- [ ] In-flight payload bytes được theo dõi tới completion.
- [ ] Reservation được rollback khi enqueue thất bại.
- [ ] Lease release idempotent và gắn đúng owner.
- [ ] ByteBuffer views không bị đếm như allocation riêng.
- [ ] Netty ByteBuf retain/release và eviction cleanup đúng contract.
- [ ] Tránh cộng trùng queue/cache ownership với allocator/process memory.
- [ ] Theo dõi heap, direct, mapped, RSS và cgroup memory.
- [ ] Đo allocation/release rate và retention sau peak.
- [ ] Metrics label có cardinality thấp.
- [ ] Alert có utilization, growth rate, time-to-limit và OOM events.
- [ ] Có runbook cho direct memory, cache weight và queue bytes.
- [ ] Load/soak test xác nhận memory plateau và headroom.

Đo direct buffer, cache, queue và tổng byte đang giữ cần kết hợp ownership accounting với JVM và OS metrics. BufferPoolMXBean cho biết count, capacity và memory used của các pool JVM expose; allocator riêng cần metric active/reserved; cache cần weight; queue và request cần byte budget theo lifecycle. Khi task chuyển từ queue sang in-flight, byte vẫn được giữ và chỉ được release khi operation thực sự hoàn tất. Tránh cộng trùng shared ByteBuffer views hoặc cùng allocation qua nhiều dashboard. Cuối cùng, đối chiếu heap/direct/mapped với RSS và cgroup memory, đặt hard caps cho cache/queue, và alert theo headroom cùng growth rate để phát hiện memory pressure trước khi OOM.
