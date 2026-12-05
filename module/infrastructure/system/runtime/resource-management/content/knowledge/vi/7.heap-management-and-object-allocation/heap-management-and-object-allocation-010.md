# Giới hạn bộ nhớ của tác vụ chạy đồng thời

## Vì sao giới hạn từng tác vụ vẫn chưa đủ?

Một tác vụ có thể dùng lượng heap chấp nhận được khi chạy riêng lẻ, nhưng nhiều tác vụ cùng chạy có thể làm heap tăng nhanh và khiến garbage collector (GC) hoạt động dày hơn. Nếu mỗi request giữ input, object trung gian, kết quả, buffer và context riêng, tổng bộ nhớ tăng theo số tác vụ đang hoạt động. Hàng đợi cũng có thể giữ payload và tham chiếu của các tác vụ chưa được xử lý.

Ví dụ, một tác vụ xử lý file có thể cần 12 MiB cho dữ liệu đầu vào, 18 MiB cho object trung gian và 10 MiB cho kết quả. Nếu 20 tác vụ chạy cùng lúc, lượng bộ nhớ sống đồng thời có thể lên đến hàng trăm MiB, chưa tính cache dùng chung, thread stack, direct buffer, metaspace và các tiến trình khác trong container. Tăng số worker để tăng throughput có thể làm ứng dụng chạm giới hạn heap hoặc memory limit của container trước khi CPU được sử dụng hiệu quả.

Vì vậy, cần quản lý bộ nhớ theo **ngân sách của tác vụ và tổng ngân sách của các tác vụ đang chạy**. Ứng dụng phải ước lượng nhu cầu bộ nhớ, chỉ nhận thêm công việc khi còn ngân sách, giới hạn queue, giải phóng reservation đúng lúc và giảm lượng object cần giữ trong một lượt xử lý.

## 1. Các loại bộ nhớ mà một tác vụ có thể giữ

Trước khi đặt giới hạn, hãy tách heap khỏi các loại tài nguyên khác. Không phải mọi byte mà tác vụ sử dụng đều nằm trong Java heap.

| Thành phần | Ví dụ | Cách quản lý |
|---|---|---|
| Input trên heap | `byte[]`, `String`, DTO, object graph đã deserialize | Giới hạn kích thước đầu vào, streaming, tránh giữ bản sao |
| Object trung gian | Collection, map, cây parse, object transform | Xử lý theo batch/chunk, tái sử dụng có kiểm soát, bỏ tham chiếu sớm |
| Output trên heap | Danh sách kết quả, response object, serialization buffer | Giới hạn số kết quả, phân trang, stream output |
| Shared heap | Cache, metadata, cấu hình, dictionary | Ngân sách riêng, giới hạn kích thước và eviction |
| Thread stack | Stack của platform thread và vùng thực thi liên quan | Giới hạn số platform thread; cấu hình stack phù hợp |
| Direct/off-heap | Direct `ByteBuffer`, native allocation, memory mapping | Giới hạn pool/buffer và theo dõi native memory |
| JVM native | Metaspace, code cache, GC structures, compiler/runtime | Theo dõi JVM và dành headroom ngoài heap |
| Bộ nhớ của process khác | Agent, sidecar hoặc tiến trình phụ trong cgroup | Đưa vào ngân sách container tương ứng |

Một giới hạn heap không tự động giới hạn direct memory, thread stack hoặc memory mapping. Ngược lại, memory limit của container bao quát phạm vi rộng hơn heap và có thể bao gồm nhiều loại bộ nhớ cũng như tiến trình trong cùng cgroup.

### 1.1. Bộ nhớ cấp phát và bộ nhớ đang sống không giống nhau

Một tác vụ có thể cấp phát tổng cộng 100 MiB object trong suốt quá trình chạy nhưng chỉ giữ tối đa 20 MiB cùng lúc nếu object cũ được GC thu hồi sau mỗi batch. Ngược lại, một tác vụ chỉ cấp phát 30 MiB nhưng giữ toàn bộ object graph cho đến khi hoàn tất có thể tạo ra live set 30 MiB trong suốt thời gian dài.

