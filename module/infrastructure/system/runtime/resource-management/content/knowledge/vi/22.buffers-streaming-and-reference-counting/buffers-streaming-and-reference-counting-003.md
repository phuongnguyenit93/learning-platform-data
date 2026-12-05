# Giới hạn tổng bộ nhớ theo số buffer và số tác vụ đồng thời

## 1. Vì sao phải tính bộ nhớ theo cả buffer lẫn concurrency?

Một buffer có kích thước nhỏ có thể an toàn khi dùng riêng lẻ, nhưng hàng trăm tác vụ đồng thời cùng giữ buffer sẽ tạo ra mức tiêu thụ bộ nhớ lớn. Ngược lại, chỉ giới hạn số tác vụ cũng chưa đủ nếu mỗi tác vụ có thể cấp phát một buffer rất lớn hoặc giữ nhiều bản sao của cùng payload.

Ví dụ, một tác vụ xử lý file dùng ba buffer 256 KiB: buffer đọc, buffer transform và buffer ghi. Nếu có 40 tác vụ đồng thời, riêng capacity của các buffer đã là:

\[
40 \times 3 \times 256\ KiB = 30\ MiB
\]

Con số này chưa tính buffer idle trong pool, object wrapper, parser, queue, TLS/network buffer, bản sao dữ liệu và bộ nhớ native khác. Nếu số tác vụ tăng gấp đôi, phần bộ nhớ gắn với tác vụ cũng tăng gần gấp đôi.

Thiết kế an toàn cần giới hạn đồng thời:

- **Số tác vụ in-flight:** số tác vụ đang chạy hoặc đang giữ tài nguyên để chờ chạy.
- **Số buffer:** tổng số buffer đang được cấp phát/cho mượn.
- **Tổng byte được giữ:** tổng capacity của các buffer và vùng dữ liệu liên quan.
- **Queue/backlog:** số task hoặc chunk đang chờ consumer.

Đây là nội dung cốt lõi của quản lý bộ đệm và streaming trong runtime: mỗi tác vụ có một ngân sách hữu hạn, và tổng ngân sách của mọi tác vụ phải nằm trong giới hạn heap, direct memory và container.

## 2. Phân biệt buffer, capacity, limit và số byte thực dùng

Với `java.nio.ByteBuffer`, các khái niệm quan trọng là:

- `capacity`: số byte tối đa mà buffer backing storage có thể chứa.
- `position`: vị trí đọc/ghi hiện tại.
- `limit`: ranh giới dữ liệu có thể đọc hoặc ghi theo mode hiện tại.
- `remaining()`: số byte còn có thể đọc/ghi, bằng `limit - position`.

`remaining()` không phải dung lượng bộ nhớ mà buffer đang giữ. Một buffer capacity 16 MiB có thể chỉ còn 10 byte để đọc nhưng vẫn giữ backing storage 16 MiB.

```java
ByteBuffer buffer = ByteBuffer.allocateDirect(16 * 1024 * 1024);
buffer.put(payload);
buffer.flip();

System.out.println(buffer.capacity()); // 16 MiB
System.out.println(buffer.remaining()); // Số byte có thể đọc
```

Khi lập ngân sách bộ nhớ, hãy dùng capacity hoặc kích thước backing allocation, không dùng `remaining()` để ước lượng lượng memory đang bị giữ.

### 2.1. Heap buffer và direct buffer

| Loại | Cách tạo | Vùng nhớ chính | Đặc điểm |
|---|---|---|---|
| Heap buffer | `ByteBuffer.allocate(size)` | Java heap | Dễ quản lý bởi GC, có backing array; phù hợp với nhiều xử lý ứng dụng |
| Direct buffer | `ByteBuffer.allocateDirect(size)` | Native/direct memory | Có thể giảm copy trong một số I/O path; chi phí cấp phát/thu hồi cao hơn và cần theo dõi ngoài heap |

Direct buffer vẫn có object `ByteBuffer` nằm trên heap, còn vùng dữ liệu chính nằm ngoài heap. Vì vậy, heap dump có thể không phản ánh đầy đủ lượng memory direct đang sử dụng.

Direct buffer không tự động tốt hơn heap buffer. Chỉ dùng khi profiling cho thấy lợi ích I/O hoặc native interop đủ bù chi phí quản lý. Tạo direct buffer lớn cho từng request rồi bỏ đi có thể làm tăng native memory pressure và khiến việc thu hồi phụ thuộc vào GC/Cleaner.

## 3. Một buffer view có thể giữ cả vùng nhớ lớn

