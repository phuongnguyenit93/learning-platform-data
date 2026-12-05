# Quyền truy cập bộ nhớ theo thread và an toàn khi đóng phạm vi

Bộ nhớ off-heap và tài nguyên native thường được dùng khi ứng dụng cần trao đổi dữ liệu với hệ điều hành, thư viện native, thiết bị hoặc xử lý buffer lớn. Khác với object trên Java heap, vùng nhớ native không được thu hồi đơn giản chỉ bằng cách chờ GC thu gom object Java. Ứng dụng cần quản lý rõ ai sở hữu vùng nhớ, thread nào được phép truy cập và thời điểm vùng nhớ được giải phóng.

Trong Java Foreign Function & Memory API (FFM API), `MemorySegment` biểu diễn một vùng nhớ và `Arena` quản lý vòng đời của các segment được cấp phát từ nó. Arena có thể bị giới hạn cho một thread (*confined*) hoặc cho phép nhiều thread truy cập (*shared*). Chọn đúng loại arena giúp phát hiện truy cập sai thread, tránh dùng vùng nhớ sau khi đóng và tổ chức shutdown an toàn.

Điểm cốt lõi là **quyền truy cập đa thread và an toàn dữ liệu là hai vấn đề riêng**. Shared arena cho phép nhiều thread truy cập segment, nhưng không tự đồng bộ các thao tác đọc/ghi. Đồng thời, đóng arena sẽ kết thúc vòng đời của các segment thuộc arena đó; mọi worker đang sử dụng vùng nhớ phải được dừng hoặc hoàn tất trước khi owner đóng phạm vi.

## 1. Bộ nhớ off-heap có vòng đời riêng

Java heap chứa object được quản lý bởi JVM và GC. Off-heap là bộ nhớ nằm ngoài heap, thường được cấp phát bởi JVM hoặc thư viện native. Các ví dụ thường gặp:

- Direct `ByteBuffer` dùng cho I/O hoặc trao đổi dữ liệu với native code.
- Native memory được cấp phát qua FFM API.
- Bộ nhớ do thư viện JNI hoặc thư viện hệ thống quản lý.
- Vùng nhớ ánh xạ file hoặc thiết bị.
- Buffer và cấu trúc native được client, driver hoặc framework tạo ra.

Off-heap giúp tránh một số lần copy giữa heap và native, hoặc đáp ứng yêu cầu của API native. Tuy nhiên, bộ nhớ này vẫn chiếm RAM của process/container. Nếu cấp phát mà không giới hạn, ứng dụng có thể bị OOM kill dù Java heap còn nhiều dung lượng.

Đối với vùng nhớ native, cần quản lý ít nhất bốn yếu tố:

1. **Ownership:** thành phần nào chịu trách nhiệm giải phóng vùng nhớ?
2. **Lifetime:** vùng nhớ bắt đầu và kết thúc ở scope nào?
3. **Thread access:** thread nào được quyền đọc/ghi hoặc đóng vùng nhớ?
4. **Synchronization:** nếu nhiều thread truy cập cùng vùng nhớ, cơ chế nào bảo vệ dữ liệu khỏi race condition?

## 2. MemorySegment và Arena trong FFM API

FFM API cung cấp cách làm việc có kiểm soát với vùng nhớ native. API nằm trong package `java.lang.foreign` và được hoàn thiện trong JDK 22. Các phiên bản JDK trước đó từng cung cấp API này dưới dạng preview/incubator với tên và chữ ký có thể thay đổi; cần dùng tài liệu đúng phiên bản runtime.

Hai thành phần chính:

- `MemorySegment`: mô tả một vùng nhớ có kích thước xác định. Segment hỗ trợ truy cập có kiểm tra giới hạn, alignment và vòng đời.
- `Arena`: quản lý việc cấp phát và giải phóng các segment. Đóng arena sẽ kết thúc hiệu lực của các segment thuộc arena và giải phóng bộ nhớ do arena quản lý.