Khi đặt giới hạn đồng thời, cần quan tâm đặc biệt đến **peak live memory**: lượng bộ nhớ của tác vụ còn reachable và có thể cùng tồn tại với các tác vụ khác tại một thời điểm. Allocation rate vẫn quan trọng vì allocation nhanh làm tăng GC pressure, nhưng không thể dùng tổng bytes đã cấp phát để thay thế trực tiếp cho lượng heap cần dự trữ đồng thời.

### 1.2. Phân biệt memory budget và `-Xmx`

`-Xmx` đặt giới hạn tối đa cho Java heap. Nó không phải ngân sách dành riêng cho các tác vụ. Một phần heap đã được dùng bởi cache, object singleton, session và các request khác. Vì vậy, không thể chia `-Xmx` cho kích thước trung bình một tác vụ rồi xem kết quả là concurrency an toàn.

Ngân sách tác vụ phải được tính sau khi dành chỗ cho live set nền và các phần dự phòng. Đồng thời, container cần headroom cho non-heap/native memory và các process khác.

## 2. Lập ngân sách bộ nhớ cho ứng dụng và container

Một mô hình ngân sách đơn giản có thể bắt đầu từ các đại lượng:

- `C`: memory limit của container.
- `H_max`: giới hạn heap của JVM (`-Xmx`).
- `H_base`: heap live set nền khi chưa tính các tác vụ đang được admission.
- `N_peak`: ngân sách dự phòng cho non-heap, native, direct buffer và stack của JVM.
- `O_peak`: ngân sách cho process khác hoặc bộ nhớ dùng chung thuộc phạm vi container.
- `S`: safety margin cho dao động tải, GC, burst và sai số ước lượng.

Giới hạn heap an toàn không thể vượt `-Xmx`, và ngân sách memory của container phải dành chỗ cho các thành phần ngoài heap:

\[
H_{safe}=\min(H_{max},\ C-N_{peak}-O_{peak}-S)
\]

Ngân sách heap có thể dành cho tác vụ đồng thời:

\[
B_{tasks}=\max(0,\ H_{safe}-H_{base}-S_{heap})
\]

Trong đó `S_heap` là phần dự phòng riêng cho biến động live set, allocation burst và GC. Đây là mô hình lập kế hoạch, không phải công thức đo chính xác của JVM hoặc kernel. Cần hiệu chỉnh bằng số liệu thực tế của ứng dụng trong môi trường triển khai.

Ví dụ minh họa:

| Thành phần | Ngân sách giả định |
|---|---:|
| Container memory limit | 1.536 MiB |
| JVM `-Xmx` | 1.024 MiB |
| Non-heap/native/direct/stack dự phòng | 220 MiB |
| Process khác và phần dùng chung | 80 MiB |
| Safety margin container | 120 MiB |
| Heap live set nền | 600 MiB |
| Safety margin heap | 200 MiB |

Từ các số giả định này, phần heap tối đa dành cho tác vụ được ước lượng là:

\[
B_{tasks}=\min(1024,1536-220-80-120)-300-100=224\ MiB
\]

Nếu mỗi tác vụ cần peak live memory khoảng 28 MiB, giới hạn ban đầu theo memory budget là:

\[
N_{memory}=\left\lfloor\frac{224}{28}\right\rfloor=8\ tác\ vụ
\]

Con số 8 chỉ là trần theo mô hình bộ nhớ. Concurrency thực tế còn phải bị giới hạn bởi CPU, connection pool, downstream capacity, thread pool, queue và mục tiêu latency. Nếu một tác vụ có thể tăng kích thước đột biến, cần reservation theo kích thước hoặc giới hạn input thay vì dùng một giá trị trung bình.

## 3. Ước lượng bộ nhớ của một tác vụ

### 3.1. Phân rã theo các giai đoạn xử lý

Một pipeline có thể gồm đọc input, parse, transform, xử lý nghiệp vụ và tạo output. Các object ở từng giai đoạn có thể cùng tồn tại hoặc được giải phóng trước khi giai đoạn tiếp theo hoàn tất.

