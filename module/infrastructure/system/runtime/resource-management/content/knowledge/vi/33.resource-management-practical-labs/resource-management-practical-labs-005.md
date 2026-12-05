# Giới hạn direct buffer và xác minh release trên đường lỗi

Direct buffer giúp Java I/O làm việc với native memory mà không phải luôn copy dữ liệu qua heap buffer. Đổi lại, direct memory nằm ngoài heap, có thể có giới hạn riêng và làm container chạm memory limit dù heap vẫn còn headroom. Ứng dụng có thể cấp phát đúng nhưng giữ buffer quá lâu trong queue, trả lease thiếu ở nhánh exception, hoặc tiếp tục dùng buffer sau khi đã trả về pool.

Lab này xây dựng một direct buffer pool có capacity cố định, giới hạn số buffer và tổng byte được giữ. Mỗi lần acquire trả về một lease; borrower phải đóng lease trong mọi đường đi. Bài thực hành xác minh lease được trả về khi xử lý thành công, ném exception, hết capacity hoặc shutdown. Đồng thời dùng BufferPoolMXBean để quan sát direct memory và phân biệt **trả lease về pool** với **giải phóng native allocation**.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm của lab là quản lý direct buffer theo ownership, giới hạn capacity, và chứng minh cleanup vẫn xảy ra trên các nhánh lỗi.

## 1. Mục tiêu và kết quả cần đạt

Sau lab, người học có thể:

1. Phân biệt heap memory, direct memory và container memory.
2. Đặt giới hạn direct memory ở JVM và budget riêng ở ứng dụng.
3. Tạo pool có số buffer và tổng capacity cố định.
4. Mô hình hóa ownership bằng lease và AutoCloseable.
5. Trả buffer đúng một lần trên success, exception và rejection.
6. Ngăn pool đóng khi vẫn còn borrower đang giữ lease.
7. Đo direct buffer count, total capacity và memory used.
8. Xác minh release logic mà không giả định GC giải phóng native memory ngay.

**Kết quả mong đợi:** sau mỗi nhánh hoàn tất hoặc thất bại, leasedCount trở về 0 và availableCount trở về capacity của pool. Khi pool còn mở, tổng direct capacity được giữ ổn định ở mức đã cấu hình.

## 2. Mô hình tài nguyên và giới hạn

Một ByteBuffer.allocateDirect() cấp phát vùng nhớ ngoài heap. Object ByteBuffer vẫn là Java object trên heap, nhưng vùng dữ liệu của nó nằm trong native memory.

Có ba lớp giới hạn cần phân biệt:

| Lớp | Cơ chế | Ý nghĩa |
|---|---|---|
| JVM | -XX:MaxDirectMemorySize | Giới hạn cho direct buffer allocation do JVM quản lý |
| Application | Pool capacity/byte budget | Giới hạn phần direct buffer mà workload này được phép giữ |
| Container/OS | cgroup memory limit, process/native limits | Giới hạn tổng memory process/container có thể tiêu thụ |

Không đặt MaxDirectMemorySize bằng toàn bộ container memory. Process còn cần heap, metaspace, thread stack, code cache, native library, mapped memory, socket buffer và các khoản chi phí khác.

### 2.1. Ví dụ chia ngân sách

Giả sử container có memory limit 1 GiB:

| Khoản mục | Ngân sách ví dụ |
|---|---:|
| Heap tối đa | 512 MiB |
| Direct memory tối đa | 128 MiB |
| Metaspace, code cache và JVM native | 96 MiB |
| Thread stack và native runtime | 64 MiB |
| Native library, socket và phần khác | 64 MiB |
| Headroom cho page cache, dao động và safety margin | 160 MiB |
| **Tổng** | **1.024 MiB** |

