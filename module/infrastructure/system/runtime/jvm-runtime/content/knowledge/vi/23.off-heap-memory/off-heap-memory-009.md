# Ảnh hưởng của số luồng, thư viện native và phân mảnh bộ nhớ

## Mục tiêu bài học

Một tiến trình Java có thể tiêu thụ nhiều bộ nhớ hơn đáng kể so với Java heap được cấu hình bằng `-Xmx`. Khi số thread tăng, JVM và hệ điều hành cần thêm native stack cùng cấu trúc quản lý thread. Thư viện native có thể cấp phát bộ nhớ bằng `malloc`, `mmap` hoặc allocator riêng mà garbage collector không trực tiếp quản lý. Các allocator cũng có thể giữ vùng nhớ đã giải phóng để tái sử dụng hoặc tạo ra phân mảnh, khiến RSS không giảm dù lượng dữ liệu ứng dụng còn sử dụng đã thấp.

Bài học này giải thích mối quan hệ giữa số lượng thread, native library, allocator và process memory. Trọng tâm là phân biệt heap với native memory, hiểu vì sao memory footprint tăng theo concurrency, nhận diện phân mảnh và xây dựng quy trình chẩn đoán bằng JVM metrics, Native Memory Tracking (NMT), thread dump và công cụ hệ điều hành.

Sau bài học, bạn có thể:

- Giải thích vì sao `-Xmx` không phải giới hạn tổng bộ nhớ của tiến trình Java.
- Ước lượng ảnh hưởng của platform thread và stack size đến native memory.
- Phân biệt bộ nhớ của virtual thread với native stack của platform thread.
- Nhận diện nguồn cấp phát từ JNI, direct buffer, FFM và thư viện native.
- Quản lý vòng đời native allocation bằng ownership và cleanup rõ ràng.
- Phân biệt internal fragmentation, external fragmentation và memory được allocator giữ lại.
- Giải thích vì sao RSS có thể cao dù heap used thấp.
- Dùng NMT, `jcmd`, thread dump, JFR và OS metrics để tìm vùng memory tăng.
- Thiết kế phép đo để tách thread growth, native allocation và fragmentation.

## 1. Bộ nhớ của tiến trình Java gồm những gì?

Java heap chỉ là một phần của bộ nhớ tiến trình. Một JVM còn dùng native memory cho thread stack, class metadata, JIT Code Cache, GC structures, direct buffer, thư viện native, runtime bookkeeping và các mapping khác.

~~~mermaid
flowchart TD
    P["Process memory"] --> H["Java heap"]
    P --> T["Thread stacks và thread metadata"]
    P --> M["Metaspace / class metadata"]
    P --> C["JIT Code Cache"]
    P --> G["GC và JVM native structures"]
    P --> D["Direct buffers / FFM segments"]
    P --> N["JNI và native libraries"]
    P --> A["Allocator arenas, caches, mappings"]
~~~

Các nhóm này có vòng đời và cách đo khác nhau. GC quản lý object trên heap; nó không tự động biết mọi block được cấp phát trực tiếp bởi một thư viện C/C++.

### 1.1. Heap và native memory

| Vùng | Ví dụ | Cơ chế quản lý chính |
|---|---|---|
| Java heap | Object, array, wrapper | Garbage collector |
| Thread stack | Java frames, native frames của platform thread | JVM và OS theo vòng đời thread |
| Metaspace | Class metadata của HotSpot | Class loader lifecycle và JVM |
| Code Cache | Mã máy JIT, runtime stubs | JVM compiler/code cache management |
| Direct buffer | Payload của `ByteBuffer.allocateDirect` | Native allocation và cleaner/lifecycle |
| JNI memory | Block từ `malloc` trong C/C++ | Thư viện native và hợp đồng JNI |
| FFM memory | `MemorySegment` ngoài heap | `Arena` hoặc scope quản lý của FFM |
| Native allocator cache | Arena, tcache, slab | Allocator và chính sách của nó |

Một object Java có thể chỉ là wrapper nhỏ trên heap nhưng giữ một vùng native lớn. Vì vậy, heap dump có thể cho thấy wrapper còn sống mà không thể hiện đầy đủ số byte native đang được giữ.

### 1.2. Vì sao -Xmx không giới hạn RSS?

`-Xmx` đặt giới hạn Java heap. Nó không đặt giới hạn tổng của:

- Native thread stacks.
- Metaspace.
- Code Cache.
- Direct/mapped buffers.
- JNI/native allocations.
- Native library allocator arenas.
- JVM internal native structures.
- Memory mappings và một số loại page được OS tính vào process/container.

Một cấu hình có `-Xmx=2g` vẫn có thể dùng hơn 2 GB RSS. Trong container, kernel có thể kết thúc tiến trình khi tổng memory accounting vượt limit dù heap chưa chạm Xmx.

### 1.3. Reserved, committed và resident