| Giai đoạn | Câu hỏi cần đo |
|---|---|
| Đọc input | Có giữ toàn bộ payload trong `byte[]` hoặc `String` không? |
| Parse | Parser có tạo object graph lớn hơn dữ liệu đầu vào không? |
| Transform | Có giữ đồng thời input và bản sao đã chuyển đổi không? |
| Business logic | Collection/map nào tăng theo số record? Có cache tạm không? |
| Output | Có tích lũy toàn bộ kết quả trước khi gửi không? |
| Cleanup | Sau khi xong, object có còn bị giữ bởi queue, callback, `ThreadLocal` hoặc cache không? |

Kích thước payload trên wire thường nhỏ hơn lượng heap sau deserialize. Ví dụ JSON chứa nhiều key và chuỗi có thể tạo ra nhiều object, wrapper, array và reference. Hệ số khuếch đại phụ thuộc định dạng, parser, cấu trúc domain và JDK; không nên áp một hệ số cố định cho mọi payload.

### 3.2. Ước lượng bằng đo đạc

Có thể đo allocation bytes trên mỗi tác vụ bằng JFR, allocation profiler hoặc benchmark có kiểm soát. Để ước lượng peak live memory, cần xem heap sau GC, heap dump, object retention và số tác vụ cùng sống trong cùng cửa sổ thời gian.

Một cách thực nghiệm:

1. Chạy một tác vụ với input nhỏ, trung bình và lớn.
2. Ghi allocation bytes, peak heap và heap sau GC.
3. Lặp lại với các mức concurrency tăng dần.
4. So sánh mức tăng heap khi thêm một tác vụ với mức nền.
5. Lấy percentile cao của các kích thước thực tế, không chỉ trung bình.
6. Dành margin cho input bất thường và các object shared không nằm trong phép đo đơn tác vụ.

Không nhất thiết phải tạo heap dump cho mọi lần chạy; heap dump có thể tốn thời gian và bộ nhớ. Dùng JFR hoặc profiler để tìm xu hướng trước, rồi lấy heap dump khi cần phân tích retention cụ thể.

### 3.3. Kích thước tác vụ không đồng nhất

Nếu mọi tác vụ có kích thước gần nhau, một giới hạn số tác vụ đơn giản có thể đủ. Nếu một tác vụ xử lý ảnh 2 MiB và tác vụ khác xử lý file 200 MiB, mỗi tác vụ chiếm một slot giống nhau sẽ không phản ánh nhu cầu heap thực tế.

Khi chi phí khác nhau, dùng **weighted reservation**: mỗi tác vụ phải đặt trước một lượng byte ước tính; scheduler chỉ nhận tác vụ nếu tổng reservation còn nằm trong ngân sách. Reservation có thể được tăng thêm khi pipeline bước sang giai đoạn cần nhiều bộ nhớ hơn, nhưng phải có chính sách khi không cấp thêm được.

## 4. Giới hạn số tác vụ và giới hạn theo byte

### 4.1. Giới hạn concurrency cố định

Giới hạn concurrency cố định dễ triển khai: ví dụ tối đa 8 tác vụ nặng cùng chạy. Cách này phù hợp khi mỗi tác vụ có mức sử dụng bộ nhớ tương đối ổn định và đã được đo dưới tải đại diện.

Nhược điểm là có thể lãng phí tài nguyên khi tác vụ nhỏ và vẫn không an toàn khi tác vụ lớn hơn dự kiến. Một số tác vụ nhỏ chiếm slot như tác vụ lớn; ngược lại, 8 tác vụ lớn có thể vượt ngân sách.

### 4.2. Giới hạn bằng weighted memory budget

Weighted budget kiểm soát tổng lượng bộ nhớ dự kiến đang được giữ bởi các tác vụ:

\[
\sum_{i=1}^{n} reservation_i \le B_{tasks}
\]

Tác vụ có reservation 10 MiB tiêu thụ ít ngân sách hơn tác vụ cần 80 MiB. Cơ chế này phù hợp với workload có kích thước không đồng nhất, nhưng cần ước lượng đủ thận trọng và có giới hạn tuyệt đối cho từng tác vụ.

### 4.3. Kết hợp hai giới hạn

Trong thực tế nên có cả:

