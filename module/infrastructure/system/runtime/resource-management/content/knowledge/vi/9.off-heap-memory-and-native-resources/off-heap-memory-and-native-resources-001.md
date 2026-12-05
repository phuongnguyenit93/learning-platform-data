# Phân biệt heap, direct memory, metaspace, code cache và thread stack

## Vì sao heap chưa đầy nhưng ứng dụng vẫn có thể thiếu bộ nhớ?

Một tiến trình Java sử dụng nhiều vùng nhớ với mục đích và vòng đời khác nhau. Java heap lưu phần lớn object của ứng dụng. Direct buffer có thể giữ dữ liệu ngoài heap để phục vụ I/O. Metaspace lưu metadata của class đã nạp. Code cache chứa mã máy do JIT compiler tạo ra. Platform thread cần stack riêng do runtime và hệ điều hành quản lý. Ngoài ra, thư viện native, JNI, TLS, compression và memory mapping cũng có thể sử dụng bộ nhớ ngoài heap.

Vì các vùng này không nằm hoàn toàn trong Java heap, dashboard heap có thể cho thấy còn nhiều dung lượng trong khi RSS của tiến trình tăng hoặc container chạm memory limit. Khi đó, tăng `-Xmx` có thể làm tình hình xấu hơn vì heap chiếm thêm phần ngân sách vốn cần dành cho native memory và các vùng runtime khác.

Để quản lý đúng, cần phân biệt **vùng nhớ nào đang tăng, ai cấp phát, ai giữ vòng đời, giới hạn nào áp dụng và công cụ nào đo được vùng đó**. Bài học này tập trung vào năm vùng thường gặp: heap, direct memory, metaspace, code cache và thread stack; đồng thời đặt chúng trong bức tranh native memory, process và container.

## 1. Bản đồ các vùng nhớ trong một tiến trình JVM

```mermaid
flowchart TB
    C[Container memory limit / cgroup] --> P[Tiến trình JVM]
    P --> H[Java heap]
    P --> N[Native memory]
    N --> D[Direct buffers]
    N --> M[Metaspace và compressed class space]
    N --> CC[Code cache]
    N --> TS[Platform thread stacks]
    N --> JNI[JNI và thư viện native]
    N --> RT[JVM runtime, GC, compiler, TLS, I/O]
    P --> MAP[Memory mapping và shared mappings]
```

Đây là sơ đồ khái niệm. Một số vùng có thể được ánh xạ hoặc ghi nhận khác nhau tùy JVM, hệ điều hành và công cụ đo. Container giới hạn bộ nhớ ở phạm vi cgroup; heap chỉ là một thành phần của tiến trình. Memory mapping và page cache cũng cần được hiểu theo cách kernel tính bộ nhớ, không thể cộng đơn giản mọi con số RSS thành một tổng không trùng lặp.

| Vùng nhớ | Mục đích | Cơ chế quản lý chính | Giới hạn/công cụ thường dùng |
|---|---|---|---|
| Java heap | Object và array của ứng dụng | GC thu hồi object không còn reachable | `-Xms`, `-Xmx`, `MemoryMXBean`, GC logs |
| Direct memory | Buffer ngoài heap, thường phục vụ I/O | Vòng đời buffer và cơ chế dọn dẹp của JVM; có thể quản lý qua pool | `-XX:MaxDirectMemorySize`, `BufferPoolMXBean` |
| Metaspace | Metadata của class đã nạp | Class unloading và quản lý vùng native của JVM | `-XX:MaxMetaspaceSize`, `MemoryPoolMXBean`, NMT |
| Code cache | Mã máy được JIT compiler sinh ra | JVM quản lý các vùng code cache | `-XX:ReservedCodeCacheSize`, compiler/code cache diagnostics |
| Platform thread stack | Stack frame, local và trạng thái thực thi của thread | Thread kết thúc thì stack tương ứng được giải phóng theo runtime/OS | `-Xss`, thread count, NMT, process metrics |
| Native/JNI khác | Thư viện native, TLS, compression, allocator và tài nguyên liên quan | Theo API của thư viện hoặc owner ứng dụng | NMT một phần, RSS, profiler native, metric riêng |

### 1.1. Heap, non-heap và off-heap không phải ba vùng loại trừ nhau

**Heap** là vùng lưu object Java. **Non-heap** là cách phân loại trong một số API quản lý bộ nhớ của JVM, thường phản ánh các memory pool như metaspace và code cache. **Off-heap** thường được dùng để chỉ bộ nhớ ứng dụng sử dụng ngoài Java heap, chẳng hạn direct buffer hoặc native allocation.