- **Reserved:** vùng địa chỉ ảo đã được dành. Reserve không có nghĩa toàn bộ vùng đó đang chiếm RAM vật lý.
- **Committed:** bộ nhớ mà JVM hoặc allocator đã commit/có thể dùng theo cách quản lý của nó. Ý nghĩa cụ thể tùy vùng và OS.
- **Resident/RSS:** các trang hiện đang resident và được OS tính cho tiến trình.
- **Live/allocated bytes:** lượng dữ liệu ứng dụng hoặc allocator đang xem là còn sử dụng. Chỉ số này không nhất thiết bằng RSS.

Các đại lượng này không thể cộng hoặc thay thế cho nhau một cách máy móc. Hãy xác định nguồn và định nghĩa của từng metric trước khi so sánh.

## 2. Số lượng platform thread ảnh hưởng đến memory thế nào?

Mỗi platform thread Java thường ánh xạ đến một native thread do hệ điều hành lập lịch. Khi tạo thread, JVM và OS cần tài nguyên để lưu stack, trạng thái thread, thông tin scheduling và dữ liệu runtime liên quan.

### 2.1. Native stack

Một platform thread cần stack để lưu call frame, local variables, return address, native call frames và dữ liệu thực thi khác. Kích thước stack chịu ảnh hưởng bởi `-Xss` và mặc định của JVM/OS.

Ví dụ:

~~~bash
java -Xss1m -Xmx2g -jar app.jar
~~~

`-Xss1m` yêu cầu stack size khoảng 1 MiB cho mỗi Java thread theo cách JVM hỗ trợ trên nền tảng đó. Nếu có 500 platform thread, phép nhân đơn giản cho ra khoảng 500 MiB stack reservation. Đây chỉ là ước lượng reservation, không phải khẳng định 500 MiB RSS đã được chạm hoặc commit.

Stack pages có thể được commit/resident dần khi thread sử dụng. Một số hệ điều hành và JVM có guard pages, alignment và overhead riêng. Vì vậy, không dùng phép nhân `threadCount × Xss` như số đo RSS thực tế.

### 2.2. Stack size quá lớn

Stack size lớn có thể:

- Tăng vùng địa chỉ ảo dành cho mỗi thread.
- Làm tăng native memory footprint khi nhiều stack được chạm.
- Làm giới hạn số thread có thể tạo thấp hơn trong môi trường có address-space hoặc memory limit.
- Che khuất vấn đề thiết kế tạo quá nhiều thread.

Không nên giảm `-Xss` tùy tiện. Stack quá nhỏ có thể gây `StackOverflowError` trong call chain sâu, recursion hoặc native code cần stack lớn. Hãy đo stack usage và kiểm thử các đường code sâu trước khi thay đổi.

### 2.3. Thread metadata và tài nguyên OS

Ngoài stack, mỗi native thread còn cần:

- Kernel thread/task structure.
- Thread-local storage (TLS).
- JVM thread object và runtime bookkeeping.
- Native synchronization structures.
- Signal, scheduling và library-specific state.
- Có thể có allocator cache hoặc arena gắn với thread.

Chi phí phụ thuộc OS, libc, JVM build, native library và số thread. Khi thread count tăng, tổng native footprint có thể tăng nhanh hơn chỉ riêng phần stack.

### 2.4. Giới hạn số thread

Tạo quá nhiều platform thread có thể thất bại dù heap còn nhiều chỗ. Lỗi thường gặp:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Nguyên nhân có thể gồm:

- Memory không đủ cho stack và native thread structures.
- Process/thread limit của OS.
- User process limit hoặc cgroup PID limit.
- Container memory limit.
- Native memory bị giữ bởi thư viện khác.
- Thread leak hoặc pool tạo thread không giới hạn.

Khi gặp lỗi, kiểm tra thread count, OS limits, cgroup PID events, RSS và native memory; đừng chỉ tăng Xmx.

## 3. Platform thread và virtual thread

Virtual thread giảm chi phí tạo nhiều tác vụ đồng thời bằng cách không cần một native OS thread riêng cho toàn bộ vòng đời mỗi Java thread. Nhiều virtual thread được lập lịch trên một số carrier platform thread.

### 3.1. Khác biệt về bộ nhớ

| Đặc điểm | Platform thread | Virtual thread |
|---|---|---|
| OS thread | Thường một native thread cho mỗi Java thread | Nhiều virtual thread chia sẻ carrier threads |
| Stack | Native stack gắn với platform thread | Stack/continuation state được lưu và phát triển theo cơ chế runtime, chủ yếu trên heap |
| Chi phí theo số lượng | Native stack và OS thread resources tăng theo thread count | Tránh một native stack cố định cho mỗi virtual thread, nhưng vẫn có heap/runtime state |
| Phù hợp | CPU-bound worker, thread pool truyền thống, native interaction | Nhiều tác vụ blocking/I/O-bound có concurrency cao |
| Giới hạn | OS thread/PID, stack memory, scheduling | Heap, scheduler/carrier capacity, resource pool và native pinning/interaction |

Virtual thread không miễn phí. Hàng triệu virtual thread vẫn cần object, continuation/stack chunks, context và các tài nguyên mà task giữ. Nếu mỗi virtual thread giữ một request body 1 MB hoặc một object graph lớn, heap vẫn tăng mạnh.