Đây là ví dụ capacity plan, không phải công thức sizing dùng chung. Phải đo working set thật dưới tải, bao gồm RSS/cgroup memory, GC, thread count, direct buffer và native allocation. Không cộng heap/RSS/cgroup metrics như các khoản độc lập nếu chúng đang đo cùng một vùng nhớ.

Với budget direct 128 MiB, có thể dành 64 MiB cho pool này, 32 MiB cho các client/library khác và giữ 32 MiB dự phòng. JVM cap vẫn là giới hạn tổng; app pool phải nằm dưới cap để phần còn lại của process có headroom.

### 2.2. JVM cap

Ví dụ khởi chạy:

~~~bash
java -Xms256m -Xmx512m -XX:MaxDirectMemorySize=128m -jar app.jar
~~~

MaxDirectMemorySize giới hạn tổng direct buffer memory theo cơ chế JVM. Khi vượt giới hạn, cấp phát có thể thất bại với OutOfMemoryError liên quan tới direct buffer memory. Không dùng việc cố cấp phát tới OOM làm bài kiểm thử thông thường; hãy kiểm tra admission/pool limit trước khi tới hard cap.

JVM cap không thay thế app-level budget. Nếu nhiều component cùng allocate direct buffer, một component có thể tiêu hết budget chung. Pool giới hạn workload thuộc quyền quản lý của nó; cần phân bổ quota giữa các component và theo dõi direct memory toàn process.

## 3. Direct buffer không có close contract phổ quát

ByteBuffer.allocateDirect() trả về ByteBuffer, nhưng ByteBuffer không triển khai AutoCloseable và không có API public close()/release() để deterministic free native memory.

Các thao tác sau không giải phóng native allocation:

- clear() chỉ reset position/limit/mark.
- flip() đổi trạng thái đọc/ghi.
- compact() di chuyển phần dữ liệu còn lại.
- Gán biến về null chỉ bỏ một reference.
- System.gc() chỉ gợi ý GC; không phải cam kết giải phóng ngay.

Trong lab, pool giữ trước một số direct buffer và tái sử dụng chúng. Lease.close() trả buffer về pool; đó là **release quyền mượn**, không phải free native memory. Khi pool đóng và bỏ toàn bộ reference, direct memory mới trở thành eligible cho cleanup theo JVM implementation/GC. Không assert rằng BufferPoolMXBean giảm ngay sau pool.close().

Nếu cần native memory lifetime deterministic, cân nhắc Foreign Function & Memory API với Arena/MemorySegment trên JDK hỗ trợ. Nếu dùng thư viện reference-counted như Netty, phải tuân thủ retain()/release() theo ownership reference của thư viện. Không gọi internal cleaner bằng reflection để thay thế lifecycle contract.

## 4. Thiết kế pool cố định

Lab dùng pool đơn giản với các thuộc tính:

- Số buffer cố định.
- Mỗi buffer có capacity cố định.
- Tổng capacity được tính trước: bufferCount × bufferSize.
- acquire(timeout) chờ tối đa một khoảng thời gian hữu hạn.
- Hết buffer thì reject thay vì allocate thêm vô hạn.
- Mỗi lease chỉ được trả một lần.
- Pool không đóng khi còn lease đang hoạt động.
- Sau khi pool đóng, không nhận lease mới.

Ví dụ cấu hình: 32 buffer × 1 MiB = 32 MiB direct capacity. Nếu cần buffer lớn/nhỏ khác nhau, dùng size class riêng hoặc weighted byte budget; tránh một queue chứa kích thước tùy ý mà không tính tổng byte.

Pool preallocate toàn bộ buffer khi khởi tạo. Nếu cấu hình pool quá lớn hoặc JVM đã dùng gần hết direct-memory cap, constructor có thể thất bại trong lúc cấp phát; pool chưa được tạo hoàn chỉnh và các buffer đã tạo một phần chỉ có thể được cleanup theo JVM sau khi reference không còn. Chọn budget có headroom và khởi tạo pool theo capacity đã kiểm chứng, không dùng OOM như cơ chế admission.