Các thuật ngữ này không tạo thành ba phần có thể cộng độc lập. Metaspace và code cache là bộ nhớ native của JVM, đồng thời thường xuất hiện trong nhóm non-heap. Direct buffer nằm ngoài heap nhưng không nhất thiết được thể hiện đầy đủ trong `MemoryMXBean.getNonHeapMemoryUsage()`. Thread stack và allocation từ thư viện native cũng không phải Java heap.

Vì vậy, không nên lấy `heap used + non-heap used` rồi xem đó là toàn bộ bộ nhớ của tiến trình. Cần đối chiếu với RSS, native memory, buffer pool và memory cgroup.

## 2. Java heap

Heap là vùng nhớ nơi JVM cấp phát phần lớn object và array được tạo bởi mã Java. GC theo dõi khả năng truy cập của object từ các GC roots như stack đang hoạt động, static field, JNI reference và các vùng liên quan. Object không còn reachable có thể được thu hồi trong chu kỳ GC phù hợp.

Ba chỉ số thường gặp:

- **Used**: lượng heap đang được sử dụng tại thời điểm đo.
- **Committed**: lượng heap JVM đã cam kết có thể sử dụng.
- **Max**: giới hạn heap tối đa JVM được phép sử dụng.

Các tùy chọn phổ biến:

- `-Xms`: heap ban đầu.
- `-Xmx`: heap tối đa.

Ví dụ cấu hình:

```bash
java -Xms512m -Xmx1024m -jar service.jar
```

Heap có thể tăng vì allocation rate cao, cache giữ object lâu, queue giữ request payload, hoặc object graph không được giải phóng. Heap sau GC tăng liên tục thường đáng chú ý hơn một đỉnh heap trước GC, vì đỉnh có thể chỉ phản ánh allocation tạm thời.

### 2.1. Heap không đại diện cho toàn bộ RAM

Một ứng dụng có thể dùng 700 MiB heap nhưng tiến trình có RSS 1,1 GiB vì còn direct buffer, metaspace, code cache, thread stack, native allocation và mapping. Ngược lại, heap committed có thể lớn hơn heap used nhưng các trang chưa được chạm không nhất thiết đã chiếm cùng lượng RAM vật lý.

Để quan sát heap, có thể dùng:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
```

Hoặc dùng `MemoryMXBean` và các `MemoryPoolMXBean` trong JMX. Khi cần hiểu object nào đang giữ heap, lấy heap dump và xem dominator tree/reference chain bằng công cụ phân tích heap.

## 3. Direct memory và direct buffer

### 3.1. Direct buffer là gì?

`ByteBuffer.allocateDirect(size)` tạo một direct byte buffer. Dữ liệu buffer được lưu ngoài Java heap để JVM có thể sử dụng vùng nhớ phù hợp cho một số đường I/O, giảm nhu cầu copy qua một heap buffer trong những tình huống nhất định.

Ví dụ:

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
buffer.putInt(42);
buffer.flip();
int value = buffer.getInt();
```

Biến `buffer` là object Java nằm trên heap, nhưng vùng dữ liệu mà direct buffer tham chiếu được cấp phát ngoài heap. Do đó, heap dump có thể cho thấy object `DirectByteBuffer` nhỏ trong khi native memory thực tế được giữ bởi buffer lớn hơn nhiều.

Direct buffer hữu ích trong I/O hiệu năng cao, nhưng không nên mặc định direct luôn nhanh hơn heap buffer. Allocation và cleanup direct buffer có chi phí; với buffer nhỏ, workload không phù hợp hoặc số lần cấp phát lớn, chi phí này có thể lớn hơn lợi ích. Hãy benchmark trên đường I/O thực tế.

### 3.2. Vòng đời direct buffer

API `ByteBuffer` thông thường không cung cấp `close()` công khai để caller giải phóng direct memory ngay lập tức. Vùng nhớ thường được thu hồi thông qua cơ chế cleanup của JVM khi direct buffer không còn được tham chiếu và được xử lý bởi cơ chế dọn dẹp tương ứng.

Điều này có một hệ quả quan trọng: biến Java ra khỏi scope không đồng nghĩa direct memory được trả về ngay. Nếu ứng dụng tạo nhiều direct buffer nhanh hơn tốc độ cleanup, direct memory có thể tăng dù heap không tăng tương ứng.

Không nên dùng reflection vào `Cleaner` hoặc API nội bộ để ép giải phóng direct buffer. Cách quản lý ổn định hơn là:

- Tái sử dụng buffer qua pool có giới hạn.
- Giới hạn tổng capacity và kích thước tối đa mỗi buffer.
- Trả buffer về pool khi thao tác I/O đã hoàn tất.
- Không trả buffer khi asynchronous I/O vẫn còn sử dụng dữ liệu.
- Loại buffer hỏng hoặc không còn phù hợp theo chính sách của pool.
- Theo dõi số buffer, tổng capacity và thời gian giữ lease.

Nếu dùng pool, pool là owner của buffer; borrower nhận lease và phải trả lease đúng một lần. Việc trả lease không nhất thiết giải phóng native memory mà thường cho phép tái sử dụng buffer.

### 3.3. Giới hạn direct memory

HotSpot cung cấp tùy chọn:

```bash
-XX:MaxDirectMemorySize=256m
```

Giới hạn này kiểm soát lượng direct buffer memory mà cơ chế direct buffer của JVM cho phép sử dụng theo cách triển khai tương ứng. Nó không phải giới hạn cho mọi native allocation trong tiến trình. JNI, thư viện native, thread stack, metaspace và nhiều vùng khác không nằm trong một giới hạn direct buffer duy nhất.

Không nên giả định giá trị mặc định giống nhau trên mọi phiên bản JDK hoặc vendor. Hãy xem `VM.flags`, tài liệu JDK đang dùng và đo buffer pool thực tế.

### 3.4. Theo dõi direct buffer bằng BufferPoolMXBean

JVM có thể công bố các buffer pool thông qua `BufferPoolMXBean`. Với pool direct, các thuộc tính thường dùng gồm:

- `getCount()`: số buffer đang được theo dõi trong pool.
- `getTotalCapacity()`: tổng capacity của buffer.
- `getMemoryUsed()`: lượng memory mà pool báo đang sử dụng.