Ví dụ cấp phát và sử dụng vùng nhớ native:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024, 8);

    segment.set(ValueLayout.JAVA_INT, 0, 42);
    int value = segment.get(ValueLayout.JAVA_INT, 0);

    System.out.println(value);
}
```

`arena.allocate(1024, 8)` cấp phát vùng nhớ 1.024 byte với alignment 8 byte. Khi thoát khỏi `try`, arena được đóng; segment không còn hợp lệ để truy cập. `try-with-resources` đảm bảo cleanup vẫn chạy khi thân khối `try` ném exception.

Không trả `MemorySegment` ra khỏi một hàm nếu arena sở hữu segment sẽ bị đóng trước khi caller sử dụng xong. Nếu cần trả vùng nhớ ra ngoài, phải thiết kế rõ ai giữ arena và ai đóng nó, hoặc sao chép dữ liệu sang vùng nhớ có vòng đời phù hợp.

## 3. Confined Arena: giới hạn truy cập vào một thread

### 3.1. Ngữ nghĩa thread confinement

`Arena.ofConfined()` tạo arena gắn với thread gọi phương thức. Các segment được cấp phát từ arena chỉ có thể được truy cập bởi thread sở hữu arena. Arena confined cũng phải được đóng bởi thread sở hữu.

Nếu một thread khác cố truy cập segment thuộc confined arena, FFM API sẽ từ chối thao tác bằng exception thay vì cho phép truy cập không được bảo vệ. Quy tắc này giúp phát hiện sớm việc chia sẻ nhầm vùng nhớ qua executor, callback hoặc thread nền.

### 3.2. Khi nào phù hợp?

Confined arena phù hợp khi toàn bộ vòng đời vùng nhớ nằm trong một thread:

- Một request được xử lý tuần tự trong cùng worker.
- Một phép tính native chạy đồng bộ và hoàn tất trước khi method trả về.
- Một thao tác parse/encode dùng buffer tạm thời trong một scope ngắn.
- Một tác vụ batch chạy trên một thread và giải phóng vùng nhớ trước khi chuyển sang bản ghi tiếp theo.

Ví dụ:

```java
void processRecord(byte[] input) {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment nativeCopy = arena.allocate(input.length, 8);
        MemorySegment.copy(
                MemorySegment.ofArray(input), 0,
                nativeCopy, 0,
                input.length);

        callNativeProcessor(nativeCopy);
    }
    // Native memory được giải phóng khi scope kết thúc.
}
```

Trong ví dụ, vùng nhớ chỉ tồn tại trong lúc `processRecord` chạy trên thread hiện tại. `callNativeProcessor` phải hoàn tất việc sử dụng segment trước khi trả về; nếu native code giữ lại địa chỉ để dùng bất đồng bộ sau đó, scope này không còn an toàn.

### 3.3. Không chuyển segment confined sang worker khác

Ví dụ sau có lỗi thiết kế:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(4096);
    executor.submit(() -> consume(segment));
}
```

Task chạy trên thread của executor, khác thread sở hữu arena. Khi `consume` truy cập segment, thao tác bị từ chối do vi phạm thread confinement. Ngoài ra, scope của arena có thể kết thúc trước khi task bắt đầu chạy.

Nếu worker cần dữ liệu, có hai hướng:

- Sao chép dữ liệu cần thiết sang heap object hoặc buffer có vòng đời do worker sở hữu.
- Dùng shared arena khi thực sự cần chia sẻ vùng nhớ native, đồng thời quản lý đồng bộ và lifetime của worker.

Không chuyển một segment confined sang thread khác chỉ vì task được submit trước khi đóng arena. Thứ tự submit không thay đổi quyền sở hữu thread của arena.

## 4. Shared Arena: cho phép nhiều thread truy cập

### 4.1. Ngữ nghĩa

`Arena.ofShared()` tạo arena cho phép truy cập từ nhiều thread. Khác với confined arena, shared arena không gắn quyền truy cập segment vào một thread duy nhất; arena có thể được đóng từ thread bất kỳ theo hợp đồng API.

Shared arena phù hợp khi nhiều worker cần đọc hoặc xử lý chung một vùng nhớ native trong một khoảng thời gian có kiểm soát. Vòng đời arena thường thuộc service hoặc một thành phần quản lý cấp cao hơn các worker.

Ví dụ đọc segment từ worker:

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(1024, 8);
    segment.set(ValueLayout.JAVA_INT, 0, 123);

    Future<Integer> result = executor.submit(
            () -> segment.get(ValueLayout.JAVA_INT, 0));

    int value = result.get();
    System.out.println(value);
}
```

Task đọc segment trong khi arena còn mở. `Future.get()` chờ task hoàn tất trước khi scope đóng arena. Việc submit task trước đó và lấy kết quả qua `Future` cũng tạo quan hệ đồng bộ theo hợp đồng của executor/future, giúp worker quan sát dữ liệu được ghi trước khi submit.

### 4.2. Shared không đồng nghĩa thread-safe

Shared arena cho phép nhiều thread truy cập vùng nhớ; nó không tự bảo vệ dữ liệu khỏi ghi đồng thời. Nếu hai worker cùng ghi một vùng hoặc một worker đọc trong khi worker khác cập nhật, ứng dụng cần cơ chế đồng bộ.

Ví dụ, dùng lock để bảo vệ một giá trị native:

```java
final Object lock = new Object();