Các thao tác `slice()`, `duplicate()` và `asReadOnlyBuffer()` thường tạo view chia sẻ backing storage với buffer gốc; chúng không sao chép toàn bộ dữ liệu. Điều này tiết kiệm copy nhưng có hệ quả về ownership: view nhỏ vẫn có thể giữ vùng nhớ lớn của buffer cha.

```java
ByteBuffer parent = ByteBuffer.allocateDirect(8 * 1024 * 1024);
parent.position(0);
parent.limit(128);
ByteBuffer smallView = parent.slice();
```

`smallView` chỉ nhìn thấy 128 byte, nhưng backing allocation 8 MiB vẫn còn được giữ khi view hoặc parent còn tham chiếu tới vùng nhớ đó. Nếu đưa view nhỏ vào cache lâu dài, ứng dụng có thể vô tình giữ cả buffer lớn.

Phân biệt:

- `slice()` / `duplicate()` / read-only view: chia sẻ dữ liệu với buffer gốc.
- Copy sang buffer/array mới: tạo vùng dữ liệu độc lập và tiêu thụ thêm memory.
- View nhỏ của buffer lớn: giảm phạm vi nhìn thấy, không nhất thiết giảm backing allocation.

Khi cần giữ một đoạn dữ liệu nhỏ lâu dài, hãy cân nhắc copy đúng đoạn đó sang vùng nhỏ riêng thay vì giữ view của buffer lớn. Quyết định này đánh đổi thêm một lần copy để giải phóng backing storage lớn sớm hơn.

## 4. Công thức ngân sách bộ nhớ

Một mô hình đơn giản cho workload có buffer kích thước cố định:

\[
M_{tasks} = N_{tasks} \times N_{buffers/task} \times B_{buffer}
\]

Trong đó:

- `N_tasks`: số tác vụ đồng thời đang giữ buffer.
- `N_buffers/task`: số buffer tối đa mỗi tác vụ giữ cùng lúc.
- `B_buffer`: capacity của mỗi buffer.

Ngân sách tổng cần cộng cả pool và queue:

\[
M_{total} = M_{fixed} + M_{pool} + M_{tasks} + M_{queue} + M_{overhead} + M_{headroom}
\]

- `M_fixed`: heap/native memory nền của service, client và runtime.
- `M_pool`: buffer pool đã cấp phát, kể cả buffer đang idle nhưng vẫn được giữ.
- `M_tasks`: buffer đang được các tác vụ sử dụng.
- `M_queue`: payload/chunk đang chờ xử lý.
- `M_overhead`: wrapper, alignment, allocator metadata, parser và bản sao trung gian.
- `M_headroom`: phần dự phòng cho burst, GC, native allocation và các hoạt động khác.

Không được tính một buffer pool hai lần. Nếu `M_pool` đã bao gồm toàn bộ buffer vật lý do pool sở hữu, `M_tasks` chỉ nên tính phần allocation riêng ngoài pool hoặc phần cần phân bổ theo một mô hình khác. Hãy định nghĩa metric và công thức nhất quán với ownership thực tế.

### 4.1. Ví dụ sizing

Giả sử một pipeline có:

- 24 tác vụ đồng thời.
- Mỗi tác vụ giữ tối đa 2 buffer.
- Mỗi buffer có capacity 512 KiB.

Phần memory cho buffer đang dùng:

\[
24 \times 2 \times 512\ KiB = 24\ MiB
\]

Nếu mỗi tác vụ còn giữ một chunk 512 KiB trong queue để chờ ghi, queue có thể thêm 12 MiB. Khi đó tổng payload buffer đã lên 36 MiB, chưa tính pool idle và overhead.

Nếu tăng concurrency từ 24 lên 96 mà không đổi buffer size, memory buffer theo tác vụ tăng từ 24 MiB lên 96 MiB. Vì vậy, thay đổi thread/worker count cũng là thay đổi memory budget.

### 4.2. Sizing concurrency từ ngân sách

Nếu mỗi tác vụ có mức buffer peak đã đo được là `B_task_peak`, giới hạn concurrency theo memory có thể ước lượng:

\[
N_{tasks} \le \left\lfloor
\frac{M_{task\_budget}}{B_{task\_peak}}
\right\rfloor
\]

`M_task_budget` là phần memory được dành riêng cho buffer của các tác vụ sau khi trừ pool, baseline, queue và headroom. Đây là giới hạn theo memory; CPU, disk, network và downstream có thể yêu cầu concurrency thấp hơn.

## 5. Đếm cả số buffer lẫn tổng byte

Chỉ giới hạn tổng byte có thể vẫn cho phép hàng triệu buffer rất nhỏ, gây object overhead, bookkeeping và GC pressure. Chỉ giới hạn số buffer lại có thể cho phép một vài buffer rất lớn chiếm hết memory.