Ví dụ đọc metric:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf(
            "%s: count=%d, capacity=%d MiB, used=%d MiB%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity() / 1024 / 1024,
            pool.getMemoryUsed() / 1024 / 1024);
}
```

Giá trị này là metric của buffer pool mà JVM công bố, không phải tổng native memory. Nếu thư viện tự cấp phát native memory mà không dùng direct buffer API, nó có thể không xuất hiện trong metric này.

## 4. Metaspace

### 4.1. Metaspace lưu gì?

Metaspace lưu metadata của class đã được JVM nạp, ví dụ cấu trúc mô tả class, method và các thông tin runtime liên quan. Trên HotSpot hiện đại, metaspace được cấp phát trong native memory thay cho PermGen của các JDK cũ.

Khi ứng dụng nạp nhiều class, tạo proxy hoặc sinh class động, metaspace có thể tăng. Metaspace không tăng đơn giản theo số object được tạo; object instance thông thường nằm trên heap, còn metadata của class nằm ở metaspace.

### 4.2. Class unloading và classloader leak

Class metadata có thể được thu hồi khi classloader chứa class đó đủ điều kiện được unload theo cơ chế GC. Nếu ứng dụng giữ classloader sống thông qua static reference, thread context classloader, `ThreadLocal`, callback hoặc cache, các class liên quan có thể không được unload.

Tình huống thường gặp trong ứng dụng server:

- Redeploy nhiều lần nhưng thread cũ vẫn giữ classloader của phiên bản trước.
- Framework tạo proxy/class động liên tục mà cache metadata không được giới hạn.
- Plugin được nạp nhưng không được unload vì listener hoặc executor còn tham chiếu.
- `ThreadLocal` giữ object từ classloader cũ trên worker thread sống lâu.

Khi metaspace tăng liên tục qua các lần redeploy, hãy điều tra classloader và số class được nạp/unloaded, không chỉ tăng giới hạn metaspace.

### 4.3. Giới hạn metaspace

Có thể cấu hình giới hạn:

```bash
-XX:MaxMetaspaceSize=256m
```

Nếu giới hạn quá thấp, JVM có thể gặp `OutOfMemoryError: Metaspace` dù heap còn nhiều. Nếu không đặt giới hạn rõ, metaspace vẫn bị giới hạn gián tiếp bởi khả năng cấp phát native memory và memory limit của tiến trình/container.

Tùy JDK và cấu hình, compressed class space có vùng riêng với tùy chọn như `-XX:CompressedClassSpaceSize`. Không nên cộng các giá trị cấu hình như những vùng hoàn toàn độc lập nếu chúng có quan hệ reserve/commit hoặc phụ thuộc implementation; hãy kiểm tra flags và số đo của JVM thực tế.

## 5. Code cache

### 5.1. Code cache dùng để làm gì?

JVM có thể biên dịch các method nóng từ bytecode thành mã máy bằng JIT compiler. Mã máy đã biên dịch được lưu trong code cache để CPU thực thi trực tiếp mà không phải diễn giải bytecode mỗi lần.

Code cache thuộc bộ nhớ runtime của JVM và thường nằm ngoài heap. Kích thước phụ thuộc workload, số method nóng, mức tối ưu JIT, tiered compilation và phiên bản JVM.

### 5.2. Code cache đầy

Nếu code cache chạm giới hạn, JVM có thể phải dọn hoặc ngừng biên dịch thêm một số method; hiệu năng có thể giảm vì nhiều code tiếp tục chạy ở mức biên dịch thấp hơn hoặc interpreter. Hành vi cụ thể phụ thuộc JVM và cấu hình code cache.

Tùy chọn phổ biến của HotSpot:

```bash
-XX:ReservedCodeCacheSize=240m
```

Đặt giới hạn quá thấp có thể làm code cache đầy sớm. Tăng giới hạn tiêu thụ thêm native memory; trong container có memory limit chặt, việc tăng code cache có thể làm giảm headroom cho heap hoặc direct memory.

### 5.3. Quan sát code cache

Có thể dùng `MemoryPoolMXBean` để xem memory pool liên quan đến code cache nếu JVM công bố pool đó; ngoài ra dùng `jcmd` và công cụ chẩn đoán compiler/code cache của JDK tương ứng. Khi so sánh giữa các JDK, cần kiểm tra tên pool và cách chia code heap vì implementation có thể thay đổi.

Không kết luận code cache leak chỉ từ mức committed tăng trong giai đoạn warm-up. JIT có thể cần thêm vùng nhớ khi ứng dụng nóng lên. Hãy xem xu hướng sau warm-up, trạng thái code cache, compiler activity và hiệu năng method nóng.

## 6. Thread stack

### 6.1. Platform thread stack

Platform thread thường được ánh xạ tới thread do hệ điều hành lập lịch. Mỗi thread có stack phục vụ call frame, local variable, return address và dữ liệu thực thi. Stack thường được reserve theo cấu hình runtime; phần trang thực sự commit/chạm có thể nhỏ hơn vùng reserve.

Tùy chọn `-Xss` đặt kích thước stack cho thread Java theo implementation của JVM:

```bash
-Xss512k
```

Tạo nhiều platform thread làm tăng tài nguyên native và kernel. Tuy nhiên, không thể lấy `thread count × -Xss` rồi coi đó là RSS chính xác: stack có thể được reserve/commit theo cách khác nhau, có guard page và chỉ một phần được chạm; ngoài ra còn có chi phí cấu trúc thread và scheduler.

Nếu số platform thread tăng bất thường, tiến trình có thể gặp lỗi tạo thread mới dù heap còn đủ. Lỗi có thể xuất hiện dưới dạng `OutOfMemoryError: unable to create native thread` hoặc thông báo tương tự tùy JVM/OS.

### 6.2. Virtual thread không có stack native cố định như platform thread

Virtual thread được JVM lập lịch ở mức người dùng và có thể có số lượng lớn hơn platform thread. Stack/continuation của virtual thread được quản lý theo cơ chế JVM và có thể lưu trong heap theo các stack chunk; virtual thread chạy trên carrier platform thread khi được mount.

Vì vậy, không nhân số virtual thread với `-Xss` để tính native stack memory như platform thread. Dù vậy, virtual thread vẫn có thể giữ object graph, request body, buffer, connection lease và các tài nguyên khác. Hàng triệu virtual thread chờ cùng giữ payload hoặc kết nối vẫn có thể gây áp lực heap và pool.

Virtual thread giảm chi phí tạo thread cho nhiều workload I/O-bound; nó không làm biến mất giới hạn CPU, bộ nhớ, số kết nối hay admission control.

### 6.3. Stack overflow và native thread exhaustion

`StackOverflowError` thường xảy ra khi call stack vượt giới hạn, ví dụ recursion không có điểm dừng hoặc call chain quá sâu. Đây khác với thiếu native memory để tạo thêm thread.

Khi thấy lỗi liên quan thread, cần phân biệt:

- Stack của một thread quá sâu: xem recursion, `-Xss` và stack trace.
- Số thread quá lớn: xem executor leak, thread không kết thúc, queue và concurrency.
- Cgroup PID limit hoặc OS thread limit: kiểm tra `pids.max`, `ulimit`, giới hạn user/process và log kernel.
- Native memory cạn: đối chiếu RSS, NMT và các vùng native khác.

## 7. Native memory ngoài năm vùng chính

Ngoài direct memory, metaspace, code cache và thread stack, JVM process có thể dùng native memory cho:

- GC structures, remembered sets, marking bitmap và metadata của collector.
- JIT compiler, interpreter và runtime structures.
- JNI và thư viện C/C++ bên thứ ba.
- TLS/SSL, compression, image/video codec và driver.
- Memory mapping của file hoặc shared memory.
- Allocator metadata, arena và fragmentation của native allocator.
- Native buffer do thư viện networking hoặc database driver quản lý.

Một số allocation nằm ngoài phạm vi mà JVM có thể theo dõi đầy đủ. Nếu NMT không giải thích được phần chênh lệch RSS, cần xem thêm native profiler, thư viện bên thứ ba, `/proc` và metric của container.

### 7.1. JNI và trách nhiệm giải phóng

Khi mã native gọi `malloc`, tạo handle hoặc mở tài nguyên hệ điều hành, GC không tự biết cách giải phóng tài nguyên đó. API native cần có cặp acquire/release rõ ràng. Ứng dụng nên bọc handle trong một owner có `close()` để caller dùng `try-with-resources`.

Ví dụ minh họa wrapper native handle:

```java
final class NativeHandle implements AutoCloseable {
    private long address;