void update(MemorySegment segment, int nextValue) {
    synchronized (lock) {
        segment.set(ValueLayout.JAVA_INT, 0, nextValue);
    }
}

int read(MemorySegment segment) {
    synchronized (lock) {
        return segment.get(ValueLayout.JAVA_INT, 0);
    }
}
```

Mọi thread truy cập vùng dữ liệu này phải dùng cùng lock. Nếu có thread truy cập trực tiếp mà bỏ qua lock, bảo vệ trên không còn đầy đủ.

Với cấu trúc dữ liệu phức tạp, cần xác định vùng nào có thể đọc song song, vùng nào cần độc quyền ghi và cách công bố dữ liệu mới. Có thể dùng lock, read/write lock, message passing hoặc `VarHandle` với memory ordering phù hợp. Không nên dựa vào việc native memory “nằm ngoài heap” để cho rằng nó tự an toàn khi truy cập đồng thời.

### 4.3. Chia vùng nhớ theo worker

Nếu mỗi worker có thể xử lý một vùng riêng, hãy cấp phát các slice không chồng lấn thay vì để nhiều thread ghi cùng offset:

```java
try (Arena arena = Arena.ofShared()) {
    long bytesPerWorker = 4096;
    MemorySegment memory = arena.allocate(bytesPerWorker * workerCount, 8);

    List<Future<?>> tasks = new ArrayList<>();
    for (int i = 0; i < workerCount; i++) {
        long offset = i * bytesPerWorker;
        MemorySegment slice = memory.asSlice(offset, bytesPerWorker);
        tasks.add(executor.submit(() -> processPartition(slice)));
    }

    for (Future<?> task : tasks) {
        task.get();
    }
}
```

Các slice có cùng arena và cùng lifetime, nhưng phạm vi byte không chồng lấn. Điều này giảm nguy cơ ghi đè lẫn nhau. Nếu worker trao đổi dữ liệu giữa các partition, vẫn cần giao thức đồng bộ hoặc bước hợp nhất sau khi task hoàn tất.

Ví dụ trên giả định `workerCount` và kích thước cấp phát đã được kiểm tra để không tràn số khi nhân, executor vẫn hoạt động và mọi task kết thúc trước khi arena đóng. Trong code production, cần xử lý exception, cancellation và interruption cho từng future.

## 5. Lifetime của segment và thời điểm đóng arena

### 5.1. Đóng arena làm segment hết hiệu lực

Segment được cấp phát từ arena chỉ hợp lệ trong lifetime của arena. Khi arena đóng, các segment và slice phụ thuộc vào arena đó không còn được phép truy cập. Một thao tác truy cập sau khi đóng sẽ bị từ chối bởi kiểm tra lifetime của FFM API.

Điều này ngăn một số lỗi dùng vùng nhớ sau khi giải phóng (*use-after-free*) ở cấp Java. Tuy nhiên, nếu native code giữ raw address và tiếp tục sử dụng sau khi arena đóng, kiểm tra ở Java không thể tự bảo vệ đoạn native code đó. Hợp đồng native phải bảo đảm không giữ hoặc dùng địa chỉ sau khi quyền sở hữu kết thúc.

### 5.2. Close theo thứ tự phụ thuộc

Nếu worker sử dụng segment, worker phụ thuộc vào arena. Vì vậy, worker phải kết thúc trước khi arena bị đóng:

```mermaid
flowchart TD
    A[Ngừng nhận công việc mới] --> B[Chờ worker đang dùng segment]
    B --> C[Xác nhận task hoàn tất hoặc đã dừng]
    C --> D[Đóng Arena]
    D --> E[Native memory được giải phóng]