### 4.1. Implement DirectBufferPool

~~~java
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DirectBufferPool implements AutoCloseable {
    private final ArrayBlockingQueue<ByteBuffer> available;
    private final int bufferCount;
    private final int bufferSize;
    private int leased;
    private boolean closed;

    public DirectBufferPool(int bufferCount, int bufferSize) {
        if (bufferCount <= 0 || bufferSize <= 0) {
            throw new IllegalArgumentException(
                    "bufferCount and bufferSize must be positive");
        }
        this.available = new ArrayBlockingQueue<>(bufferCount);
        this.bufferCount = bufferCount;
        this.bufferSize = bufferSize;
        for (int i = 0; i < bufferCount; i++) {
            available.add(ByteBuffer.allocateDirect(bufferSize));
        }
    }

    public Lease acquire(Duration timeout) throws InterruptedException {
        Objects.requireNonNull(timeout, "timeout");
        if (timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must not be negative");
        }

        synchronized (this) {
            ensureOpen();
        }

        ByteBuffer buffer = available.poll(
                timeout.toNanos(), TimeUnit.NANOSECONDS);
        if (buffer == null) {
            synchronized (this) {
                ensureOpen();
            }
            throw new RejectedExecutionException(
                    "Direct buffer pool is exhausted");
        }

        synchronized (this) {
            ensureOpen();
            leased++;
        }
        buffer.clear();
        return new Lease(this, buffer);
    }

    private synchronized void release(ByteBuffer buffer) {
        if (leased <= 0) {
            throw new IllegalStateException("No outstanding lease");
        }
        leased--;
        buffer.clear();
        if (!closed && !available.offer(buffer)) {
            throw new IllegalStateException(
                    "Pool invariant violated: no slot for returned buffer");
        }
    }

    public int availableCount() {
        return available.size();
    }

    public synchronized int leasedCount() {
        return leased;
    }

    public int bufferSize() {
        return bufferSize;
    }

    public long configuredCapacityBytes() {
        return (long) bufferCount * bufferSize;
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Direct buffer pool is closed");
        }
    }

    @Override
    public synchronized void close() {
        if (closed) {
            return;
        }
        if (leased != 0) {
            throw new IllegalStateException(
                    "Cannot close pool while leases are outstanding: " + leased);
        }
        closed = true;
        available.clear();
    }

    public static final class Lease implements AutoCloseable {
        private final DirectBufferPool owner;
        private final ByteBuffer buffer;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(DirectBufferPool owner, ByteBuffer buffer) {
            this.owner = owner;
            this.buffer = buffer;
        }

        public ByteBuffer buffer() {
            if (released.get()) {
                throw new IllegalStateException("Lease has been released");
            }
            return buffer;
        }

        @Override
        public void close() {
            if (released.compareAndSet(false, true)) {
                owner.release(buffer);
            }
        }
    }
}
~~~

### 4.2. Đọc các invariant trong code

| Invariant | Cách được bảo vệ |
|---|---|
| Không allocate thêm khi pool cạn | acquire chỉ lấy từ bounded queue |
| Không vượt số buffer cấu hình | Queue capacity bằng số buffer đã preallocate |
| Mỗi lease release tối đa một lần | AtomicBoolean.compareAndSet trong Lease.close() |
| Pool không đóng khi borrower còn giữ buffer | close kiểm tra leased == 0 |
| Không cấp lease sau close | ensureOpen trước và sau khi poll |
| Buffer được reset khi tái sử dụng | clear() trong acquire và release |
| Không giữ buffer khi pool đóng thành công | available.clear() bỏ reference khỏi queue |

Pool này là ví dụ học tập. Lease được thiết kế cho một borrower tại một thời điểm; không dùng cùng lease đồng thời ở nhiều thread và không giữ ByteBuffer sau khi lease đã đóng. Nếu caller giữ một reference tới buffer sau Lease.close(), pool không thể ngăn caller tiếp tục truy cập vùng nhớ đang được borrower khác sử dụng. Encapsulation và ownership contract phải được tuân thủ.