    NativeHandle(long address) {
        if (address == 0) {
            throw new IllegalArgumentException("Invalid native address");
        }
        this.address = address;
    }

    long address() {
        if (address == 0) {
            throw new IllegalStateException("Handle already closed");
        }
        return address;
    }

    @Override
    public synchronized void close() {
        if (address != 0) {
            freeNative(address); // Phương thức native phải giải phóng đúng allocation.
            address = 0;
        }
    }

    private static native void freeNative(long address);
}
```

Ví dụ này giả định native code đã cung cấp `freeNative` tương ứng với thao tác cấp phát và có quy tắc thread-safety rõ. Trong triển khai thực tế, cần tránh truy cập handle đồng thời với close; đồng bộ hóa cả thao tác dùng handle nếu có thể chạy từ nhiều thread. Không dùng `long` tùy tiện để lưu địa chỉ native nếu API có kiểu handle an toàn hơn.

### 7.2. Foreign Function & Memory API

Từ JDK 22, Foreign Function & Memory API được chuẩn hóa để làm việc với vùng nhớ ngoài heap và gọi hàm native theo mô hình có scope. `Arena` quản lý vòng đời của `MemorySegment`; đóng arena sẽ kết thúc quyền truy cập vào các segment thuộc arena đó.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

void useNativeMemory() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment segment = arena.allocate(1024);
        segment.set(ValueLayout.JAVA_INT, 0, 42);
        int value = segment.get(ValueLayout.JAVA_INT, 0);
        System.out.println(value);
    }
    // Arena đã đóng; segment không còn được truy cập hợp lệ.
}
```

`Arena.ofConfined()` phù hợp khi một thread sở hữu và sử dụng vùng nhớ trong scope. Nếu cần truy cập từ nhiều thread, cần chọn arena phù hợp như `Arena.ofShared()` và bảo đảm không đóng arena khi vẫn còn thread sử dụng segment. API này cung cấp vòng đời rõ ràng hơn việc dựa vào GC để thu hồi native allocation.

## 8. Giới hạn bộ nhớ ở JVM và container

### 8.1. `-Xmx` không phải giới hạn process memory

Ví dụ container có memory limit 2 GiB. Nếu đặt `-Xmx2g`, heap có thể tiêu thụ gần hết ngân sách container, không còn đủ chỗ cho metaspace, code cache, direct buffer, thread stack, GC structures, JNI và process phụ. Container có thể bị OOMKilled dù heap chưa chạm `-Xmx`.

Ngân sách cần được lập theo dạng:

\[
M_{container} \ge M_{heap} + M_{native} + M_{threads} + M_{mapped} + M_{other} + headroom
\]

Đây là mô hình khái niệm; các vùng có thể chia sẻ trang hoặc được kernel tính khác nhau. Mục đích là nhắc rằng memory limit container bao quát nhiều loại memory hơn heap.

### 8.2. Lập ngân sách theo từng vùng

| Vùng | Giới hạn/kiểm soát | Câu hỏi khi lập ngân sách |
|---|---|---|
| Heap | `-Xmx` | Live set nền và peak object graph là bao nhiêu? |
| Direct buffer | `MaxDirectMemorySize`, pool capacity | Tổng capacity tối đa và số buffer đồng thời là bao nhiêu? |
| Metaspace | `MaxMetaspaceSize` nếu đặt | Số class/classloader có ổn định sau warm-up và redeploy không? |
| Code cache | `ReservedCodeCacheSize` | JIT cần bao nhiêu code cache ở steady state? |
| Platform thread | `-Xss`, executor size, PID limit | Có bao nhiêu thread thực sự cần chạy đồng thời? |
| JNI/native | API-specific limit và owner | Thư viện có metric cấp phát/giải phóng và giới hạn riêng không? |
| Container | cgroup memory limit | Headroom còn đủ cho burst, cache và process khác không? |