```

Không đóng arena trước rồi hy vọng task sẽ tự dừng. Sau khi đóng, các truy cập tiếp theo có thể thất bại; nếu native code đang giữ địa chỉ, hậu quả có thể nghiêm trọng hơn.

### 5.3. Confined và shared khi đóng

| Loại arena | Ai được truy cập segment? | Ai được đóng? | Cách tổ chức vòng đời |
|---|---|---|---|
| Confined | Thread sở hữu arena | Thread sở hữu arena | Tạo, dùng và đóng trong cùng thread/scope |
| Shared | Nhiều thread | Thread bất kỳ theo API | Một lifecycle owner đóng sau khi tất cả consumer kết thúc |

Shared arena giải quyết giới hạn truy cập thread, không thay thế trách nhiệm điều phối shutdown. Đóng shared arena trong khi worker vẫn có thể truy cập sẽ tạo lỗi lifetime và có thể làm công việc đang chạy thất bại. Hãy drain hoặc dừng worker trước khi đóng.

Khi đóng shared arena, API có thể chờ các thao tác truy cập segment đang diễn ra hoàn tất trước khi giải phóng vùng nhớ. Việc chờ này không thay thế bước drain executor: task còn nằm trong queue hoặc bắt đầu truy cập sau khi arena đã đóng vẫn có thể thất bại. Vì vậy, hãy ngừng submit và chờ toàn bộ task dùng segment kết thúc trước khi gọi `close()`.

### 5.4. Slice và segment dẫn xuất

`asSlice()` tạo segment con trỏ tới một phần của vùng nhớ gốc. Slice không có vòng đời độc lập; nó phụ thuộc arena và segment gốc. Nếu arena đóng, mọi slice liên quan cũng hết hiệu lực.

Không lưu slice vào cache hoặc collection có lifetime dài hơn arena. Nếu dữ liệu cần tồn tại lâu hơn, sao chép sang arena có scope dài hơn hoặc chuyển sang cấu trúc heap được quản lý phù hợp.

## 6. Mẫu shutdown an toàn với executor

Một service có thể sở hữu shared arena và dùng executor để chạy worker xử lý segment. Shutdown cần theo thứ tự:

1. Ngừng nhận request hoặc task mới.
2. Ngăn producer tạo thêm task dùng vùng nhớ.
3. Chờ các task đang chạy hoàn tất trong deadline xác định.
4. Nếu hết deadline, yêu cầu hủy và chờ worker phản hồi interruption/cancellation.
5. Chỉ đóng arena khi không còn task nào được phép truy cập segment.
6. Đóng các dependency native khác theo thứ tự vòng đời.

Ví dụ minh họa:

```java
final class NativeWorkerService implements AutoCloseable {
    private final Arena arena = Arena.ofShared();
    private final ExecutorService executor = Executors.newFixedThreadPool(4);
    private final MemorySegment workspace = arena.allocate(1 << 20, 8);
    private volatile boolean accepting = true;

    Future<?> submit(Job job) {
        if (!accepting) {
            throw new RejectedExecutionException("Service is stopping");
        }
        return executor.submit(() -> process(job, workspace));
    }

    @Override
    public void close() throws InterruptedException {
        accepting = false;
        executor.shutdown();

        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Workers still use native memory; arena remains open");
            }
        }

        arena.close();
    }
}
```

Đây là skeleton minh họa, cần hoàn thiện theo lifecycle framework và cơ chế submit thực tế. Trong production, thao tác kiểm tra `accepting` và submit cần được đồng bộ để tránh race giữa request mới và shutdown. Nếu `close()` không thể xác nhận worker đã dừng, ví dụ giữ arena mở và báo lỗi; không được đóng vùng nhớ trong khi task vẫn có thể truy cập.

`shutdownNow()` chỉ gửi yêu cầu interrupt tới task đang chạy và trả về các task chưa bắt đầu; nó không bảo đảm mọi task dừng ngay. Worker phải phản hồi interruption, có timeout cho I/O/native call và không bỏ qua cancellation. Nếu native call không thể hủy an toàn, cần thiết kế deadline và cơ chế cô lập riêng thay vì đóng arena đang được native code sử dụng.

### 6.1. Tránh race khi submit và shutdown

Ví dụ skeleton ở trên cần một cổng đồng bộ để bảo đảm không có task mới được submit sau khi shutdown đã bắt đầu. Một cách đơn giản là dùng lock quanh kiểm tra trạng thái và submit:

```java
private final Object lifecycleLock = new Object();

Future<?> submit(Job job) {
    synchronized (lifecycleLock) {
        if (!accepting) {
            throw new RejectedExecutionException("Service is stopping");
        }
        return executor.submit(() -> process(job, workspace));
    }
}