### 4.3. Vì sao capacityBytes() không đọc queue size đơn thuần?

Khi buffer đang được mượn, nó không nằm trong available. Tổng capacity của pool phải tính cả buffer available và buffer leased. Vì pool cố định, capacity được cấp phát lúc tạo pool không đổi trong thời gian pool sống:

\[
\text{poolCapacityBytes}=\text{bufferCount}\times\text{bufferSize}
\]

Method configuredCapacityBytes() trả về capacity đã cấu hình, không phải số byte đang leased. Vì pool cố định, giá trị này không đổi trong thời gian pool sống và vẫn là metadata cấu hình sau khi pool đóng. Nếu cần đo byte đang được borrower giữ, dùng leasedCount() * bufferSize; không dùng metric này thay cho BufferPoolMXBean vì nó chỉ đo capacity thuộc pool của ứng dụng.

Lưu ý: buffer.clear() không xóa dữ liệu cũ. Nếu buffer từng chứa credential, token hoặc payload nhạy cảm, owner cần zero vùng dữ liệu trước khi trả buffer về pool theo policy bảo mật. Zeroing toàn bộ capacity có chi phí CPU; cân nhắc kích thước, threat model và việc có thể tránh lưu dữ liệu nhạy cảm trong direct buffer hay không.

## 5. Dùng lease bằng try-with-resources

Borrower phải đóng lease dù xử lý thành công hay ném exception:

~~~java
try (DirectBufferPool.Lease lease =
             pool.acquire(Duration.ofMillis(100))) {
    ByteBuffer buffer = lease.buffer();
    buffer.put(payload);
    buffer.flip();
    writeToChannel(buffer);
}
~~~

Khi block kết thúc, Lease.close() trả buffer về pool. Nếu writeToChannel ném IOException, Java vẫn gọi close. Đây là đường cleanup cần được xác minh trong lab.

Không đóng pool trong request scope. Request chỉ đóng lease. Application lifecycle owner mới đóng pool sau khi đã dừng admission và chờ tất cả borrower trả lease.

## 6. Xác minh release trên đường exception

Đây là bài kiểm tra quan trọng nhất. Ta cố ý ném exception sau khi acquire và ghi dữ liệu vào buffer:

~~~java
@Test
void returnsBufferWhenProcessingFails() throws Exception {
    try (DirectBufferPool pool = new DirectBufferPool(1, 1024)) {
        assertEquals(1, pool.availableCount());
        assertEquals(0, pool.leasedCount());

        assertThrows(IllegalStateException.class, () -> {
            try (DirectBufferPool.Lease lease =
                         pool.acquire(Duration.ofMillis(50))) {
                lease.buffer().put((byte) 7);
                throw new IllegalStateException("simulated processing failure");
            }
        });

        assertEquals(1, pool.availableCount());
        assertEquals(0, pool.leasedCount());
    }
}
~~~

Kết quả cần thấy:

- Exception từ xử lý được truyền ra ngoài.
- try-with-resources vẫn gọi Lease.close().
- leasedCount giảm từ 1 về 0.
- availableCount tăng lại thành 1.
- Pool có thể được đóng bình thường sau khi lease đã trả.

Test này xác minh ownership lease được trả trong nhánh lỗi. Nó không chứng minh native allocation đã được free; pool vẫn giữ buffer để tái sử dụng.

Các snippet test dùng JUnit Jupiter 5 và static imports cho assertEquals/assertThrows. Chạy test trong project lab với dependency JUnit đã cấu hình; không dùng test cấp phát tới hard OOM.

### 6.1. Xác minh lease không release hai lần