Do đó, với buffer pool hoặc pipeline có kích thước biến thiên, nên có ít nhất hai giới hạn:

1. `maxBuffers`: số buffer/lease tối đa.
2. `maxBytes`: tổng capacity tối đa được giữ.

Có thể bổ sung giới hạn `maxInFlightTasks`, `maxQueuedTasks` và `maxQueuedBytes`. Một task được nhận chỉ khi còn đủ quota ở các tầng cần thiết.

Với buffer cố định kích thước `B`, giới hạn số buffer `N` cũng tạo ra giới hạn byte xấp xỉ `N × B`. Với buffer variable-size, phải theo dõi byte thực tế hoặc reserve theo kích thước tối đa trước khi cấp phát.

## 6. Giữ buffer kích thước cố định khi streaming

Streaming giúp xử lý dữ liệu lớn bằng cách đọc và xử lý từng chunk thay vì giữ toàn bộ payload trong heap.

```java
void copy(InputStream input, OutputStream output) throws IOException {
    byte[] chunk = new byte[64 * 1024];
    int count;

    while ((count = input.read(chunk)) != -1) {
        output.write(chunk, 0, count);
    }
}
```

Ở đây một buffer 64 KiB được tái sử dụng cho toàn bộ stream. Memory không tăng theo tổng kích thước file; nó phụ thuộc vào chunk size và các buffer nội bộ của input/output.

Nếu nhiều tác vụ chạy đồng thời, mỗi tác vụ có một chunk riêng thì ngân sách chunk là `N_tasks × chunk_size`. Có thể dùng pool buffer để tái sử dụng, nhưng pool phải có giới hạn tổng byte và số buffer idle. Không giữ buffer lớn sau khi tải giảm chỉ vì pool không có eviction.

### 6.1. Tái sử dụng ByteBuffer với channel

```java
void copy(FileChannel source, WritableByteChannel target)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);

    while (source.read(buffer) != -1) {
        buffer.flip();
        while (buffer.hasRemaining()) {
            target.write(buffer);
        }
        buffer.clear();
    }
}
```

Ví dụ giả định `target` là blocking channel và dùng một direct buffer cho một lần copy. Với non-blocking channel, `read()` hoặc `write()` có thể trả `0`; code phải chờ readiness qua `Selector` thay vì lặp busy-spin. Với blocking channel thông thường, vẫn cần xử lý trường hợp write ghi một phần bằng vòng `while (buffer.hasRemaining())`.

Không đưa view của buffer này sang một task async khác rồi gọi `clear()` để đọc chunk mới trước khi consumer cũ hoàn tất. View chia sẻ backing storage; việc tái sử dụng quá sớm sẽ làm consumer đọc dữ liệu đã bị ghi đè.

## 7. Giới hạn số tác vụ đồng thời

Một cách đơn giản là dùng semaphore để giới hạn số task được chạy hoặc được nhận vào hệ thống:

```java
Semaphore inFlight = new Semaphore(24, true);

void processRequest(Request request) {
    if (!inFlight.tryAcquire()) {
        throw new RejectedExecutionException("Too many in-flight tasks");
    }

    try {
        processWithBoundedBuffers(request);
    } finally {
        inFlight.release();
    }
}
```

Ví dụ dùng `tryAcquire()` không chờ nên không tạo thêm waiter trong semaphore; caller bị từ chối ngay khi hết permit. Nếu chọn bounded wait thay vì fail-fast, phải giới hạn riêng số waiter vì timeout đơn thuần không giới hạn số thread có thể cùng chờ. Semaphore phải được giữ trong toàn bộ thời gian task sở hữu buffer, không chỉ đến khi task bắt đầu. Nếu task chạy bất đồng bộ, permit phải được chuyển ownership sang task và chỉ release khi task kết thúc hoặc cleanup hoàn tất. Nếu submit bị từ chối, caller phải trả permit ngay.

Semaphore này giới hạn số task, không giới hạn số byte. Nếu một task có thể giữ buffer rất lớn, cần thêm byte budget. Ngược lại, nếu task có thể tạo số lượng buffer rất lớn, cần thêm buffer-count budget.

## 8. Bounded queue: task chờ cũng có thể giữ bộ nhớ

Executor queue không chỉ chứa Runnable. Task có thể giữ request body, `byte[]`, `ByteBuffer`, callback và context. Nếu ứng dụng đọc payload trước rồi submit task, queue có thể giữ toàn bộ payload của nhiều task đang chờ.