void stopAccepting() {
    synchronized (lifecycleLock) {
        accepting = false;
    }
}
```

Shutdown gọi `stopAccepting()` trước `executor.shutdown()`. Việc submit và đổi trạng thái được tuần tự hóa trên cùng lock. Cần tránh giữ lock trong lúc chờ task hoàn tất để worker không bị chặn bởi lifecycle lock.

## 7. Direct ByteBuffer và giới hạn về thread/lifetime

`ByteBuffer.allocateDirect()` cấp phát buffer ngoài heap và thường hữu ích cho I/O. Direct buffer có thể được chia sẻ giữa các thread, nhưng `ByteBuffer` không tự cung cấp đồng bộ cho thao tác dữ liệu. Các field trạng thái như `position`, `limit` và `mark` cũng là mutable state; nhiều thread dùng chung một buffer object có thể làm thay đổi cursor của nhau.

Một số điểm cần nhớ:

- `ByteBuffer` không phải cấu trúc thread-safe cho truy cập đồng thời.
- `duplicate()` và `slice()` tạo view với trạng thái position/limit riêng, nhưng vẫn chia sẻ vùng dữ liệu nền.
- Nếu hai view ghi vào cùng vùng byte, vẫn có data race.
- Direct buffer không triển khai `AutoCloseable` để caller giải phóng deterministically bằng `try-with-resources`.
- Bộ nhớ direct buffer được JVM quản lý thu hồi khi buffer không còn được giữ và cơ chế cleanup tương ứng chạy; thời điểm thu hồi không phải deadline ứng dụng có thể dựa vào.

Ví dụ tạo buffer riêng cho mỗi worker:

```java
ByteBuffer source = ByteBuffer.allocateDirect(8192);
ByteBuffer workerView = source.duplicate();
workerView.position(0);
workerView.limit(4096);
```

`workerView` có cursor riêng nhưng không có bản sao dữ liệu. Nếu worker khác cùng ghi vào các byte tương ứng, vẫn cần phân chia vùng không chồng lấn hoặc đồng bộ.

Khi cần vòng đời native memory xác định và có kiểm tra thread/lifetime, FFM `Arena`/`MemorySegment` là lựa chọn rõ ràng hơn cho các use case phù hợp. Không dùng API nội bộ như `Unsafe.invokeCleaner` làm cơ chế giải phóng chung; API nội bộ không phải hợp đồng portable và có thể thay đổi giữa các JDK.

## 8. MemorySegment và an toàn truy cập

FFM API cung cấp một số lớp bảo vệ ở phía Java:

- **Spatial bounds:** thao tác truy cập phải nằm trong giới hạn segment.
- **Alignment:** thao tác theo layout phải đáp ứng yêu cầu alignment tương ứng.
- **Temporal bounds:** segment chỉ được truy cập trong lifetime của arena.
- **Thread access policy:** confined segment chỉ được thread sở hữu truy cập; shared segment cho phép nhiều thread truy cập.
- **Layout rõ ràng:** `ValueLayout` mô tả kiểu dữ liệu, kích thước, alignment và byte order.

Các kiểm tra này giảm rủi ro truy cập sai vùng nhớ từ Java. Chúng không thay thế kiểm tra kích thước/offset ở native API, không bảo đảm thuật toán không có race condition và không thể ngăn thư viện native dùng raw pointer sai sau khi quyền sở hữu kết thúc.

Ví dụ dùng slice để giới hạn vùng ghi:

```java
MemorySegment header = memory.asSlice(0, 64);
MemorySegment payload = memory.asSlice(64, payloadLength);