~~~java
@Test
void closingLeaseTwiceDoesNotReturnTwoBuffers() throws Exception {
    try (DirectBufferPool pool = new DirectBufferPool(1, 1024)) {
        DirectBufferPool.Lease lease =
                pool.acquire(Duration.ofMillis(50));

        lease.close();
        lease.close();

        assertEquals(0, pool.leasedCount());
        assertEquals(1, pool.availableCount());
    }
}
~~~

Nếu close() bị gọi hai lần, chỉ lần đầu chuyển trạng thái ownership và trả buffer. Lần sau là no-op. Đây là tính idempotent của lease wrapper; không nên suy rộng rằng mọi pool/client API đều có close semantics như vậy.

### 6.2. Xác minh buffer không được dùng sau release

~~~java
@Test
void leaseRejectsAccessAfterClose() throws Exception {
    try (DirectBufferPool pool = new DirectBufferPool(1, 1024)) {
        DirectBufferPool.Lease lease =
                pool.acquire(Duration.ofMillis(50));
        lease.close();

        assertThrows(IllegalStateException.class, lease::buffer);
        assertEquals(1, pool.availableCount());
    }
}
~~~

Guard này chặn truy cập qua lease.buffer() sau close. Nó không thể thu hồi những raw ByteBuffer reference mà caller đã lấy trước đó. Vì vậy không lưu raw reference vượt khỏi scope lease và không chia sẻ lease cho thread khác nếu không có protocol đồng bộ rõ ràng.

## 7. Xác minh pool limit và rejection

Pool chỉ có một buffer. Giữ lease đầu tiên rồi yêu cầu lease thứ hai với timeout ngắn:

~~~java
@Test
void rejectsWhenAllBuffersAreLeased() throws Exception {
    try (DirectBufferPool pool = new DirectBufferPool(1, 1024);
         DirectBufferPool.Lease first =
                 pool.acquire(Duration.ofMillis(50))) {

        assertEquals(0, pool.availableCount());
        assertEquals(1, pool.leasedCount());

        assertThrows(RejectedExecutionException.class,
                () -> pool.acquire(Duration.ofMillis(20)));

        assertEquals(1, pool.leasedCount());
    }
}
~~~

Kết quả cần thấy:

- Pool không allocate buffer thứ hai.
- Request acquire thứ hai chờ tối đa timeout rồi bị reject.
- Lease thứ nhất vẫn thuộc borrower đầu tiên.
- Khi try-with-resources đóng lease đầu tiên, buffer trở lại available.

Không biến timeout acquire thành queue chờ vô hạn. Nếu workload cần chờ lâu, phải có deadline tổng, queue bound và metric pending borrower.

### 7.1. Pool không đóng khi còn lease

~~~java
@Test
void poolCannotCloseWithOutstandingLease() throws Exception {
    DirectBufferPool pool = new DirectBufferPool(1, 1024);
    DirectBufferPool.Lease lease =
            pool.acquire(Duration.ofMillis(50));

    assertThrows(IllegalStateException.class, pool::close);
    assertEquals(1, pool.leasedCount());

    lease.close();
    pool.close();
    assertEquals(0, pool.availableCount());
}
~~~

Lần close đầu thất bại có chủ đích và pool vẫn mở. Sau khi borrower trả lease, owner đóng pool; queue bị clear và không còn buffer available. Direct allocation lúc này trở thành eligible cho cleanup của JVM khi không còn reference, nhưng thời điểm native memory được trả cho OS không được bảo đảm ngay.

## 8. Release khi xử lý I/O thất bại

Trong code thực, exception thường đến từ file/socket/channel thay vì một lệnh throw nhân tạo:

~~~java
void copyPayload(
        DirectBufferPool pool,
        ReadableByteChannel source,
        WritableByteChannel target) throws IOException, InterruptedException {

    try (DirectBufferPool.Lease lease =
                 pool.acquire(Duration.ofMillis(100))) {
        ByteBuffer buffer = lease.buffer();
        int read;
        while ((read = source.read(buffer)) >= 0) {
            if (read == 0) {
                continue;
            }
            buffer.flip();
            while (buffer.hasRemaining()) {
                target.write(buffer);
            }
            buffer.clear();
        }
    }
}
~~~