Nên submit metadata nhỏ rồi mới đọc/cấp phát buffer khi worker bắt đầu xử lý. Queue phải bounded:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(64),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy());
```

Với cấu hình này, executor ưu tiên tạo worker đến `corePoolSize`. Khi các core worker bận, task mới được enqueue; khi queue đầy, executor mới tăng worker đến `maximumPoolSize`; nếu queue đầy và đã đạt max thì `AbortPolicy` reject task. Queue capacity là số task, không phải số byte. Nếu mỗi Runnable giữ 20 MiB payload, queue 64 phần tử vẫn có thể giữ lượng memory rất lớn.

Các lựa chọn:

- Queue chỉ giữ path, ID hoặc metadata nhỏ; worker mở/đọc payload khi bắt đầu.
- Giới hạn cả task count và tổng byte payload đang chờ.
- Áp dụng backpressure để producer chỉ tạo task khi consumer có capacity.
- Reject sớm khi queue hoặc byte budget đầy.

## 9. Byte budget có trọng số cho buffer kích thước biến thiên

Khi buffer có kích thước khác nhau, một semaphore đếm số permit không biểu diễn chính xác memory. Có thể dùng một budget theo byte: trước khi cấp phát, reserve số byte dự kiến; khi buffer được trả hoặc không còn được sử dụng, release đúng số byte.

Ví dụ dưới đây là bộ đếm fail-fast dùng CAS. Nó không tạo buffer và không có hàng chờ; khi không còn quota, caller phải reject hoặc chuyển sang một bounded waiting policy riêng.

```java
final class ByteBudget {
    private final long limit;
    private final AtomicLong reserved = new AtomicLong();

    ByteBudget(long limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.limit = limit;
    }

    Lease tryReserve(long bytes) {
        if (bytes <= 0 || bytes > limit) {
            throw new IllegalArgumentException("Invalid reservation size");
        }

        for (;;) {
            long current = reserved.get();
            if (bytes > limit - current) {
                return null;
            }
            if (reserved.compareAndSet(current, current + bytes)) {
                return new Lease(this, bytes);
            }
        }
    }

    private void release(long bytes) {
        long remaining = reserved.addAndGet(-bytes);
        if (remaining < 0) {
            throw new IllegalStateException("Byte budget released twice");
        }
    }

    static final class Lease implements AutoCloseable {
        private final ByteBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(ByteBudget owner, long bytes) {
            this.owner = owner;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                owner.release(bytes);
            }
        }
    }
}
```

Sử dụng:

```java
ByteBudget.Lease lease = budget.tryReserve(bufferSize);
if (lease == null) {
    throw new RejectedExecutionException("Buffer memory budget exhausted");
}