Không nên đặt tất cả các giới hạn sát memory limit. Hãy giữ margin dựa trên số đo dưới tải cao và cấu hình thực tế. Nếu dùng `-XX:MaxRAMPercentage`, xác minh JDK nhận diện đúng memory limit của container và kiểm tra `VM.flags`/heap max thực tế; không giả định mọi môi trường runtime đều nhận diện giống nhau.

## 9. Quan sát các vùng nhớ

Không có một API duy nhất đo đầy đủ heap, direct, metaspace, code cache, stack và native library. Cần kết hợp metric JVM, process và cgroup.

### 9.1. JVM metrics và JMX

- `MemoryMXBean`: heap và non-heap usage.
- `MemoryPoolMXBean`: từng memory pool mà JVM công bố, ví dụ metaspace và code cache.
- `BufferPoolMXBean`: số lượng, capacity và memory used của direct/mapped buffer pool.
- `ThreadMXBean`: số thread đang sống, peak thread count và thông tin thread CPU tùy JVM.
- GC metrics/logs: heap after GC, pause, allocation và class unloading.

Ví dụ liệt kê memory pool:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    var usage = pool.getUsage();
    if (usage != null) {
        System.out.printf(
                "%s: used=%d MiB, committed=%d MiB, max=%d MiB%n",
                pool.getName(),
                usage.getUsed() / 1024 / 1024,
                usage.getCommitted() / 1024 / 1024,
                usage.getMax() < 0 ? -1 : usage.getMax() / 1024 / 1024);
    }
}
```

Tên và số lượng memory pool phụ thuộc collector/JDK. `getMax()` có thể không xác định và trả giá trị âm; không diễn giải giá trị đó thành zero.

### 9.2. Native Memory Tracking (NMT)

HotSpot có Native Memory Tracking để theo dõi nhiều nhóm native allocation do JVM quản lý. Cần bật khi khởi động JVM:

```bash
-XX:NativeMemoryTracking=summary
```

Hoặc dùng `detail` khi cần chi tiết hơn, với overhead cao hơn. Sau khi bật, có thể dùng:

```bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

NMT giúp xem các nhóm như Java Heap, Class, Thread, Code, GC, Compiler và Internal tùy JVM. NMT không phải native allocator profiler toàn diện; nó không bao quát mọi allocation từ thư viện native bên thứ ba và không thay thế RSS/cgroup metrics. Nếu cần so sánh theo thời gian, lấy baseline ở một mốc ổn định rồi xem diff sau workload.

### 9.3. Process metrics trên Linux

Các lệnh sau giúp quan sát tiến trình:

```bash
ps -o pid,rss,vsz,nlwp,pcpu,comm -p <pid>
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
```

- `RSS` là lượng trang resident của tiến trình tại thời điểm đo.
- `VSZ` là không gian địa chỉ ảo đã ánh xạ/reserve, không đồng nghĩa RAM vật lý.
- `NLWP` thường thể hiện số thread của tiến trình.
- `smaps_rollup` cung cấp tổng hợp các loại mapping trên Linux nếu kernel hỗ trợ.

RSS có thể tính cả trang dùng chung theo quy tắc của hệ điều hành; cộng RSS của nhiều process có thể đếm trùng trang shared. Để phân tích sâu hơn, xem PSS và từng mapping trong `smaps` khi cần.

### 9.4. Container/cgroup metrics

Với cgroup v2, các file thường dùng gồm:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

`memory.current` là mức memory hiện tại của cgroup; `memory.max` là giới hạn; `memory.stat` phân loại một số thành phần memory; `memory.events` ghi nhận sự kiện như high/max/oom tùy kernel. `pids.current` và `pids.max` cho biết số PID hiện tại và giới hạn.

Đường dẫn và tên file có thể khác trong cgroup v1 hoặc khi process nằm ở một cgroup con. Hãy xác định đúng cgroup của container trước khi đọc file. Trên Kubernetes, `kubectl top pod --containers`, `kubectl describe pod` và event có thể giúp đối chiếu usage, limit và trạng thái OOMKilled nếu Metrics Server và quyền truy cập sẵn có.

## 10. Chẩn đoán theo triệu chứng

### 10.1. Heap ổn định nhưng RSS tăng

Khả năng cần kiểm tra:

1. Direct buffer pool tăng: xem `BufferPoolMXBean` và `MaxDirectMemorySize`.
2. Metaspace tăng: xem class count, classloader, class unloading và NMT.
3. Code cache tăng trong warm-up: xem memory pool/code cache diagnostics.
4. Thread count tăng: xem `ThreadMXBean`, process thread count và NMT Thread.
5. JNI/native library tăng: xem NMT diff, native profiler hoặc metric của thư viện.
6. Memory mapping hoặc page cache tăng: xem `smaps_rollup`, `memory.stat` và mapping cụ thể.

### 10.2. OOM direct buffer dù heap còn trống

Lỗi có thể xuất hiện khi direct buffer allocation không thể đáp ứng giới hạn hoặc native memory không đủ. Hãy kiểm tra direct pool capacity/used, số buffer đang sống, buffer có được giữ trong queue/callback hay không và tổng memory của container. Giảm kích thước buffer, dùng pool có giới hạn, trả lease sau I/O và cân nhắc `MaxDirectMemorySize` dựa trên ngân sách thực tế.

### 10.3. `OutOfMemoryError: Metaspace`

Kiểm tra class loading rate, số class hiện tại, class unloading và classloader retention. Nếu ứng dụng liên tục nạp proxy hoặc class động, xem cache/framework và vòng đời plugin. Chỉ tăng `MaxMetaspaceSize` khi đã xác nhận nhu cầu hợp lệ và container còn headroom.

### 10.4. Code cache đầy hoặc JIT giảm hoạt động

Xem code cache usage, compiler activity và log JVM. Nếu tăng `ReservedCodeCacheSize`, hãy tính phần native memory tăng thêm vào ngân sách container. Nếu code cache tăng liên tục sau warm-up, kiểm tra class/method generation và workload có sinh nhiều mã động hay không.

### 10.5. Không tạo được native thread

Đối chiếu số platform thread, executor lifecycle, `-Xss`, cgroup PID limit, OS user process limit và RSS/native memory. Giảm thread creation không kiểm soát, dùng pool hữu hạn và đặt queue/backpressure. Không giảm `-Xss` tùy tiện nếu chưa kiểm tra độ sâu call stack vì có thể gây `StackOverflowError`.

## 11. Ví dụ tổng hợp: heap còn dư nhưng container bị OOM

Giả sử một dịch vụ có container memory limit 1.536 MiB và `-Xmx` 1.024 MiB. Heap after GC ổn định khoảng 500 MiB, nhưng cgroup memory current tiến gần giới hạn và container bị OOMKilled.

Quy trình điều tra:

1. Xác nhận đúng container/cgroup và thời điểm OOM qua `memory.events` hoặc event của nền tảng.
2. So sánh heap used/after GC với RSS của tiến trình.
3. Xem direct buffer pool; nếu capacity tăng cùng RSS, kiểm tra pool và lease.
4. Xem metaspace/code cache và số class được nạp sau warm-up hoặc redeploy.
5. Kiểm tra số platform thread và NMT Thread để tìm stack/native growth.
6. Lấy NMT baseline/diff nếu NMT đã bật từ lúc JVM khởi động.
7. Đối chiếu `smaps_rollup` và `memory.stat` để tìm mapping, shared memory hoặc page cache.
8. Kiểm tra JNI/native library nếu RSS tăng nhưng NMT không giải thích được.
9. Lập lại ngân sách: heap, direct, metaspace, code cache, thread stack, GC/runtime, process khác và headroom.
10. Giới hạn pool/buffer/thread, sửa vòng đời native resource hoặc điều chỉnh heap sau khi đã xác định vùng tăng.

Không nên tăng `-Xmx` trong tình huống này khi chưa biết phần memory ngoài heap đang tăng. Tăng heap có thể làm container OOM sớm hơn.

## 12. Nguyên tắc quản lý vòng đời và giới hạn

| Tài nguyên | Owner thường gặp | Hành động quản lý |
|---|---|---|
| Heap object | Component giữ reference | Bỏ reference, giới hạn cache/queue, tránh object retention |
| Direct buffer | Buffer pool hoặc component cấp phát | Giới hạn capacity, mượn/trả lease, không reuse trước khi I/O hoàn tất |
| Metaspace | JVM và classloader lifecycle | Unload class khi đủ điều kiện, bỏ reference tới classloader cũ |
| Code cache | JVM/JIT compiler | Theo dõi warm-up, giới hạn phù hợp và kiểm tra code generation |
| Platform thread stack | Thread/executor owner | Pool hữu hạn, kết thúc thread, đặt `-Xss` có đo đạc |
| JNI/native allocation | Native library/API caller | Cặp allocate/free, wrapper `AutoCloseable`, cleanup đúng một lần |
| FFM MemorySegment | Arena owner | Dùng scope phù hợp, đóng arena sau khi mọi borrower hoàn tất |