Nếu source.read() hoặc target.write() ném IOException, lease vẫn được đóng. Với non-blocking channel, cả read và write đều có thể trả 0; code thực tế phải chờ readiness bằng Selector (OP_READ/OP_WRITE), áp dụng deadline và tiếp tục khi channel sẵn sàng thay vì quay vòng busy loop. Không giữ lease trong lúc chờ I/O không giới hạn nếu điều đó làm cạn pool.

### 8.1. Đường lỗi cần kiểm tra

| Đường đi | Kỳ vọng về lease |
|---|---|
| Xử lý thành công | Trả về pool |
| Encode/decode ném exception | Trả về pool |
| Source read lỗi | Trả về pool |
| Target write lỗi | Trả về pool |
| Acquire timeout | Không tạo lease, không tăng leased |
| Acquire bị interrupt | Không tạo lease; interrupt được xử lý theo policy |
| Executor reject trước khi task nhận ownership | Producer trả lease |
| Task cancel trước khi bắt đầu | Coordinator cleanup resource của task |
| Task cancel khi đang chạy | Consumer trả lease sau actual termination |
| Shutdown | Owner chờ borrower trả lease trước khi đóng pool |

Nếu task nhận ownership của lease khi submit thành công, producer không được đóng lease thêm lần nữa sau transfer. Nếu submit thất bại hoặc task bị discard mà không chạy, bên vẫn giữ ownership phải release. Với executor có rejection handler chạy task ở caller, discard hoặc shutdown policy, phải hiểu chính xác handler có thực thi task hay bỏ task.

## 9. Quan sát direct memory bằng BufferPoolMXBean

JVM cung cấp BufferPoolMXBean để quan sát các buffer pool như direct và mapped:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class DirectBufferMetrics {
    public static void printPools() {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.printf(
                    "name=%s count=%d capacity=%d memoryUsed=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed());
        }
    }
}
~~~

Ý nghĩa:

- getCount(): số buffer trong pool mà MXBean quan sát.
- getTotalCapacity(): tổng capacity của các buffer.
- getMemoryUsed(): ước lượng memory được dùng cho pool; có thể khác total capacity do alignment/overhead và semantics implementation. Một số implementation có thể trả -1 nếu không xác định được giá trị.

Theo dõi pool có tên direct để xem direct buffer của JVM; pool mapped giúp quan sát mapped buffer riêng. Không đồng nhất hai pool này với app pool trong lab, và không giả định chúng bao quát mọi native allocation từ thư viện bên thứ ba.

### 9.1. Snapshot trước và sau test

Ghi snapshot:

1. Trước khi tạo application pool.
2. Sau khi preallocate direct buffers.
3. Khi tất cả buffer đang leased.
4. Sau khi lease được trả.
5. Sau khi application pool đóng.

Kỳ vọng:

| Thời điểm | App pool | Direct BufferPoolMXBean |
|---|---|---|
| Trước tạo pool | Không có buffer | Baseline |
| Sau preallocate | Available = N, leased = 0 | Count/capacity tăng |
| Khi mượn hết | Available = 0, leased = N | Capacity gần như không đổi |
| Sau release | Available = N, leased = 0 | Capacity vẫn gần như không đổi |
| Sau pool close | Available = 0, leased = 0 | Có thể vẫn chưa giảm ngay |

Điểm quan trọng: lease release không làm direct capacity giảm vì buffer được tái sử dụng. Sau pool close, reference bị bỏ nhưng cleanup native memory có thể bất đồng bộ theo JVM/GC. Không viết test flaky đòi hỏi MXBean giảm ngay sau close().