try (lease) {
    ByteBuffer buffer = ByteBuffer.allocate(bufferSize);
    process(buffer);
}
```

Lease biểu diễn phần ngân sách mà operation đang sở hữu và bảo đảm release tối đa một lần. Trong code production, cần bảo đảm lease sống lâu bằng buffer và mọi view/consumer còn sử dụng buffer; không đóng lease khi một async consumer vẫn đang giữ tham chiếu.

Đây là admission budget ở tầng ứng dụng, không phải bộ cấp phát có thể ép JVM thu hồi memory ngay. Với heap array, object có thể chờ GC sau khi mất reference. Với `ByteBuffer.allocateDirect()`, native memory cũng có thể được Cleaner thu hồi trễ. Nếu allocator làm tròn allocation theo size class/alignment, hãy reserve theo kích thước thực tế mà allocator giữ hoặc cộng overhead dự phòng, không chỉ theo số byte payload. Muốn kiểm soát vòng đời native memory chặt hơn, dùng allocator/pool có API release tường minh và giữ lease đến khi allocator xác nhận buffer đã được trả.

## 10. Kết hợp task budget, buffer-count budget và byte budget

Một pipeline có thể dùng ba loại quota:

| Budget | Giới hạn | Bảo vệ |
|---|---|---|
| Task permits | Số task in-flight | CPU, worker, request context và tổng concurrency |
| Buffer permits | Số buffer đang mượn | Object count, bookkeeping và số allocation |
| Byte budget | Tổng capacity byte được giữ | Heap/direct memory |

Admission nên reserve các quota theo một thứ tự nhất quán. Nếu lấy được task permit nhưng byte budget không còn, phải trả task permit ngay. Nếu submit vào executor bị reject sau khi đã reserve buffer/bytes, phải release tất cả lease mà task chưa nhận ownership.

Với async task, cần xử lý cả trường hợp task bị cancel khi còn trong queue. Thân Runnable chưa chạy thì `finally` bên trong task không được thực thi. Caller/coordinator vẫn là owner của lease cho đến khi task bắt đầu và nhận ownership; nếu task bị loại khỏi queue, caller phải release reservation. Khi task đã chạy, task release sau khi consumer cuối cùng dừng sử dụng buffer.

## 11. Buffer pool và memory idle

Pool buffer giúp giảm allocation churn và tái sử dụng vùng nhớ, nhưng buffer idle vẫn chiếm memory nếu pool giữ backing storage.

Ví dụ pool có 100 direct buffer, mỗi buffer 1 MiB:

\[
M_{pool} = 100 \times 1\ MiB = 100\ MiB
\]

Ngay cả khi chỉ có 5 buffer đang được mượn, pool có thể vẫn giữ 100 MiB đã cấp phát. Vì vậy, metrics `inUseBytes` và `retainedPoolBytes` cần được phân biệt.

Pool nên có:

- Maximum buffer count.
- Maximum retained bytes.
- Maximum idle buffers/bytes.
- Size class hoặc bucket để giảm phân mảnh.
- Borrow timeout và waiter limit.
- Eviction/trim khi tải giảm.
- Reset/clear state trước khi tái sử dụng.
- Exactly-once return và invalidation khi buffer/resource lỗi.

Không tạo pool không giới hạn chỉ để giảm allocation. Pool có thể biến memory spike ngắn hạn thành memory retention kéo dài.

## 12. Kích thước buffer và phân mảnh

Buffer quá nhỏ làm tăng số lần gọi I/O, callback, queue entry và bookkeeping. Buffer quá lớn làm tăng memory mỗi task, đặc biệt khi concurrency cao hoặc nhiều task chỉ dùng một phần capacity.

Chọn chunk size bằng cách đo throughput, latency và memory dưới tải thực tế. Có thể dùng một vài size class, ví dụ 8 KiB, 64 KiB và 256 KiB, thay vì tạo mọi kích thước tùy ý. Tuy nhiên, size class có thể gây internal fragmentation: task cần 70 KiB nhưng nhận bucket 128 KiB.

Đối với mỗi size class, theo dõi:

- Số buffer đang dùng và idle.
- Capacity tổng và số byte thực có dữ liệu.
- Tỷ lệ buffer được dùng gần hết capacity.
- Số lần phải cấp phát mới hoặc chờ pool.
- Số byte bị giữ dư do bucket lớn hơn nhu cầu.

Không dùng `limit` hoặc `position` làm thước đo duy nhất cho memory allocation; backing capacity và allocator bucket mới phản ánh vùng nhớ được giữ.

## 13. Reference counting và ownership của buffer

Một số thư viện networking như Netty dùng reference counting cho `ByteBuf`. Mỗi buffer có số tham chiếu; `retain()` tăng reference count và `release()` giảm. Khi count về 0, buffer được trả về allocator/pool để tái sử dụng hoặc xử lý theo implementation.

Quy tắc cơ bản:

- Component nhận buffer có trách nhiệm release theo contract của API.
- Nếu chuyển buffer sang async task khác, phải giữ ownership hợp lệ trước khi callback hiện tại kết thúc.
- Mỗi lần retain phải có release tương ứng.
- Không dùng buffer sau khi reference count đã về 0.
- Không release hai lần cùng một ownership.
- Buffer đã release không được đưa trở lại queue/cache.

Với Netty `ByteBuf`, `slice()` và `duplicate()` tạo view chia sẻ reference count, không tự tăng count. `retainedSlice()` và `retainedDuplicate()` tăng reference count để view có thể sống độc lập với vòng đời reference hiện tại. Các API `readSlice()` và `readRetainedSlice()` cũng khác nhau ở ownership này.

### 13.1. Chuyển buffer sang async task

Ví dụ minh họa giữ thêm một reference trước khi chuyển sang executor:

```java
ByteBuf retained = incoming.retainedSlice();
try {
    executor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RuntimeException | Error rejected) {
    retained.release();
    throw rejected;
}
```

Nếu submit thành công, task chịu trách nhiệm release trong `finally`. Nếu submit thất bại, caller release reference đã retain vì task sẽ không chạy. Đây là điểm dễ gây leak khi queue đầy hoặc executor shutdown.

Trong Netty pipeline, cần hiểu handler nào tự release message. Ví dụ `SimpleChannelInboundHandler` thường auto-release message sau callback; nếu giữ `ByteBuf` để xử lý sau callback, phải retain trước khi rời callback. Không retain tùy tiện nếu handler kế tiếp hoặc framework đã chuyển ownership theo contract.

## 14. Reference count về 0 không có nghĩa OS nhận lại memory ngay

Với allocator pooled, `release()` đưa vùng nhớ trở lại pool/arena để tái sử dụng. Allocator có thể tiếp tục giữ memory native đã reserve thay vì trả ngay về OS. Do đó:

- `inUseBytes` có thể giảm sau release.
- `poolRetainedBytes` hoặc process RSS có thể vẫn cao.
- Lần cấp phát sau có thể dùng lại vùng nhớ đã trả.
- Eviction/trim hoặc shutdown allocator mới có thể giảm lượng memory giữ lâu, tùy implementation.

Không kết luận leak chỉ vì RSS không giảm ngay sau khi release. Hãy phân biệt buffer còn được borrower giữ, buffer idle trong pool và memory allocator đã reserve.

Ngược lại, nếu reference count không về 0, buffer không được trả về pool và in-use memory có thể tăng dần. Leak detector của thư viện, stack trace retain và metrics active lease giúp tìm ownership bị mất.

## 15. Direct ByteBuffer và giới hạn native memory

`ByteBuffer.allocateDirect()` cấp phát vùng nhớ ngoài heap. JVM có cơ chế theo dõi direct buffer pool; `-XX:MaxDirectMemorySize` có thể giới hạn dung lượng direct buffer mà JVM cho phép cấp phát theo implementation. Giới hạn này không phải toàn bộ giới hạn native memory của process/container.

Process/container còn tiêu thụ memory cho:

- Java heap.
- Metaspace và code cache.
- Thread stack.
- JNI/native library allocation.
- TLS, networking và allocator arena.
- Memory-mapped file và các mapping khác.
- Runtime, libc và cấu trúc kernel được tính vào cgroup theo nền tảng.

Vì vậy, không đặt `MaxDirectMemorySize` bằng toàn bộ phần memory còn lại của container. Cần chừa headroom cho các native allocation khác và theo dõi RSS/cgroup memory.

JDK `ByteBuffer` không cung cấp public `close()` portable để giải phóng direct memory ngay. Việc thu hồi thường gắn với lifecycle object/Cleaner và có thể xảy ra trễ. Nếu cần deterministic release, dùng thư viện/allocator có API release rõ ràng và tuân thủ ownership của nó.

## 16. Tránh copy không cần thiết

Mỗi lần copy payload lớn có thể nhân đôi memory tạm thời. Ví dụ đọc vào `byte[]`, copy sang `ByteBuffer`, rồi tạo `String` trước khi parse có thể giữ nhiều representation cùng lúc.

Các cách giảm copy:

- Dùng buffer tái sử dụng với chunk size cố định.
- Stream trực tiếp từ source sang sink khi không cần toàn bộ payload.
- Dùng `ByteBuffer.slice()`/`duplicate()` khi chỉ cần view ngắn hạn và backing buffer còn được giữ hợp lệ.
- Dùng parser streaming thay vì parse toàn bộ JSON/XML thành object tree khi dữ liệu lớn.
- Không gọi `toByteArray()` hoặc `readAllBytes()` nếu có thể xử lý chunk.
- Chuyển ownership buffer thay vì copy khi framework cho phép và lifecycle rõ ràng.

Zero-copy không miễn phí: view có thể giữ backing storage lớn, buffer có thể bị giữ lâu, và consumer phải tuân thủ reference counting. Đo memory retention và latency thay vì chỉ tối ưu số lần copy.

## 17. Backpressure nối producer với consumer

Nếu producer đọc dữ liệu nhanh hơn consumer xử lý, queue sẽ tích lũy buffer. Streaming chỉ giới hạn memory khi pipeline có backpressure hoặc queue bounded.

Một pipeline an toàn có thể hoạt động như sau:

```mermaid
flowchart LR
    A[Producer / socket] --> B[Fixed-size buffer]
    B --> C[Bounded queue]
    C --> D[Limited consumers]
    D --> E[Release or return buffer]
    E -. capacity available .-> A