- `maxConcurrentTasks`: giới hạn số tác vụ để kiểm soát CPU, thread và số thao tác đồng thời.
- `memoryBudgetBytes`: giới hạn tổng reservation bộ nhớ của các tác vụ.
- `maxTaskReservationBytes`: giới hạn riêng cho một tác vụ để tránh một job chiếm gần hết ngân sách.
- `queueCapacity`: giới hạn số tác vụ chờ.
- `maxQueuedPayloadBytes`: giới hạn tổng payload được giữ trong queue nếu queue lưu dữ liệu trong heap.

Tác vụ chỉ được dispatch khi thỏa tất cả các điều kiện cần thiết. Không nên nhận hàng nghìn payload lớn rồi mới chờ semaphore ở worker; chính hàng đợi đã có thể làm heap cạn trước khi tác vụ bắt đầu.

## 5. Ví dụ triển khai memory reservation bằng lease

Java không có một weighted semaphore theo byte trong thư viện chuẩn. Có thể tạo một bộ quản lý reservation đơn giản. Mỗi tác vụ đặt trước ngân sách; khi hoàn tất, lease được đóng để trả lại phần đã đặt.

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class MemoryBudget {
    private final long limitBytes;
    private long reservedBytes;

    MemoryBudget(long limitBytes) {
        if (limitBytes <= 0) {
            throw new IllegalArgumentException("limitBytes must be positive");
        }
        this.limitBytes = limitBytes;
    }

    synchronized Lease tryReserve(long bytes) {
        if (bytes <= 0 || bytes > limitBytes - reservedBytes) {
            return null;
        }
        reservedBytes += bytes;
        return new Lease(this, bytes);
    }

    private synchronized void release(long bytes) {
        reservedBytes -= bytes;
        if (reservedBytes < 0) {
            throw new IllegalStateException("Memory reservation underflow");
        }
    }

    synchronized long reservedBytes() {
        return reservedBytes;
    }

    static final class Lease implements AutoCloseable {
        private final MemoryBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(MemoryBudget owner, long bytes) {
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

Ví dụ sử dụng trong tác vụ đồng bộ:

```java
MemoryBudget budget = new MemoryBudget(224L * 1024 * 1024);
long estimatedBytes = estimateTaskMemory(request);

MemoryBudget.Lease lease = budget.tryReserve(estimatedBytes);
if (lease == null) {
    throw new OverloadedException("Không đủ memory budget để nhận tác vụ");
}

try (MemoryBudget.Lease reservation = lease) {
    processInBoundedBatches(request);
}
```

`try-with-resources` bảo đảm reservation được trả khi xử lý thành công hoặc ném exception. `Lease.close()` idempotent để tránh trả lại reservation hai lần. Bộ quản lý trên chỉ theo dõi ngân sách logic; nó không đo heap thực và không ngăn JVM cấp phát vượt reservation.

### 5.1. Đưa tác vụ vào executor

Với tác vụ bất đồng bộ, reservation phải được giữ từ lúc admission cho đến khi tác vụ thực sự kết thúc. Nếu executor từ chối tác vụ trước khi nhận, caller phải trả reservation ngay:

```java
MemoryBudget.Lease lease = budget.tryReserve(estimatedBytes);
if (lease == null) {
    rejectAsOverloaded(request);
    return;
}

try {
    executor.execute(() -> {
        try (MemoryBudget.Lease reservation = lease) {
            processInBoundedBatches(request);
        } catch (Exception e) {
            recordTaskFailure(e);
        }
    });
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    lease.close();
    rejectAsOverloaded(request);
}
```

Đây là ví dụ tối giản khi task được executor nhận và chạy đến completion. Nếu hệ thống hỗ trợ hủy task đang nằm trong queue, phải có cancellation hook bảo đảm reservation được trả khi task bị loại khỏi queue trước khi chạy. Nếu task đã chạy, không trả reservation chỉ vì gửi tín hiệu interrupt; phải chờ task thực sự dừng sử dụng bộ nhớ. Việc release sớm có thể làm scheduler cấp ngân sách cho task mới trong khi task cũ vẫn còn giữ object.

### 5.2. Tăng reservation theo giai đoạn

Một tác vụ có thể bắt đầu với 5 MiB nhưng cần thêm 30 MiB khi tạo output. Có thể cho phép lease mở rộng reservation bằng thao tác `tryGrow(delta)`. Nếu không đủ ngân sách, tác vụ phải chuyển sang streaming, chia batch nhỏ hơn, ghi tạm ra storage hoặc dừng với lỗi quá tải có kiểm soát.

Không nên để tác vụ giữ reservation nhỏ nhưng tự do cấp phát vượt xa con số đó. Khi dùng ước lượng, hãy theo dõi sai lệch giữa reservation và mức peak thực tế; tăng margin hoặc thay đổi cách xử lý nếu sai lệch thường xuyên.

## 6. Admission control và hàng đợi có giới hạn

Memory budget chỉ bảo vệ được hệ thống nếu kiểm soát được thời điểm tác vụ được nhận. Một request có thể tiêu thụ bộ nhớ ngay trong lúc chờ, trước cả khi worker bắt đầu.

### 6.1. Admission trước khi materialize payload

Nếu có thể, hãy kiểm tra kích thước request, quota và ngân sách trước khi đọc toàn bộ body vào heap. Với HTTP upload, có thể dùng content length khi đáng tin cậy, nhưng vẫn cần giới hạn số byte thực đọc vì header có thể thiếu hoặc không phản ánh chính xác body. Khi kích thước chưa biết, đọc theo stream với giới hạn byte và dừng khi vượt mức.

Không nên làm theo trình tự: nhận request → deserialize toàn bộ payload lớn → đưa object graph vào queue → chờ memory permit. Cách này đã tiêu thụ heap trước admission. Thay vào đó: kiểm tra giới hạn → reserve ngân sách → đọc/parse theo stream hoặc batch → xử lý → release.

### 6.2. Queue cũng tiêu thụ bộ nhớ

Một queue chứa 2.000 request object có thể giữ payload, header, callback, future và context của từng request. Dù chỉ có 8 worker chạy, queue vẫn có thể giữ lượng heap lớn.

Các giới hạn nên có:

- Số phần tử tối đa trong queue.
- Tổng byte payload tối đa được giữ trong queue.
- Kích thước tối đa cho một item.
- Thời gian chờ tối đa trước khi job hết hạn.
- Số item tối đa theo tenant hoặc loại công việc.

Nếu queue chỉ giữ ID hoặc metadata nhỏ và payload nằm ở storage bên ngoài, chi phí heap có thể thấp hơn. Tuy nhiên, việc đọc lại payload cần có giới hạn I/O và thời gian chờ.

### 6.3. Backpressure và phản hồi quá tải

Khi không đủ memory budget, hệ thống có thể:

- Trả HTTP 429 hoặc 503 với thông tin retry phù hợp.
- Đưa job vào durable queue có giới hạn và chỉ giữ ID/metadata nhỏ trong heap.
- Yêu cầu producer giảm tốc độ gửi.
- Tạm dừng consumer cho đến khi có reservation.
- Hủy job đã hết deadline hoặc có thể bỏ theo semantics nghiệp vụ.

Không nên chờ vô hạn trên một semaphore trong request thread. Chờ dài vẫn giữ request object, context và một số tài nguyên khác. Hãy đặt acquisition timeout và giới hạn tổng thời gian request.

## 7. Giảm bộ nhớ cần thiết của mỗi tác vụ

Giảm memory per task thường đem lại hiệu quả tốt hơn chỉ tăng heap hoặc giảm số worker.

### 7.1. Streaming thay vì giữ toàn bộ dữ liệu

Nếu input lớn, đọc và xử lý từng phần thay vì `readAllBytes()` hoặc deserialize toàn bộ thành một object graph. Với output, ghi dần vào stream hoặc file thay vì tích lũy toàn bộ trong `List` hoặc `ByteArrayOutputStream`.

Ví dụ xử lý file theo buffer cố định:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

void processFile(Path path) throws java.io.IOException {
    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(path)) {
        int read;
        while ((read = input.read(buffer)) != -1) {
            processChunk(buffer, read);
        }
    }
}
```

Ví dụ dùng một buffer 64 KiB và xử lý từng chunk. `processChunk` không được giữ lại tham chiếu tới buffer nếu buffer sẽ được ghi đè ở lần đọc tiếp theo. Nếu cần lưu dữ liệu bất đồng bộ, phải sao chép phần dữ liệu cần giữ hoặc chuyển ownership của một buffer riêng.

### 7.2. Batch nhỏ và bỏ tham chiếu sớm

Nếu xử lý 100.000 record, chia thành các batch nhỏ và giải phóng collection của batch sau khi commit. Không giữ cả input list, transformed list và output list cùng lúc nếu có thể truyền dữ liệu theo pipeline.

```java
while (hasNextBatch()) {
    List<Record> batch = readNextBatch(500);
    List<Result> results = transform(batch);
    writeResults(results);
    // Khi không còn tham chiếu tới batch/results, GC có thể thu hồi chúng.
}
```

Không cần gọi `System.gc()` sau mỗi batch. Hãy thiết kế scope và bỏ tham chiếu; GC sẽ quyết định thời điểm thu hồi theo collector và áp lực bộ nhớ.

### 7.3. Tránh nhân đôi dữ liệu

Một pipeline có thể vô tình giữ đồng thời:

- Byte array gốc.
- String đã decode.
- Object graph đã deserialize.
- Collection đã transform.
- JSON output string.
- Byte array sau encode.

Nếu mỗi bản sao có kích thước gần payload, peak live memory có thể gấp nhiều lần kích thước input. Dùng streaming parser, ghi output theo chunk, tái sử dụng buffer có giới hạn hoặc chuyển đổi tại chỗ khi semantics cho phép.

### 7.4. Giới hạn collection, cache và kết quả

Không để một tác vụ tạo `HashMap` hoặc `ArrayList` không giới hạn theo input. Đặt max records, max unique keys, max result size và quy tắc truncate/paginate. Nếu nghiệp vụ yêu cầu kết quả lớn, hãy stream kết quả hoặc ghi vào storage thay vì giữ toàn bộ trong heap.

## 8. Kết hợp memory budget với CPU, thread và connection pool

Một tác vụ thường giữ nhiều tài nguyên cùng lúc. Giới hạn concurrency chỉ theo heap có thể vẫn làm cạn CPU hoặc connection pool. Ngược lại, giới hạn CPU quá thấp có thể khiến tác vụ giữ object lâu hơn, làm tăng số byte sống đồng thời.

| Ngân sách | Giới hạn cần đặt | Chỉ số theo dõi |
|---|---|---|
| Heap per task | Reservation theo peak live memory | Reservation bytes, heap live set, allocation/task |
| Tổng heap tác vụ | `memoryBudgetBytes` | Reserved bytes, rejected admission, heap after GC |
| CPU | Worker count, CPU quota, time slice | CPU time/task, throttling, runnable queue |
| Thread | Max platform threads, executor capacity | Thread count, active worker, queue depth |
| Database | Connection pool max, acquisition timeout | Active/idle/pending, acquisition latency |
| Direct/off-heap | Buffer pool capacity và max buffer size | Direct memory, buffer count/capacity |
| Queue | Capacity theo item và byte | Queue depth, queued payload bytes, oldest age |

Concurrency thực tế nên là mức nhỏ nhất mà các ngân sách cho phép:

\[
N_{safe}=\min(N_{memory},N_{CPU},N_{connections},N_{threads},N_{service})
\]

Đây là cách diễn đạt khái niệm. Một số giới hạn là số lượng, một số là tỷ lệ hoặc quota; cần quy đổi về mức concurrency tương ứng trước khi lấy minimum.

### 8.1. Quan hệ giữa arrival rate, thời gian xử lý và số tác vụ đang sống

Định luật Little cho biết trong trạng thái ổn định:

\[
L=\lambda W
\]

Trong đó `L` là số tác vụ trung bình trong hệ thống, `λ` là arrival rate và `W` là thời gian trung bình một tác vụ ở trong hệ thống. Nếu mỗi tác vụ giữ trung bình `M` byte, lượng bộ nhớ giữ bởi các tác vụ có thể xấp xỉ:

\[
H_{tasks}\approx L\times M=\lambda W M
\]

Đây là ước lượng trung bình; để thiết kế an toàn cần xét burst, percentile kích thước, queue retention và peak live memory. Khi hệ thống quá tải và `W` tăng do chờ, số tác vụ đang giữ dữ liệu cũng tăng, làm heap tăng tiếp. Đây là vòng lặp có thể dẫn đến GC pressure và latency cao hơn.

### 8.2. Không giữ resource lâu hơn cần thiết

Nếu tác vụ cần parse file rồi mới gọi một API từ xa, hãy đóng file trước khi chờ API nếu dữ liệu cần thiết đã được đọc xong. Nếu cần query database và sau đó tính toán CPU lâu, trả connection lease về pool trước khi thực hiện phần tính toán độc lập. Giảm thời gian giữ resource làm tăng khả năng phục vụ mà không cần tăng pool size.

## 9. Quan sát và điều chỉnh memory budget

Nên theo dõi cả ngân sách logic và số liệu JVM/container. Không dùng một chỉ số heap để đại diện cho toàn bộ memory footprint.

| Nhóm metric | Chỉ số gợi ý | Mục đích |
|---|---|---|
| Admission | Accepted/rejected, reservation bytes, reservation failure | Biết ngân sách có đang chặn tải không |
| Tác vụ | Active task count, estimated bytes/task, task duration | So sánh reservation với thời gian sống thực tế |
| Queue | Depth, queued payload bytes, oldest item age | Phát hiện backlog giữ heap |
| Heap | Used/committed/max, heap after GC, live set | Theo dõi áp lực heap và object retention |
| Allocation | Bytes/op, allocation rate, top allocation sites | Tìm nơi tạo object nhiều |
| GC | Pause, frequency, promotion, old-gen occupancy | Phát hiện GC pressure và promotion bất thường |
| Native/container | RSS, cgroup memory current/max, direct memory, OOM event | Đối chiếu heap với memory limit thực tế |

### 9.1. Dùng JFR và allocation profiler

Java Flight Recorder có thể ghi allocation event, GC event, thread và thời gian xử lý. Allocation profiling giúp tìm method tạo nhiều object; heap dump và dominator tree giúp tìm object đang được giữ sống bởi collection, cache, queue hoặc static reference.

Khi so sánh nhiều mức concurrency, hãy ghi nhận heap sau GC ở cùng điều kiện tải và cùng khoảng thời gian. Nếu heap after GC tăng gần tuyến tính theo số tác vụ, có thể mỗi tác vụ đang giữ một lượng object đáng kể. Nếu allocation rate tăng nhưng heap after GC ổn định, vấn đề có thể là allocation churn và GC overhead thay vì retention.

### 9.2. Hiệu chỉnh reservation

So sánh `estimatedBytes` với peak live memory đo được. Nếu reservation thường thấp hơn peak, tăng hệ số dự phòng hoặc phân loại tác vụ theo kích thước. Nếu reservation cao hơn nhiều so với mức dùng thực tế, có thể giảm reservation để tăng throughput, nhưng phải kiểm tra percentile lớn và burst.

Không tự động điều chỉnh ngân sách chỉ theo một snapshot heap. GC có thể chưa chạy, workload có thể đang ở pha thấp điểm và heap committed không đồng nghĩa heap live. Dùng nhiều cửa sổ đo, tải đại diện và kiểm tra container memory trước khi thay đổi giới hạn.

## 10. Ví dụ chẩn đoán: heap tăng khi tăng concurrency

Một dịch vụ xử lý file có `-Xmx` 1 GiB. Khi chạy 4 tác vụ, heap ổn định. Khi tăng lên 24 tác vụ, GC chạy thường xuyên, p99 latency tăng và container bắt đầu gần memory limit.

Quy trình điều tra:

1. Đo peak live memory của một tác vụ với file nhỏ, trung bình và lớn.
2. Kiểm tra mỗi tác vụ có giữ đồng thời byte array, decoded string, object graph và output list hay không.
3. Xem queue có giữ payload của các tác vụ chưa chạy hay không.
4. Đo heap after GC theo từng mức concurrency và kiểm tra object retention.
5. Đối chiếu RSS/cgroup memory để xác định phần tăng nằm trong heap hay native/off-heap.
6. Tính lại memory budget sau khi dành headroom cho cache, non-heap, direct buffer, stack và process khác.
7. Giới hạn concurrency theo byte reservation, không chỉ theo số worker.
8. Chuyển file processing sang streaming và batch nhỏ để giảm peak live memory.
9. Giới hạn queue theo số item và tổng payload bytes; reject/backpressure khi vượt ngân sách.
10. Chạy lại tải hỗn hợp để xác nhận throughput, p99, GC và container memory đều ổn định.

Ví dụ, nếu peak live memory của tác vụ file lớn là 40 MiB và ngân sách tác vụ là 240 MiB, giới hạn theo bộ nhớ là 6 tác vụ. Nếu tác vụ nhỏ chỉ cần 8 MiB, weighted budget có thể cho phép nhiều tác vụ nhỏ hơn cùng chạy, miễn là tổng reservation không vượt 240 MiB và các giới hạn CPU/connection khác vẫn được đáp ứng.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ giới hạn số worker | Tác vụ lớn có thể vượt heap budget | Dùng weighted reservation theo byte |
| Chia `-Xmx` cho kích thước trung bình | Bỏ qua live set nền và peak task | Dành baseline, headroom và đo percentile |
| Chỉ giới hạn worker nhưng queue không giới hạn | Queue giữ payload làm heap tăng | Bounded queue theo item và byte |
| Deserialize toàn bộ trước admission | Heap đã tăng trước khi kiểm tra budget | Admission trước materialization, streaming |
| Dùng allocation bytes thay cho live memory | Ước lượng concurrency sai | Đo peak live set và retention |
| Cho rằng memory limit container bằng heap max | OOM dù heap chưa đầy | Dành chỗ cho native, stack, direct và process khác |
| Release reservation ngay khi task bị interrupt | Task vẫn có thể đang dùng object | Release sau khi task thực sự kết thúc |
| Không xử lý executor rejection | Reservation bị giữ mà task không chạy | Release khi enqueue thất bại |
| Giữ connection/lock trong lúc chờ queue hoặc I/O | Pool cạn và tác vụ giữ bộ nhớ lâu hơn | Acquire gần thời điểm dùng, release sớm |
| Gọi `System.gc()` sau mỗi batch | Tăng pause và giảm throughput | Quản lý scope, bỏ tham chiếu và đo GC |
| Dùng một estimate cho mọi kích thước input | Job lớn làm vượt ngân sách | Phân loại size, weighted estimate và max task size |

## 12. Checklist thiết kế giới hạn bộ nhớ cho tác vụ đồng thời

Trước khi triển khai, hãy trả lời:

1. Heap live set nền của ứng dụng là bao nhiêu khi tải bình thường và tải đỉnh?
2. Memory limit của container và `-Xmx` có khoảng headroom phù hợp không?
3. Tác vụ giữ những object nào ở từng giai đoạn và peak live memory là bao nhiêu?
4. Input có thể được stream hoặc xử lý theo batch không?
5. Có bản sao dữ liệu nào cùng tồn tại không cần thiết không?
6. Reservation theo byte có phản ánh kích thước tác vụ thực tế không?
7. Có giới hạn số tác vụ, tổng reservation, max reservation/task và queue bytes không?
8. Admission diễn ra trước khi deserialize/materialize payload chưa?
9. Executor rejection, timeout, cancellation và shutdown có trả reservation đúng lúc không?
10. Connection, buffer, lock và thread có được release ở ranh giới chunk phù hợp không?
11. Có metric reservation, queue bytes, heap after GC, allocation rate và cgroup memory không?
12. Đã load test với nhiều kích thước input và burst traffic chưa?

## Kết luận

Giới hạn bộ nhớ của tác vụ chạy đồng thời cần dựa trên peak live memory và ngân sách thực sự còn lại của ứng dụng. `-Xmx` chỉ giới hạn heap; container memory còn bao gồm non-heap, native, direct buffer, stack và các process khác. Vì vậy, hãy trừ live set nền và headroom trước khi xác định ngân sách dành cho tác vụ.

Kết hợp giới hạn concurrency với weighted memory reservation, bounded queue và admission control để tổng lượng bộ nhớ dự kiến không vượt ngân sách. Giảm peak memory bằng streaming, batching và tránh nhân đôi dữ liệu; giữ reservation cho đến khi tác vụ thực sự kết thúc; theo dõi heap, allocation, GC và cgroup memory để hiệu chỉnh. Cách làm này giúp ứng dụng duy trì throughput mà không đánh đổi sự ổn định của heap và container.