### 9.2. Metric ứng dụng nên có

| Metric | Loại | Ý nghĩa |
|---|---|---|
| app_direct_pool_capacity_bytes | Gauge | Tổng byte pool đã reserve |
| app_direct_pool_available_buffers | Gauge | Số buffer sẵn sàng |
| app_direct_pool_leased_buffers | Gauge | Số lease đang được giữ |
| app_direct_pool_acquire_total | Counter | Số lần acquire thành công |
| app_direct_pool_rejected_total | Counter | Số lần hết capacity/timeout |
| app_direct_pool_release_total | Counter | Số lease được trả |
| app_direct_pool_acquire_wait_seconds | Histogram | Thời gian chờ acquire |
| app_direct_pool_cleanup_failure_total | Counter | Lỗi cleanup/invariant |
| JVM direct buffer count/capacity/used | Gauge | Quan sát ở cấp JVM |

Không gắn buffer ID, request ID hoặc object identity vào metric label. Dùng label có cardinality thấp như pool name, component và outcome.

## 10. Phân biệt pool release, GC cleanup và OS memory return

Có ba sự kiện khác nhau:

1. **Lease release:** borrower trả buffer về pool; buffer sẵn sàng cho borrower khác.
2. **Java reference release:** owner bỏ reference tới ByteBuffer; object có thể trở thành unreachable nếu không còn reference nào khác.
3. **Native memory reclamation:** JVM cleaner/GC hoặc API scoped memory thực sự thu hồi vùng native memory.

Các sự kiện này không xảy ra đồng thời. Trong pool tái sử dụng, bước 1 không kéo theo bước 2 hoặc 3. Sau pool close, bước 2 có thể xảy ra, nhưng bước 3 phụ thuộc JVM implementation và thời điểm cleanup. RSS/container memory cũng có thể không giảm ngay vì allocator hoặc OS giữ page để tái sử dụng.

Nếu yêu cầu release deterministic, chọn abstraction có explicit lifetime:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(1024 * 1024);
    use(memory);
}
~~~

Khi Arena đóng, segment không còn hợp lệ và lifetime native memory kết thúc theo contract FFM. Không chuyển MemorySegment ra ngoài scope sau khi arena đóng. Với JDK/API cụ thể, xác nhận phiên bản và thread-access rules trước khi áp dụng.

## 11. Xử lý lỗi và các invariant cần cảnh báo

Các lỗi đáng theo dõi:

- Lease bị bỏ quên: leasedCount không trở về 0.
- Double release: số available có nguy cơ vượt pool capacity.
- Use-after-release: borrower còn truy cập buffer sau khi trả lease.
- Pool close sớm: shutdown bắt đầu khi còn borrower.
- Acquire timeout liên tục: demand vượt capacity hoặc borrower giữ buffer quá lâu.
- Direct memory tăng ngoài app pool: component khác allocate direct buffer hoặc mapping.
- Container OOM dù direct pool còn headroom: heap/native/page cache/thread stack hoặc memory accounting khác đang chiếm budget.

Alert có thể dựa trên:

- leased_buffers == capacity_buffers kéo dài cùng acquire rejection.
- Lease age p95/p99 vượt budget.
- leased_buffers không drain sau khi traffic dừng.
- Direct memoryUsed tăng qua nhiều chu kỳ nhưng app pool capacity ổn định.
- Cgroup memory headroom thấp dù heap usage không tăng tương ứng.

Không alert chỉ vì direct buffer count lớn nếu đó là pool preallocated có bounded capacity và usage ổn định. Cần so với configured budget và xu hướng.

## 12. Các bước thực hiện lab