```

Khi queue đầy, producer phải tạm dừng đọc/yêu cầu chunk tiếp theo, hoặc reject/cancel operation theo policy. Không tạo buffer mới vô hạn để giữ dữ liệu chờ consumer.

Với reactive streams, subscriber chỉ gọi `request(n)` theo demand thực tế. Với NIO, có thể tạm ngừng đăng ký `OP_READ` khi downstream queue đầy rồi bật lại khi có capacity. Với blocking I/O, đọc theo chunk và chờ consumer trong giới hạn task/concurrency.

## 18. Cancellation và cleanup buffer

Khi task bị timeout hoặc cancel, mọi buffer đã mượn phải được trả sau khi không còn consumer sử dụng. Nếu task chuyển buffer cho child task, parent không được release sớm trước khi child hoàn tất.

Một checklist cleanup:

1. Dừng producer hoặc ngừng yêu cầu chunk mới.
2. Đánh dấu task không nhận thêm dữ liệu.
3. Cancel child operation và chờ chúng dừng theo grace period.
4. Release reference/return lease đúng owner.
5. Xóa queue entry và buffer chưa được xử lý.
6. Trả task permit và byte budget sau khi buffer thực sự không còn được dùng.
7. Ghi nhận cleanup failure hoặc reference-count leak.

Task bị cancel khi còn trong executor queue chưa chạy thân task; `finally` bên trong Runnable không thể dọn lease được capture nếu caller không còn quản lý ownership. Khi submit async, cần quy định rõ caller giữ lease đến lúc task nhận ownership, và caller cleanup nếu submit/rejection/cancel-before-start.

## 19. Quan sát bộ nhớ buffer

Không nên chỉ nhìn heap used. Theo dõi cả buffer, pool, direct memory và số tác vụ:

| Metric | Ý nghĩa |
|---|---|
| `buffer_count_in_use` | Số buffer đang được borrower giữ |
| `buffer_bytes_in_use` | Tổng capacity byte đang được sử dụng |
| `buffer_pool_count` | Số buffer pool đang giữ, gồm idle và active |
| `buffer_pool_retained_bytes` | Tổng byte pool đã reserve/giữ |
| `buffer_pool_idle_bytes` | Byte đang rảnh trong pool |
| `buffer_allocation_total` | Tổng số lần cấp phát buffer mới |
| `buffer_allocation_failure_total` | Số lần cấp phát thất bại |
| `buffer_waiters` | Số tác vụ chờ buffer/byte budget |
| `buffer_acquire_timeout_total` | Số lần timeout khi lấy buffer |
| `buffer_return_total` | Số lần trả buffer |
| `buffer_leak_suspected_total` | Số lease/reference bị giữ quá lâu |
| `buffer_bytes_queued` | Tổng byte đang nằm trong queue |
| `buffer_tasks_in_flight` | Số tác vụ đang giữ buffer |

JVM `BufferPoolMXBean` cung cấp metrics cho các buffer pool như `direct` và `mapped`, gồm count, total capacity và memory used. Các giá trị này hữu ích để quan sát direct/mapped buffer, nhưng không nhất thiết phản ánh pool custom hoặc allocator bên thứ ba đầy đủ.

Kết hợp với:

- Heap used/committed/max và allocation rate.
- GC pause, promotion và old-generation occupancy.
- Direct/mapped buffer count, capacity và memory used.
- Process RSS và container/cgroup memory current/max.
- Thread count, queue depth và in-flight task count.
- File descriptor/socket count nếu buffer gắn với I/O.

Nếu dùng Netty, bật leak detection ở mức phù hợp môi trường và theo dõi allocator metrics như used direct/heap memory, active allocations và arena/chunk retention. Leak detection mức chi tiết có overhead, nên cân nhắc mức sampling trong production.

## 20. Chẩn đoán memory tăng theo concurrency

Khi memory tăng trong lúc tải cao, kiểm tra theo thứ tự:

1. Số tác vụ active và queued có tăng không?
2. Mỗi task đang giữ bao nhiêu buffer và capacity tối đa là bao nhiêu?
3. Có buffer view nhỏ nào đang giữ backing buffer lớn không?
4. Queue có giữ payload/chunk không giới hạn không?
5. Pool có giữ nhiều buffer idle sau burst không?
6. Có copy/parse làm tăng representation của payload không?
7. Direct memory hoặc native allocator có tăng dù heap ổn định không?
8. Reference count/lease có được release sau success, error, timeout và cancel không?

Phân biệt ba mẫu:

- **Memory tăng rồi ổn định ở tải cao:** có thể là pool warm-up hoặc mức working set bình thường.
- **Memory tăng theo số task và giảm khi tải giảm:** có thể là allocation gắn với concurrency; kiểm tra peak budget.
- **Memory tăng theo thời gian dù tải và task đã kết thúc:** nghi ngờ leak, queue retention hoặc pool không trim.

Không buộc GC liên tục để làm RSS giảm; GC không thể thu hồi buffer còn được tham chiếu và không nhất thiết trả native memory đã reserve về OS.

## 21. Kiểm thử ngân sách buffer

Test cần kiểm tra cả giới hạn count, bytes và concurrency:

1. Một task dùng đúng số buffer/capacity tối đa được cấp phép.
2. Nhiều task đồng thời không vượt tổng byte budget.
3. Buffer count đạt trần thì task mới bị reject hoặc chờ bounded.
4. Byte budget hết do buffer lớn thì allocation mới bị chặn dù buffer count còn slot.
5. Queue đầy thì producer dừng demand hoặc bị reject, không tiếp tục tích lũy.
6. Task ném exception vẫn trả buffer/lease.
7. Task bị cancel trước khi bắt đầu vẫn release reservation do caller sở hữu.
8. Child task giữ retained buffer thì parent không release trước child.
9. Double release bị phát hiện; use-after-release không xảy ra.
10. View nhỏ không làm backing buffer lớn bị giữ lâu ngoài dự kiến.
11. Pool idle được trim theo policy sau burst.
12. Direct memory và container RSS nằm trong budget khi chạy soak test.

Dùng latch/barrier để điều khiển số task đồng thời và thời điểm release. Kiểm tra metrics trong lúc test, không chỉ assert kết quả cuối cùng sau khi mọi task đã kết thúc.

## 22. Những sai lầm thường gặp

- **Chỉ giới hạn số thread:** mỗi task có thể giữ số buffer/byte khác nhau. Giới hạn thêm buffer count và byte budget.
- **Chỉ giới hạn byte:** hàng triệu buffer nhỏ vẫn gây object/metadata overhead. Giới hạn cả số buffer.
- **Dùng `remaining()` làm memory usage:** capacity/backing storage mới phản ánh vùng nhớ được giữ.
- **Cho rằng slice nhỏ chỉ giữ memory nhỏ:** view có thể giữ backing buffer lớn. Copy đoạn nhỏ nếu cần giữ lâu.
- **Tạo direct buffer cho mỗi request:** native allocation và Cleaner có thể gây memory pressure. Tái sử dụng pool có giới hạn.
- **Đếm buffer đang mượn nhưng bỏ qua buffer idle:** pool vẫn giữ memory đã cấp phát. Theo dõi retained bytes.
- **Queue vô hạn giữ payload:** task chờ cũng tiêu thụ memory. Queue bounded và submit metadata nhỏ.
- **Release lease trước khi consumer dừng:** buffer có thể bị tái sử dụng trong khi còn được đọc. Release sau consumer cuối cùng.
- **Quên release khi executor reject:** task không chạy nên finally không được gọi. Caller cleanup reservation.
- **Retain mà không release:** reference count không về 0, buffer không quay lại pool. Cân bằng mỗi retain/release.
- **Double release hoặc dùng sau release:** gây lỗi và corruption. Mỗi ownership có một lần release.
- **Nghĩ release trả memory ngay về OS:** allocator có thể giữ lại để tái sử dụng. Phân biệt in-use và retained.
- **Dùng heap metric để kết luận direct memory:** direct/native allocation nằm ngoài heap. Theo dõi BufferPoolMXBean và RSS.
- **Dựa vào GC để sửa budget:** GC không thay thế admission control và ownership đúng.

## 23. Checklist thiết kế

- Đã đo capacity của từng buffer thay vì chỉ `remaining()` chưa?
- Đã biết mỗi task giữ tối đa bao nhiêu buffer và bao nhiêu byte chưa?
- Tổng ngân sách có tính pool idle, queue, bản sao và parser overhead không?
- Có giới hạn đồng thời task, buffer count và tổng byte không?
- Buffer size/chunk size có cố định hoặc được phân loại theo size class không?
- Queue có bounded cả số entry lẫn tổng byte không?
- Producer có backpressure khi consumer chậm không?
- Buffer view có giữ backing allocation lớn ngoài dự kiến không?
- Direct memory có nằm trong container budget và có headroom không?
- Pool có giới hạn retained bytes/idle bytes và eviction/trim không?
- Ownership và reference count có quy tắc retain/release rõ ràng không?
- Async cancellation/rejection có cleanup buffer khi task chưa bắt đầu không?
- Lease chỉ được release sau consumer cuối cùng và đúng một lần không?
- Metrics có phân biệt in-use bytes, retained pool bytes, queued bytes và direct memory không?
- Đã kiểm thử peak concurrency, queue saturation, cancellation và soak test chưa?

## 24. Kết luận

Giới hạn tổng bộ nhớ theo số buffer và số tác vụ đồng thời cần tính cả kích thước backing allocation, số buffer mỗi task, queue, pool idle, bản sao và overhead. Chỉ giới hạn số thread hoặc số buffer là chưa đủ khi kích thước buffer thay đổi; chỉ giới hạn byte cũng chưa đủ nếu có quá nhiều object buffer nhỏ.

Hãy lập memory budget theo byte, giới hạn task/buffer count, dùng chunk streaming cố định, bounded queue và backpressure. Với buffer variable-size, reserve byte budget trước khi cấp phát; với direct/native buffer hoặc reference-counted buffer, giữ ownership đến khi consumer cuối cùng dừng và release đúng một lần. Theo dõi riêng in-use bytes, pool-retained bytes, direct memory, queue bytes và concurrency. Những giới hạn này giúp bộ nhớ tăng có dự đoán theo tải thay vì tăng không kiểm soát khi nhiều tác vụ chạy đồng thời.