### 3.2. Carrier threads và native stack

Carrier là platform thread thực thi virtual thread trong một khoảng thời gian. Số carrier thường nhỏ hơn nhiều số virtual thread. Native stack vẫn cần cho carrier và các platform thread khác, nhưng không nhân theo tổng số virtual thread.

Nếu workload dùng native method hoặc vùng code có giới hạn pinning, virtual thread có thể giữ carrier lâu hơn mong muốn. Hành vi pinning phụ thuộc JDK. Từ JDK 24, JEP 491 loại bỏ phần lớn trường hợp pinning do synchronized monitor; native calls và một số tình huống đặc biệt vẫn cần xem xét theo phiên bản.

### 3.3. Không dùng virtual thread để che resource bottleneck

Nếu database pool chỉ có 20 connection, tạo 100.000 virtual thread không làm database phục vụ được 100.000 query đồng thời. Các task có thể chỉ xếp hàng chờ connection và giữ context/object.

Giới hạn concurrency tại resource thực sự khan hiếm bằng semaphore, bounded queue hoặc pool phù hợp. Virtual thread giúp giảm chi phí thread, không loại bỏ giới hạn CPU, DB, socket hay memory.

## 4. Thư viện native tạo memory footprint ra sao?

Thư viện native được gọi qua JNI, JNA, Panama Foreign Function & Memory API hoặc runtime/framework khác. Thư viện có thể cấp phát memory bằng allocator hệ thống, dùng mapping, hoặc quản lý pool riêng.

### 4.1. Các nguồn native allocation phổ biến

- JNI code gọi `malloc`, `calloc`, `realloc` hoặc `mmap`.
- Codec, compression, cryptography và image processing library.
- Database driver hoặc client library.
- Network framework dùng native socket/buffer.
- DirectByteBuffer và mapped buffer.
- FFM MemorySegment hoặc native arena.
- Native cache, object pool và thread-local buffer.
- GPU, media hoặc machine-learning runtime có native memory riêng.

Những allocation này không nhất thiết xuất hiện như object lớn trong heap dump. Heap dump có thể chỉ cho thấy Java wrapper, handle hoặc cleaner object.

### 4.2. JNI allocation cần ownership rõ ràng

Ví dụ minh họa Java khai báo native method:

~~~java
public final class NativeBuffer {
    static {
        System.loadLibrary("nativebuffer");
    }

    private long handle;

    public native void allocate(int bytes);
    public native void release();

    public void close() {
        if (handle != 0) {
            release();
            handle = 0;
        }
    }
}
~~~

Phần C/C++ cần quản lý block tương ứng:

~~~c
#include <stdlib.h>
#include <jni.h>

JNIEXPORT void JNICALL
Java_NativeBuffer_allocate(JNIEnv *env, jobject self, jint bytes) {
    void *memory = malloc((size_t) bytes);
    if (memory == NULL) {
        // Báo lỗi Java phù hợp hoặc trả trạng thái lỗi.
        return;
    }

    // Lưu handle theo một cơ chế ownership an toàn.
}

JNIEXPORT void JNICALL
Java_NativeBuffer_release(JNIEnv *env, jobject self) {
    // Lấy đúng pointer đã cấp phát.
    // free(pointer) đúng một lần và xóa handle.
}
~~~

Đây là skeleton minh họa, không phải implementation hoàn chỉnh. Production code phải lưu handle đúng cách, kiểm tra size âm/tràn số, đồng bộ khi nhiều thread truy cập, xử lý allocation failure và bảo đảm không double-free hoặc use-after-free.

Các quy tắc quan trọng:

- Mỗi allocation có owner chịu trách nhiệm release.
- Không free cùng pointer hai lần.
- Không truy cập pointer sau khi release.
- Không để Java object mất reference trong khi native code vẫn cần block.
- Đồng bộ vòng đời nếu nhiều thread cùng sử dụng handle.
- Xử lý exception và early return mà vẫn cleanup.

### 4.3. JNI reference không phải native allocation

JNI local/global references giữ Java object reachable, nhưng chúng là cơ chế reference của JVM chứ không phải block payload native mà thư viện malloc. Một global reference không được xóa có thể giữ object graph Java lâu dài.

Với native thread tự tạo và attach vào JVM, cần quản lý attach/detach đúng vòng đời. Local references trong native method thường được thu hồi khi native call kết thúc; vòng lặp native dài có thể cần xóa local reference chủ động để tránh giữ quá nhiều object trong một lần gọi.

### 4.4. DirectByteBuffer

`ByteBuffer.allocateDirect(size)` tạo buffer có payload nằm ngoài heap. Java object giữ metadata và handle đến vùng native memory.

~~~java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024 * 1024);
buffer.putInt(0, 42);
~~~

Heap dump có thể chỉ cho thấy object ByteBuffer và không phản ánh đầy đủ 64 MiB payload như heap object. Direct buffer memory có giới hạn và được theo dõi qua BufferPoolMXBean trong các JVM hỗ trợ.

Không dựa vào GC để đóng native resource đúng thời điểm. Nếu API/framework có cơ chế close hoặc pool lifecycle, hãy sử dụng đúng hợp đồng đó.