1. Chọn direct memory JVM cap nhỏ nhưng đủ cho lab, ví dụ 128 MiB.
2. Tạo pool với 4 buffer, mỗi buffer 1 MiB.
3. Ghi snapshot BufferPoolMXBean trước và sau khi tạo pool.
4. Viết test acquire/use/release thành công.
5. Viết test ném exception sau khi acquire; xác minh available/leased trở về trạng thái ban đầu.
6. Viết test close lease hai lần; xác minh pool không nhận buffer trùng.
7. Viết test giữ hết buffer; xác minh acquire tiếp theo bị reject sau timeout.
8. Viết test đóng pool khi còn lease; xác minh close bị từ chối và pool vẫn hoạt động.
9. Trả lease rồi đóng pool; xác minh queue không còn buffer.
10. Quan sát direct pool MXBean trước/sau close và ghi nhận rằng native cleanup không nhất thiết xảy ra ngay.
11. Thêm test I/O exception và task rejection/cancellation nếu pool được dùng qua executor.
12. Chạy workload lặp nhiều vòng; xác minh leased count trở về 0 và direct capacity không vượt budget.

## 13. Tiêu chí nghiệm thu

- Pool không cấp phát vượt số buffer và byte budget cấu hình.
- Acquire có timeout hữu hạn và reject khi pool cạn.
- Mọi nhánh success/error đều trả lease đúng một lần.
- Acquire thất bại không làm tăng leased count.
- Pool close bị từ chối khi còn lease.
- Sau khi borrower trả hết lease, pool đóng thành công.
- Không có task bị reject/discard làm thất lạc ownership của lease.
- Không dùng buffer sau khi lease đã close.
- Direct memory JVM metrics được ghi nhận trước/sau workload.
- Không khẳng định lease release đồng nghĩa native memory đã được free.
- Load test không làm leased count tăng vô hạn hoặc direct capacity vượt budget.

## 14. Bài tập mở rộng

1. Thay fixed-size pool bằng hai size class 64 KiB và 1 MiB; tính tổng byte budget chính xác.
2. Thêm fairness policy hoặc semaphore để giới hạn borrower theo priority.
3. Thêm lease age và cảnh báo borrower giữ buffer quá lâu.
4. Tích hợp pool với WritableByteChannel và kiểm thử write failure.
5. Thử cancellation trước khi task chạy và khi task đang ghi; chứng minh owner nào release trong mỗi trường hợp.
6. So sánh fixed pool với cấp phát allocateDirect() theo request; đo allocation rate, latency và direct memory.
7. Viết phiên bản FFM Arena để so sánh explicit lifetime với direct ByteBuffer.
8. Mô phỏng một component khác sử dụng direct memory ngoài pool; xác minh app budget không thay thế JVM/container monitoring.

## 15. Checklist trước khi đưa vào production

- Có owner duy nhất cho pool và một contract rõ cho borrower.
- Pool capacity tính theo byte, không chỉ theo số object.
- JVM direct memory cap thấp hơn phần native budget còn lại của process/container.
- Acquire timeout và rejection policy được định nghĩa.
- Lease được đóng bằng try-with-resources hoặc completion handler tương ứng.
- Mọi nhánh exception, rejection, cancellation và shutdown có cleanup.
- Task bị discard/remove khỏi queue có cleanup hook.
- Không release buffer trước actual I/O/operation termination.
- Pool shutdown chỉ diễn ra sau khi borrower đã drain.
- Metrics phân biệt app pool usage và JVM direct buffer usage.
- Alert dựa trên saturation, age và xu hướng, không chỉ một snapshot.
- Có load test và fault test chứng minh release trên đường lỗi.

Lab hoàn tất khi mọi đường lỗi đều đưa ownership về đúng owner, pool không vượt byte budget, borrower không thể sử dụng lease sau release, và số liệu JVM cho thấy direct memory ổn định trong ngân sách. Với ByteBuffer.allocateDirect(), kết quả release cần được diễn giải đúng: lab xác minh lease được trả và pool bounded; native memory chỉ eligible cho cleanup sau khi mọi reference bị bỏ, trừ khi dùng API có lifetime deterministic như FFM Arena.