header.set(ValueLayout.JAVA_INT, 0, payloadLength);
nativeEncode(header, payload);
```

Trước khi tạo slice, phải xác nhận `64 + payloadLength` không vượt kích thước `memory`, tránh tràn số khi tính offset và bảo đảm layout/alignment phù hợp. Segment con không được phép vượt ra ngoài phạm vi segment cha.

## 9. Ngân sách và giám sát off-heap

Off-heap vẫn tính vào memory usage của process/container. Cần đặt ngân sách theo nguồn cấp phát và theo lifetime:

| Nguồn | Số liệu nên theo dõi | Kiểm soát |
|---|---|---|
| FFM Arena/MemorySegment | Tổng byte cấp phát theo arena, số arena đang mở, lifetime | Giới hạn kích thước, scope và số arena đồng thời |
| Direct ByteBuffer | Direct buffer count/capacity qua `BufferPoolMXBean` | Giới hạn direct memory, số buffer và kích thước pool |
| Mapped buffer/file | Số vùng map, dung lượng map và file handle | Đóng channel, quản lý vòng đời mapping theo API/JDK |
| JNI/native library | RSS, metric riêng của thư viện, native allocation/free | Hợp đồng ownership, API release và giới hạn native |
| Thread stack | Số platform thread và cấu hình stack | Giới hạn thread pool và concurrency |

`BufferPoolMXBean` cung cấp số liệu cho các buffer pool mà JVM công bố, thường gồm direct và mapped. Nó không phải bộ đếm tổng quát cho mọi native allocation của FFM hoặc thư viện JNI. Với các nguồn khác, cần instrumentation ở lớp cấp phát, metric riêng của thư viện và theo dõi RSS/container working set.

Không đặt `-Xmx` bằng toàn bộ memory limit. Ngân sách container cần tính heap, direct/off-heap, native library, metaspace, code cache, thread stack và headroom. Nếu heap ổn định nhưng RSS tăng, điều tra native allocation, direct buffer, mapping và thread trước khi tăng heap.

## 10. Những lỗi thường gặp

- **Dùng confined arena cho task chạy trên executor.** Worker khác thread owner nên không thể truy cập segment.
- **Cho rằng shared arena tự bảo vệ dữ liệu.** Nhiều thread có thể cùng ghi và tạo race condition.
- **Đóng arena khi worker còn chạy.** Segment hết hiệu lực trong lúc task vẫn sử dụng.
- **Trả segment ra khỏi scope đã đóng arena.** Caller nhận một vùng nhớ không còn hợp lệ.
- **Giữ slice lâu hơn segment/arena gốc.** Slice phụ thuộc lifetime của arena.
- **Coi `shutdownNow()` là bảo đảm task đã dừng.** Interrupt chỉ là yêu cầu; task/native call có thể vẫn đang chạy.
- **Bỏ qua race giữa submit và shutdown.** Task mới có thể được nhận sau khi quá trình drain đã bắt đầu.
- **Coi `duplicate()`/`slice()` của ByteBuffer là bản sao dữ liệu.** Các view vẫn chia sẻ vùng nhớ nền.
- **Dựa vào GC để giải phóng native memory đúng deadline.** GC không cung cấp thời điểm cleanup xác định cho ứng dụng.
- **Chỉ theo dõi heap.** Native memory có thể làm container OOM dù heap chưa đạt `-Xmx`.
- **Dùng raw address ngoài lifetime của segment.** Kiểm tra ở Java không bảo vệ native code sau khi quyền sở hữu đã kết thúc.

## 11. Checklist thiết kế thread access và safe close

- [ ] Đã xác định vùng nhớ thuộc heap, direct buffer, FFM hay thư viện native.
- [ ] Mỗi vùng nhớ có owner và lifecycle scope rõ ràng.
- [ ] Chọn confined arena khi tạo, dùng và đóng trong cùng thread.
- [ ] Chọn shared arena chỉ khi cần truy cập từ nhiều thread.
- [ ] Không nhầm quyền truy cập shared với đồng bộ dữ liệu.
- [ ] Mọi vùng ghi chung có lock, atomic/VarHandle hoặc giao thức phân vùng rõ ràng.
- [ ] Worker kết thúc trước khi arena đóng.
- [ ] Submit và shutdown được đồng bộ để không phát sinh consumer mới trong lúc drain.
- [ ] Cancellation, interruption và timeout được xử lý trong worker.
- [ ] Không trả segment/slice ra ngoài lifetime của arena.
- [ ] Native code không giữ raw address sau khi arena đóng.
- [ ] Theo dõi tổng off-heap/RSS cùng heap, thread và memory limit container.

Confined arena phù hợp với vùng nhớ có vòng đời trong một thread; shared arena phù hợp khi nhiều worker cần truy cập cùng vùng nhớ trong một lifetime được quản lý. Shared chỉ mở quyền truy cập, không cung cấp đồng bộ cho dữ liệu. Để đóng an toàn, hãy ngừng nhận công việc, drain hoặc dừng mọi worker, xác nhận không còn thao tác Java/native đang dùng vùng nhớ rồi mới đóng arena. Kết hợp ownership rõ ràng, giới hạn concurrency, timeout và metric off-heap sẽ giúp tránh truy cập sai thread, use-after-close và rò rỉ native memory.