### 4.5. Foreign Function & Memory API

FFM API cung cấp cách quản lý native memory rõ ràng hơn JNI pointer thủ công. Trong JDK 22 trở lên, API đã được hoàn thiện theo JEP 454.

Ví dụ:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    segment.set(ValueLayout.JAVA_INT, 0, 123);
    int value = segment.get(ValueLayout.JAVA_INT, 0);
}
~~~

Khi đóng arena, các segment thuộc arena được giải phóng theo lifecycle của nó. Không truy cập segment sau khi arena đã đóng. Chọn confined/shared arena theo quy tắc thread access và ownership; không chia sẻ confined segment tùy tiện giữa các thread.

## 5. Thư viện native và chi phí theo thread

Một thư viện native có thể tạo dữ liệu hoặc tài nguyên riêng cho mỗi thread. Khi thread count tăng, memory tăng không chỉ vì stack mà còn vì TLS, per-thread context, native buffer/cache, allocator arena, native handle, codec state, thread-local object pool và JNI global reference.

Nếu mỗi worker giữ một native buffer 4 MiB và ứng dụng có 300 worker, riêng buffer đó có thể chiếm khoảng 1.2 GiB. Đây là phép nhân theo giả định; số liệu thực tế cần đo.

### 5.1. Thread-local cache

Một pool có thể giữ worker sống lâu. Nếu thư viện lưu buffer trong TLS, buffer có thể tiếp tục tồn tại sau khi request hoàn tất để tái sử dụng. Điều này có thể là tối ưu có chủ đích, nhưng memory footprint sẽ tăng theo worker count nếu cache không có giới hạn.

Cần kiểm tra cache có giới hạn kích thước, có trim khi idle, có cleanup khi thread kết thúc và native library có API giải phóng thread context hay không.

### 5.2. Thread leak và native resource leak

Thread leak là số thread tăng dần do executor, scheduler hoặc native component không dừng thread cũ. Native resource leak có thể xảy ra khi thread kết thúc nhưng thư viện không release context hoặc global state.

Hãy phân biệt thread còn sống hợp lệ, thread không còn cần nhưng chưa shutdown, native allocation bị giữ bởi global registry và Java wrapper đã bị thu hồi trong khi native pointer vẫn mất ownership. Mỗi loại cần bằng chứng khác nhau từ thread dump, native library diagnostics, NMT và heap dump.

## 6. Phân mảnh bộ nhớ là gì?

Phân mảnh xảy ra khi bộ nhớ trống tồn tại nhưng không được sử dụng hiệu quả cho allocation cần thiết hoặc không thể trả lại OS theo cách mong muốn.

### 6.1. Internal fragmentation

Internal fragmentation là phần dư bên trong block đã cấp phát. Allocator thường làm tròn allocation lên size class hoặc alignment phù hợp. Ví dụ, ứng dụng cần 33 byte nhưng allocator cấp block 48 byte; 15 byte còn lại bên trong block là internal waste.

### 6.2. External fragmentation

External fragmentation xảy ra khi tổng free space đủ lớn nhưng bị chia thành nhiều block rời rạc. Một allocation lớn có thể không tìm được vùng liên tục phù hợp trong arena hiện tại và allocator phải xin thêm pages hoặc mapping.

~~~text
Arena memory:
[used 8 MB][free 2 MB][used 5 MB][free 3 MB][used 7 MB]

Total free = 5 MB
Largest contiguous free block = 3 MB
Request = 4 MB
~~~

Tổng free bytes lớn hơn request nhưng không có block liên tục đủ lớn trong vùng đang xét. Allocator có thể tìm arena khác, coalesce block, xin thêm memory từ OS hoặc dùng mmap tùy implementation.

### 6.3. Fragmentation không đồng nghĩa memory leak

Memory leak là memory không còn cần nhưng vẫn bị giữ bởi reference/ownership hoặc không được release. Fragmentation là memory được quản lý nhưng bố trí không hiệu quả. Một tiến trình có thể không leak nhưng RSS vẫn cao do allocator giữ pages; ngược lại, leak có thể làm live allocation tăng mà không có fragmentation đáng kể.

### 6.4. Fragmentation trong native allocator

Allocator có thể chia memory thành arena, bins, slabs hoặc size classes. Cơ chế này giúp tăng tốc allocation và giảm contention, nhưng có thể giữ pages trong từng arena ngay cả khi phần lớn block đã free.

- glibc malloc có arena và per-thread cache trên một số cấu hình.
- jemalloc dùng arenas, bins và extent management.
- tcmalloc dùng thread/per-CPU caches và central structures tùy phiên bản.
- Allocator riêng của thư viện có thể giữ pool đến khi process kết thúc.

Không áp dụng flag/tuning của một allocator cho allocator khác. Trước khi thay đổi cấu hình, xác định thư viện nào thực sự dùng allocator đó và đo trên đúng workload.

## 7. Vì sao free native bytes không làm RSS giảm?

Khi thư viện gọi free, block có thể trở về allocator để tái sử dụng. Allocator không bắt buộc phải trả ngay pages cho OS.