Một số nguyên tắc thực hành:

1. Đo heap, direct buffer, metaspace, code cache, thread stack và RSS riêng; không dùng heap làm đại diện cho process memory.
2. Dành headroom cho native memory và container; không đặt `-Xmx` bằng memory limit.
3. Dùng pool có giới hạn cho direct buffer và tài nguyên native được tái sử dụng.
4. Gắn vòng đời JNI/native allocation với owner có `close()` hoặc API release rõ ràng.
5. Dùng `Arena`/`MemorySegment` khi phù hợp với JDK và yêu cầu native memory scope.
6. Giới hạn platform thread và queue; virtual thread vẫn cần giới hạn tài nguyên mà task giữ.
7. Bật NMT từ lúc khởi động nếu cần điều tra native memory theo nhóm.
8. Kiểm tra classloader, thread và buffer sau warm-up, redeploy và tải cao.
9. Chỉ điều chỉnh JVM flags sau khi có số đo và benchmark trong môi trường triển khai tương đương.

## 13. Những nhầm lẫn thường gặp

- **“Heap còn trống nghĩa là process còn RAM.”** Sai: process còn direct memory, metaspace, code cache, stack và native allocation.
- **“Non-heap bằng toàn bộ off-heap.”** Sai: non-heap trong JMX là cách phân loại memory pool; không bao quát mọi native allocation.
- **“Direct buffer được giải phóng ngay khi biến ra khỏi scope.”** Sai: cleanup phụ thuộc vòng đời object và cơ chế dọn dẹp của JVM; hãy dùng pool có giới hạn.
- **“`MaxDirectMemorySize` giới hạn mọi native memory.”** Sai: nó áp dụng cho direct buffer memory theo implementation, không giới hạn mọi JNI/native allocation.
- **“Metaspace tăng vì tạo nhiều object.”** Thường không: metaspace liên quan class metadata; object instance chủ yếu nằm trên heap.
- **“Tăng `MaxMetaspaceSize` sẽ sửa classloader leak.”** Không: nếu classloader vẫn reachable, tăng giới hạn chỉ trì hoãn lỗi.
- **“Mỗi virtual thread có native stack cố định như platform thread.”** Sai: virtual thread dùng cơ chế continuation/stack chunk của JVM; carrier thread mới là platform thread.
- **“NMT giải thích mọi byte RSS.”** Sai: NMT không theo dõi đầy đủ mọi allocation từ native library bên thứ ba.
- **“Tăng mọi memory limit sẽ làm ứng dụng ổn định.”** Sai: cần xác định vùng tăng và giới hạn đúng owner; tăng một vùng có thể lấy mất headroom của vùng khác.

## 14. Checklist phân tích bộ nhớ ngoài heap

Khi heap chưa đầy nhưng process/container memory tăng, hãy trả lời:

1. Heap used, committed, max và heap after GC đang ở mức nào?
2. Direct buffer count, capacity và memory used có tăng không?
3. Metaspace và số class/classloader có ổn định sau warm-up/redeploy không?
4. Code cache có đang tăng bình thường trong warm-up hay chạm giới hạn?
5. Số platform thread, thread stack và cgroup PID có tăng bất thường không?
6. Có JNI/native library hoặc memory mapping nào cấp phát mà không có metric không?
7. RSS, PSS, `smaps_rollup` và cgroup memory có giải thích được chênh lệch không?
8. NMT đã được bật từ lúc khởi động chưa và nhóm native nào tăng qua baseline diff?
9. Mỗi native resource có owner, giới hạn và hành động release rõ ràng không?
10. Container còn headroom cho burst và process phụ không?
11. Thay đổi JVM flag có được xác nhận bằng tải đại diện và đo trước/sau không?

## Kết luận

Heap, direct memory, metaspace, code cache và thread stack phục vụ các mục đích khác nhau, có cơ chế cấp phát và thu hồi khác nhau. Heap do GC quản lý; direct buffer có vòng đời cleanup riêng và thường cần pool có giới hạn; metaspace gắn với classloader; code cache do JIT/JVM quản lý; platform thread có stack native trong khi virtual thread dùng continuation/stack chunk do JVM quản lý.

Khi điều tra bộ nhớ, hãy ghép metric JVM với RSS, NMT, process mapping và cgroup. `-Xmx` không phải giới hạn toàn bộ process, `MaxDirectMemorySize` không giới hạn mọi native allocation, và NMT không bao quát mọi thư viện bên thứ ba. Xác định đúng vùng đang tăng, gắn ownership và cleanup rõ ràng, rồi mới điều chỉnh giới hạn để ứng dụng không bị OOM dù heap còn dung lượng.