Các lý do thường gặp:

- Block đã free nằm giữa các block còn sống, nên page chưa thể trả nguyên vẹn.
- Allocator giữ arena/cache để lần allocation tiếp theo nhanh hơn.
- Page chưa đủ điều kiện release theo size, alignment hoặc coalescing policy.
- Một số pages còn chứa metadata allocator.
- Thread-local cache hoặc per-thread arena vẫn giữ vùng nhớ.
- Native library có pool riêng và chỉ release khi pool được trim/destroy.
- OS có thể giữ page trong working set hoặc cập nhật RSS theo thời điểm lấy mẫu.

Vì vậy, số byte ứng dụng đang dùng, số byte allocator đang giữ và RSS là ba đại lượng khác nhau.

### 7.1. Ví dụ

Giả sử thư viện native cấp phát 1 GiB trong nhiều block. Sau khi xử lý, ứng dụng free 800 MiB. Allocator có thể ghi nhận 800 MiB free nội bộ nhưng giữ phần lớn pages để tái sử dụng. Live native payload có thể chỉ còn 200 MiB, trong khi allocator retained/resident pages vẫn gần 1 GiB và RSS không giảm tương ứng.

Nếu free block bị phân mảnh giữa các block đang dùng, allocator có thể không trả được một số pages cho OS dù tổng free bytes lớn.

### 7.2. Virtual address space và physical pages

Một vùng mmap có thể được reserve mà chưa chạm hết pages. Khi ứng dụng ghi vào page, OS có thể cấp physical page và RSS tăng. Khi page được unmapped hoặc được reclaim, RSS có thể giảm trong khi vùng địa chỉ ảo khác vẫn tồn tại.

Trên Linux, cần phân biệt virtual size (VSZ), RSS, PSS và private dirty/clean trong smaps. Trên Windows, Working Set và Private Bytes trả lời các câu hỏi khác nhau.

## 8. Tương tác giữa thread count, allocator và fragmentation

Các yếu tố có thể khuếch đại lẫn nhau:

1. Nhiều thread tạo nhiều allocation đồng thời.
2. Allocator mở thêm arena/cache để giảm lock contention.
3. Mỗi arena có free list và pages riêng.
4. Allocation/free pattern khác nhau giữa các thread làm memory khó coalesce.
5. Thread-local caches giữ block free sau khi task kết thúc.
6. Tổng native reserved/retained memory và RSS tăng dù live payload không tăng tương ứng.

~~~mermaid
flowchart TD
    T["Thread count tăng"] --> A["Nhiều allocation đồng thời"]
    T --> C["TLS / per-thread cache tăng"]
    A --> R["Allocator mở rộng arena/pool"]
    R --> F["Free blocks phân tán"]
    C --> H["Memory được giữ để tái sử dụng"]
    F --> M["Khó release pages"]
    H --> M
    M --> P["RSS / container memory có thể cao"]
~~~

Đây là mô hình thường gặp, không phải hành vi bắt buộc của mọi allocator. Một số allocator dùng per-CPU cache thay vì per-thread cache; một số có cơ chế purge/decay; một số thư viện tự quản lý pool.

### 8.1. Concurrency không phải lúc nào cũng làm native memory tăng tuyến tính

Nếu allocator chia sẻ arena hoặc tái sử dụng pool hiệu quả, mức tăng có thể nhỏ hơn tuyến tính. Nếu mỗi thread giữ cache lớn, memory có thể tăng gần theo thread count. Nếu workload có nhiều allocation size và lifetime khác nhau, fragmentation có thể làm RSS tăng nhanh hơn dự đoán. Đo theo workload thật, không dùng một hệ số cố định cho mọi OS/JDK.

## 9. Các công cụ quan sát trong JVM

### 9.1. Thread count

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

System.out.println("live=" + bean.getThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());
System.out.println("daemon=" + bean.getDaemonThreadCount());
~~~

Số liệu này bao gồm JVM threads và application threads mà MXBean theo dõi. Nó không phải lúc nào cũng trùng chính xác với mọi task/virtual thread metric hoặc OS thread count tùy JDK.

Có thể lấy thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

Trên JDK hỗ trợ virtual threads, dùng công cụ và API phù hợp để quan sát số virtual thread và carrier thread; không suy ra số OS threads từ số Java Thread objects.

### 9.2. Native Memory Tracking

NMT theo dõi một phần native memory do HotSpot quản lý. Bật lúc khởi động:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Sau đó:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Để xem chênh lệch theo thời gian:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Có thể dùng detail mode nếu cần stack/call-site chi tiết hơn:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

NMT có overhead và không theo dõi mọi allocation của thư viện native bên thứ ba. Nếu thư viện gọi malloc trực tiếp, allocation đó có thể không được phân loại đầy đủ trong NMT. NMT cũng không phải phép đo RSS; nó báo các nhóm reserved/committed theo cách JVM theo dõi.

### 9.3. MemoryMXBean và BufferPoolMXBean

Heap metrics:

~~~java
var heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
System.out.println("heap used=" + heap.getUsed());
System.out.println("heap committed=" + heap.getCommitted());
~~~

Direct/mapped buffer pools:

~~~java
import java.lang.management.BufferPoolMXBean;

for (BufferPoolMXBean pool
        : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
~~~

BufferPoolMXBean giúp quan sát một số buffer pool được JVM expose. Nó không bao quát toàn bộ native allocation.

## 10. Công cụ hệ điều hành và container

### 10.1. Linux process metrics

Các nguồn hữu ích:

~~~bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
ps -o pid,nlwp,rss,vsz,comm -p <pid>
~~~

Các chỉ số:

- `Threads` trong `/proc/<pid>/status`: số task/thread của tiến trình theo kernel.
- `VmSize`: virtual memory size.
- `VmRSS`: resident memory tổng.
- `smaps_rollup`: tổng hợp RSS/PSS và private/shared clean/dirty theo mapping.
- `pmap -x`: phân bố mapping và kích thước theo mapping.
- `nlwp`: số lightweight process/thread.

Dùng `smaps` khi cần xác định mapping cụ thể đang giữ memory. RSS cộng theo mapping có thể khác PSS vì shared pages được tính theo quy tắc khác.

### 10.2. Container cgroup v2

Trong cgroup v2, các file thường dùng:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

- `memory.current`: memory đang được tính cho cgroup.
- `memory.max`: giới hạn memory.
- `memory.stat`: phân loại một số nhóm memory accounting.
- `memory.events`: số sự kiện như high/max/oom/oom_kill.
- `pids.current` và `pids.max`: số process/thread được tính và giới hạn.

Container memory có thể bao gồm anonymous memory, file cache và các khoản khác. Không so sánh trực tiếp `memory.current` với heap used.

### 10.3. Windows

Trên Windows, dùng Performance Monitor, Process Explorer hoặc Task Manager để theo dõi:

- Private Bytes / Commit Size.
- Working Set / Working Set - Private.
- Thread count.
- Virtual Size.
- Handle count.

Private Bytes và Working Set không cùng ý nghĩa. Một page có thể được commit nhưng không resident, hoặc shared page được tính khác nhau. Khi điều tra, ghi rõ tên counter và thời điểm lấy mẫu.

## 11. JFR và chẩn đoán native memory

JFR hỗ trợ phân tích thread, allocation trên heap, GC, native method sampling và một số sự kiện runtime. Tập event thay đổi theo JDK/profile.

Bắt recording:

~~~bash
jcmd <pid> JFR.start name=offheap-study settings=profile duration=120s filename=offheap-study.jfr
~~~

Xem tổng quan:

~~~bash
jfr summary offheap-study.jfr
jfr metadata offheap-study.jfr
~~~

JFR có thể giúp trả lời:

- Thread count và thread activity thay đổi khi nào?
- Native method nào đang tiêu thụ CPU?
- Heap allocation tăng theo task/thread ra sao?
- GC có tương quan với memory pressure không?
- Có blocking hoặc lock contention làm thread giữ resource lâu không?

JFR không phải bộ ghi đầy đủ mọi lần malloc/free của mọi native library. Nếu cần biết chính xác thư viện nào cấp phát native memory, có thể cần allocator profiling, native profiler, library-specific metrics hoặc instrument code native.

## 12. Dấu hiệu và cách phân loại

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Thread count và RSS tăng cùng nhau | Native stack, TLS, per-thread cache hoặc thread leak |
| Heap used ổn định nhưng RSS tăng | Native allocation, direct buffer, allocator retention hoặc mapping |
| NMT Thread tăng theo thread count | Thread stack/reserved/committed hoặc JVM thread structures |
| BufferPoolMXBean direct memory tăng | Direct ByteBuffer/mapped buffer growth |
| NMT ổn định nhưng RSS tăng | Native library ngoài phạm vi NMT, allocator hoặc file mapping |
| Native live bytes giảm nhưng RSS giữ nguyên | Allocator giữ arena/cache hoặc fragmentation |
| `unable to create native thread` | OS PID/thread limit hoặc native memory/stack exhaustion |
| Cgroup memory tăng nhưng process RSS ít thay đổi | Page cache hoặc accounting khác trong cgroup |
| Nhiều thread chờ cùng một resource | Concurrency quá cao, pool saturation hoặc resource leak |

Đây là giả thuyết ưu tiên, không phải kết luận tự động. Cần đối chiếu nhiều nguồn dữ liệu.

## 13. Quy trình điều tra RSS tăng khi heap ổn định

1. **Ghi baseline:** heap used/committed, RSS, container memory, thread count, direct buffer và NMT.
2. **Tái hiện cùng workload:** giữ request mix, concurrency và thời lượng gần giống nhau.
3. **Theo dõi thread growth:** so sánh live/peak thread count với OS thread count.
4. **Đo stack impact:** ghi `-Xss`, số platform thread và NMT category Thread.
5. **Kiểm tra virtual thread:** phân biệt số virtual thread với carrier/native thread.
6. **Kiểm tra direct/mapped buffers:** xem BufferPoolMXBean và pool metrics của framework.
7. **Kiểm tra native library:** tìm malloc/mmap, per-thread context, cache và API release.
8. **Lấy NMT baseline/diff:** xác định category HotSpot nào tăng.
9. **Đối chiếu OS mappings:** dùng smaps_rollup/pmap hoặc Windows counters để tìm vùng RSS/private bytes tăng.
10. **Xem fragmentation/allocator retention:** so sánh live allocation, allocator stats và RSS sau khi workload giảm.
11. **Kiểm tra cgroup limits:** memory.current, memory.events, pids.current và các giới hạn container.
12. **Thử một thay đổi riêng:** giảm worker count, giới hạn native pool hoặc đóng resource rõ ràng.
13. **Đo lại:** kiểm tra RSS slope, p99 latency, throughput và số native allocation còn sống.

Không thay đổi đồng thời Xmx, Xss, thread pool, allocator và GC flags trong cùng một lần thử; nếu kết quả thay đổi, bạn sẽ khó biết yếu tố nào tạo ra khác biệt.

## 14. Thực hành: mô phỏng footprint theo số platform thread

Ví dụ tạo số thread có giới hạn và giữ chúng sống cho đến khi người dùng kết thúc:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;

public class ThreadFootprintDemo {
    public static void main(String[] args) throws Exception {
        int count = Integer.parseInt(args[0]);
        CountDownLatch ready = new CountDownLatch(count);
        CountDownLatch release = new CountDownLatch(1);
        List<Thread> threads = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            Thread thread = new Thread(() -> {
                ready.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }, "worker-" + i);

            threads.add(thread);
            thread.start();
        }

        ready.await();
        System.out.println("Started " + count + " platform threads.");
        System.out.println("Press Enter to release them.");
        System.in.read();
        release.countDown();

        for (Thread thread : threads) {
            thread.join();
        }
    }
}
~~~

Chạy trong JVM thử nghiệm với số thread tăng dần, ví dụ 50, 100, 200. Mỗi lần ghi:

- Thread count trong JVM và OS.
- RSS/working set.
- NMT Thread category.
- Virtual size/committed memory.
- Thời gian tạo thread và lỗi nếu có.

Thử lại với hai giá trị `-Xss` khác nhau nhưng giữ nguyên các biến còn lại. Kết quả giúp thấy stack reservation/commit có thể ảnh hưởng footprint ra sao. Không tạo hàng nghìn thread trên máy dùng chung hoặc production.

## 15. Thực hành: mô phỏng native allocation và release

Tạo một chương trình thử nghiệm sử dụng direct buffers:

~~~java
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

public class DirectBufferDemo {
    public static void main(String[] args) throws Exception {
        List<ByteBuffer> buffers = new ArrayList<>();

        for (int i = 0; i < 32; i++) {
            buffers.add(ByteBuffer.allocateDirect(8 * 1024 * 1024));
        }

        System.out.println("Allocated 256 MiB of direct buffers.");
        System.out.println("Inspect BufferPoolMXBean and process memory.");
        System.in.read();

        buffers.clear();
        System.gc(); // Chỉ là request/hint, không bảo đảm cleanup tức thời.

        System.out.println("References cleared; observe memory over time.");
        Thread.sleep(30_000);
    }
}
~~~

Theo dõi:

1. Heap used và committed.
2. Direct buffer pool count, used và capacity.
3. RSS/working set.
4. NMT summary.
5. Số liệu ngay sau khi clear reference và sau thời gian idle.

Việc clear list không phải API giải phóng native memory đồng bộ. Cleaner/GC và implementation quyết định thời điểm thu hồi. Bài thực hành chỉ minh họa khác biệt giữa wrapper heap và payload native.

## 16. Thực hành: nhận diện allocator retention và fragmentation

Trong môi trường staging hoặc chương trình native demo:

1. Cấp phát nhiều block native với kích thước khác nhau.
2. Giữ một số block sống lâu, giải phóng các block còn lại.
3. Lặp lại pattern nhiều lần.
4. Ghi live allocated bytes theo allocator nếu có API.
5. Ghi RSS và mapping size từ OS.
6. So sánh tổng free bytes với RSS sau khi free.
7. Kiểm tra allocator stats hoặc profiling tool nếu thư viện hỗ trợ.
8. Thử workload có kích thước đồng đều để so sánh với workload nhiều size/lifetime.

Nếu allocator báo nhiều block free nhưng RSS không giảm, có thể allocator đang giữ arena hoặc pages không thể release. Không kết luận fragmentation chỉ từ RSS; cần allocator stats hoặc bằng chứng về layout/free extents.

## 17. Biện pháp giảm footprint

### 17.1. Quản lý thread

- Dùng bounded thread pool cho platform threads.
- Tránh tạo thread mới cho từng request.
- Đặt giới hạn concurrency dựa trên CPU và resource pool.
- Shutdown executor và native worker đúng vòng đời.
- Đo stack usage trước khi điều chỉnh Xss.
- Dùng virtual thread cho workload phù hợp, nhưng vẫn giới hạn tài nguyên ngoài.

### 17.2. Quản lý native resources

- Định nghĩa owner và lifecycle cho mọi native allocation.
- Dùng try-with-resources hoặc API closeable khi có thể.
- Dùng FFM Arena phù hợp với scope thay vì giữ pointer không quản lý.
- Giải phóng JNI global references đúng lúc.
- Detach native-created thread khỏi JVM khi thread kết thúc theo JNI contract.
- Giới hạn direct buffer và native pools.
- Không phụ thuộc Cleaner/GC cho tài nguyên cần giải phóng đúng hạn.

### 17.3. Quản lý allocator và fragmentation

- Ưu tiên pool có giới hạn và có metric.
- Tái sử dụng buffer theo kích thước phù hợp, tránh giữ nhiều size class không cần thiết.
- Giới hạn cache theo thread hoặc chuyển sang per-CPU/shared pool nếu allocator hỗ trợ và benchmark chứng minh hiệu quả.
- Release pool khi component dừng.
- Chỉ thử allocator tuning sau khi xác định allocator thực tế.
- Không gọi các hàm purge/trim không portable hoặc không được thư viện hỗ trợ từ code ứng dụng.

### 17.4. Đặt memory budget

Ví dụ container có giới hạn 4 GiB. Một ngân sách minh họa có thể là:

| Thành phần | Budget dự kiến |
|---|---:|
| Java heap max | 2.4 GiB |
| Thread stacks và thread metadata | 400 MiB |
| Metaspace và Code Cache | 300 MiB |
| Direct/native buffers | 400 MiB |
| Native libraries và allocator overhead | 250 MiB |
| Headroom cho biến động và OS accounting | 250 MiB |

Đây chỉ là ví dụ phân bổ để lập kế hoạch, không phải tỷ lệ chuẩn. Đo workload thật và giữ headroom cho peak, page cache, memory mapping và các khoản không được NMT theo dõi.

## 18. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Xmx là giới hạn RSS | Xmx chỉ giới hạn Java heap |
| Mỗi thread chỉ tốn Xss bytes | Còn OS structures, TLS, JVM metadata và library state; Xss cũng không đồng nghĩa RSS |
| Virtual thread không dùng memory | Stack/continuation và context của virtual thread vẫn tiêu thụ heap |
| GC giải phóng mọi native memory | GC quản lý heap; native resource cần lifecycle/allocator riêng |
| Heap dump cho thấy toàn bộ process memory | Heap dump chủ yếu thể hiện object heap và reference graph |
| free() làm RSS giảm ngay | Allocator có thể giữ arena/cache để tái sử dụng |
| RSS cao chắc chắn là leak | Có thể là allocator retention, fragmentation hoặc working set |
| NMT bao phủ mọi malloc của thư viện | NMT chủ yếu theo dõi native memory của HotSpot, không phải mọi third-party allocation |
| Tăng thread luôn tăng throughput | Có thể tăng stack, native cache, contention và memory pressure |
| Giảm Xss luôn an toàn | Stack quá nhỏ có thể gây StackOverflowError hoặc lỗi native |
| Tăng Xmx sửa lỗi unable to create native thread | Lỗi có thể đến từ OS thread/PID limit hoặc native memory |
| Một snapshot đủ kết luận fragmentation | Cần allocator stats, live allocation và mapping data theo thời gian |

## 19. Checklist điều tra off-heap

- Heap used/committed có ổn định trong khi RSS tăng không?
- Số platform thread và OS thread có tăng theo thời gian không?
- Số virtual thread có bị nhầm với số carrier/native thread không?
- `-Xss` hiện tại là bao nhiêu và stack đã được chạm đến mức nào?
- NMT Thread, Class, Code, GC, Internal hoặc Other category nào tăng?
- Direct buffer pool used/capacity có tăng không?
- JNI/native library có API release và owner rõ ràng không?
- Native thread có attach/detach JVM đúng vòng đời không?
- Allocator đang dùng là gì và có per-thread cache/arena không?
- Live native allocation có giảm sau workload không?
- RSS/PSS/private bytes và container memory có cùng xu hướng không?
- Cgroup memory hoặc PID limit có gần chạm ngưỡng không?
- Có bằng chứng allocator fragmentation hay chỉ là memory được giữ để tái sử dụng?
- Thay đổi có cải thiện footprint mà vẫn giữ throughput và p99 không?

## Ghi nhớ

Bộ nhớ tiến trình Java gồm heap và nhiều vùng native. Số platform thread ảnh hưởng đến native stack, OS thread structures, TLS và cache theo thread; virtual thread giảm số native thread cần thiết nhưng vẫn giữ stack/context trên heap và không loại bỏ giới hạn resource. JNI, direct buffer, FFM và thư viện native có thể giữ payload ngoài heap, nên heap dump và GC log không mô tả đầy đủ process memory. Allocator có thể giữ arena/cache sau free, còn fragmentation khiến free bytes không thể được trả thành pages cho OS. Hãy đối chiếu thread count, NMT, BufferPoolMXBean, RSS/PSS, cgroup metrics và allocator-specific statistics trước khi kết luận memory leak hoặc thay đổi Xmx/Xss.



