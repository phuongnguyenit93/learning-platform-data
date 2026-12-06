# Phân biệt heap Java với toàn bộ bộ nhớ của tiến trình

## 1. Vì sao `-Xmx` không phải giới hạn bộ nhớ của ứng dụng?

Khi vận hành một ứng dụng Java, ta thường nhìn vào Java heap và các cờ như `-Xms` hoặc `-Xmx`. Tuy nhiên, tiến trình JVM còn cần nhiều vùng nhớ khác để chạy: metadata lớp, stack của platform thread, mã máy JIT, cấu trúc garbage collector, direct buffer, thư viện native và vùng nhớ ánh xạ từ file.

Vì vậy, **Java heap chỉ là một phần của bộ nhớ tiến trình**. Một ứng dụng có thể dùng heap thấp hơn `-Xmx` nhưng vẫn bị hệ điều hành hoặc container kết thúc vì tổng bộ nhớ tiến trình vượt giới hạn.

Ví dụ, một container có giới hạn 2 GiB. Ứng dụng đặt `-Xmx1500m`, nhưng ngoài heap còn có Metaspace, code cache, thread stacks, direct buffers, GC structures và thư viện native. Nếu tổng resident memory vượt giới hạn container, tiến trình có thể bị OOM killer kết thúc dù heap chưa đầy.

Để chẩn đoán đúng, cần phân biệt:

- **Heap usage:** object/array đang dùng trong Java heap.
- **JVM native memory:** bộ nhớ JVM hoặc thư viện native cấp phát ngoài heap.
- **Process memory:** bộ nhớ được quy cho tiến trình ở góc nhìn hệ điều hành, gồm nhiều loại mapping và trang nhớ.
- **Container memory:** mức bộ nhớ được tính theo bộ điều khiển tài nguyên của container/cgroup, có thể khác cách hiển thị RSS đơn giản.

## 2. Bản đồ bộ nhớ của một tiến trình JVM

Một tiến trình Java thường sử dụng các nhóm bộ nhớ sau:

```text
Tiến trình JVM
├── Java heap
│   ├── Young generation / Eden / Survivor (tùy collector)
│   └── Old generation hoặc vùng heap theo collector
│
├── Native memory của JVM
│   ├── Metaspace và Compressed Class Space
│   ├── Code Cache (mã máy JIT)
│   ├── Thread stacks của platform threads
│   ├── GC structures và remembered sets
│   ├── Compiler, symbol, handle và runtime structures
│   └── Direct buffer/native allocation do JVM quản lý
│
├── Bộ nhớ native của thư viện và ứng dụng
│   ├── JNI / FFM / thư viện C-C++
│   ├── Native allocator và cache riêng
│   └── Các vùng cấp phát ngoài NMT
│
└── Memory-mapped regions
    ├── Mapped files / mapped buffers
    ├── Shared libraries
    └── Các vùng ánh xạ runtime khác
```

Sơ đồ là bản đồ khái niệm, không phải phép cộng các vùng độc lập hoàn toàn. Một số vùng có thể được reserve nhưng chưa resident; mapping có thể chia sẻ trang với tiến trình khác; cách tính phụ thuộc hệ điều hành và công cụ.

## 3. Java heap: nơi chứa object và array

Java heap là vùng bộ nhớ runtime dùng để cấp phát phần lớn object và array Java. Garbage collector quản lý vòng đời các object trong heap dựa trên reachability.

Các cờ cơ bản:

```bash
java -Xms512m -Xmx1500m -jar app.jar
```

- `-Xms`: kích thước heap ban đầu/tối thiểu theo cấu hình JVM.
- `-Xmx`: giới hạn heap tối đa.

`-Xmx1500m` không có nghĩa tiến trình chỉ dùng tối đa 1500 MiB. Nó chỉ giới hạn Java heap; native memory và các mapping khác vẫn cần ngân sách riêng.

### 3.1. Heap used, committed và max

Khi đọc heap metrics, cần phân biệt:

- **Used:** dung lượng object đang chiếm trong heap tại thời điểm đo.
- **Committed:** dung lượng heap JVM đã commit để có thể sử dụng.
- **Max:** giới hạn heap tối đa mà JVM được cấu hình/cho phép sử dụng.

Thông thường `used <= committed <= max`, nhưng giá trị và hành vi co giãn phụ thuộc collector, cờ JVM và trạng thái runtime.

Ví dụ giả định:

| Heap metric | Giá trị | Ý nghĩa |
|---|---:|---|
| Used | 620 MiB | Object hiện chiếm khoảng 620 MiB |
| Committed | 900 MiB | JVM đã commit 900 MiB heap |
| Max | 1500 MiB | Heap có thể tăng tối đa đến 1500 MiB |

Nếu heap used là 620 MiB, không thể kết luận tiến trình chỉ tiêu thụ 620 MiB. Heap committed, native memory, stack, code cache và các vùng khác còn chiếm thêm tài nguyên.

### 3.2. Heap dump chỉ phản ánh heap

Heap dump hữu ích để phân tích object graph, số lượng instance và retained heap. Nó không phải ảnh chụp đầy đủ toàn bộ bộ nhớ tiến trình. Heap dump không trực tiếp mô tả đầy đủ thread stack native, Metaspace allocator, code cache, native allocation của thư viện hoặc mọi mapping của hệ điều hành.

Nếu RSS tăng nhưng heap usage ổn định, cần mở rộng điều tra sang native memory và process mappings thay vì chỉ phân tích heap dump.

## 4. Native memory và các vùng ngoài heap

### 4.1. Metaspace và Compressed Class Space

HotSpot lưu phần lớn metadata lớp trong Metaspace, được cấp phát từ native memory. Khi ứng dụng nạp nhiều lớp, tạo proxy hoặc giữ class loader cũ, Metaspace có thể tăng dù heap usage không tăng tương ứng.

Compressed Class Space là vùng địa chỉ dành cho một phần class metadata khi compressed class pointers được sử dụng. Nó thuộc tổ chức Metaspace của HotSpot, không phải Java heap.

Các cờ liên quan:

```bash
java -XX:MaxMetaspaceSize=512m -jar app.jar
```

`MaxMetaspaceSize` giới hạn Metaspace theo chính sách HotSpot; nó không giới hạn mọi native allocation của tiến trình. Nếu gặp `OutOfMemoryError: Metaspace` hoặc `Compressed class space`, tăng `-Xmx` không trực tiếp mở rộng vùng metadata đó.

### 4.2. Thread stack

Mỗi platform thread thường có native stack riêng. Stack chứa frame thực thi, local state và dữ liệu cần cho lời gọi phương thức/native transition. Tổng bộ nhớ stack có thể đáng kể nếu ứng dụng tạo nhiều platform thread.

`-Xss` cấu hình kích thước stack cho thread theo cách JVM hỗ trợ:

```bash
java -Xss1m -jar app.jar
```

Đây không phải cờ giới hạn tổng số thread hoặc tổng bộ nhớ native của tiến trình. Tổng stack reservation/commit còn phụ thuộc số thread, hệ điều hành, guard pages và cách JVM cấp phát.

Virtual thread có mô hình stack khác: continuation stack chunks được quản lý trong heap và có thể được lưu/khôi phục khi unmount. Không nên nhân số virtual thread với `-Xss` rồi xem đó là tổng native stack; carrier platform threads mới có native stacks.

### 4.3. Code Cache

JIT compiler tạo mã máy từ bytecode và lưu compiled code trong **Code Cache**, một vùng native memory. Code cache có giới hạn riêng và được JVM quản lý.

Cờ thường gặp:

```bash
java -XX:ReservedCodeCacheSize=256m -jar app.jar
```

Nếu code cache cạn hoặc bị phân mảnh theo cách runtime không thể đáp ứng compilation, JVM có thể giảm/tạm ngừng một số hoạt động biên dịch JIT. Đây là vấn đề khác với Java heap OOME.

### 4.4. Garbage collector và runtime structures

Collector cần native memory cho cấu trúc quản lý heap và quá trình thu gom. Ví dụ có thể gồm remembered sets, mark bitmaps, region metadata, card tables, task queues và các cấu trúc đồng bộ hóa. Tên và kích thước phụ thuộc collector.

Compiler threads, VM threads, symbol tables, handles, synchronization structures và các thành phần runtime khác cũng có thể dùng native memory. Không nên giả định mọi byte native đều thuộc Metaspace hoặc thread stacks.

### 4.5. Direct ByteBuffer

`ByteBuffer.allocateDirect()` tạo buffer có dữ liệu nằm ngoài Java heap theo cơ chế direct buffer của JDK:

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024 * 1024);
buffer.putInt(0, 42);
```

Object `ByteBuffer` wrapper vẫn là object Java trên heap, nhưng vùng dữ liệu backing của direct buffer được cấp phát ngoài heap. Điều này hữu ích cho một số I/O path và native interoperability, nhưng vùng nhớ direct vẫn tiêu thụ ngân sách của tiến trình.

`-XX:MaxDirectMemorySize` có thể giới hạn dung lượng direct buffer do JDK quản lý:

```bash
java -XX:MaxDirectMemorySize=512m -jar app.jar
```

Giới hạn này không phải trần cho mọi native memory. JNI, FFM, thư viện native hoặc memory mapping có thể tiêu thụ vùng khác. Direct buffer không còn được tham chiếu có thể cần thời gian để cleanup; không nên dựa vào GC tức thì để giải phóng native backing memory.

### 4.6. JNI, Foreign Function & Memory và thư viện native

Ứng dụng có thể cấp phát native memory thông qua JNI, Foreign Function & Memory API hoặc thư viện C/C++. Những vùng cấp phát này có thể không xuất hiện trong heap dump.

Ví dụ khái niệm với FFM API ở các JDK có hỗ trợ:

```java
// API cụ thể phụ thuộc phiên bản JDK và cách bật/chuẩn hóa FFM.
// Native memory cần được gắn với Arena/ResourceScope phù hợp
// và giải phóng theo vòng đời đã chọn.
```

Khi dùng native memory, phải xác định rõ ai sở hữu vùng nhớ, thời điểm giải phóng và cách ngăn truy cập sau khi đóng. Rò rỉ native memory có thể làm RSS tăng liên tục dù heap object được GC bình thường.

## 5. Virtual address, reserved, committed và resident memory

Các công cụ hệ điều hành có thể hiển thị nhiều đại lượng bộ nhớ. Chúng không đồng nghĩa với nhau.

- **Virtual address space / VIRT:** phạm vi địa chỉ ảo tiến trình sử dụng hoặc giữ chỗ. Có thể bao gồm vùng reserve chưa chiếm RAM vật lý.
- **Reserved:** vùng địa chỉ ảo được dành trước cho một mục đích.
- **Committed:** vùng đã được hệ điều hành/runtime cam kết cấp backing theo mô hình nền tảng. Ý nghĩa cụ thể khác giữa Windows và Linux.
- **Resident Set Size (RSS):** các trang hiện đang resident trong RAM cho tiến trình theo cách hệ điều hành báo cáo.
- **Proportional Set Size (PSS):** trên hệ thống hỗ trợ, phân bổ trang dùng chung theo tỷ lệ giữa các tiến trình.
- **Private memory:** phần trang riêng của tiến trình theo định nghĩa công cụ/hệ điều hành.

Ví dụ:

| Đại lượng | Giá trị giả định | Cách hiểu |
|---|---:|---|
| Virtual size | 5.0 GiB | Tiến trình có vùng địa chỉ ảo/mapping tổng cộng khoảng 5 GiB |
| RSS | 1.7 GiB | Khoảng 1.7 GiB trang đang resident |
| Heap used | 700 MiB | Object đang sử dụng khoảng 700 MiB |
| Heap committed | 1.2 GiB | JVM đã commit 1.2 GiB heap |

Không thể lấy virtual size trừ heap used để suy ra native memory. Virtual size có thể bao gồm reserve, shared libraries, file mappings và các vùng chưa resident. RSS cũng có thể tính trang dùng chung theo cách khác với PSS.

## 6. Tổng bộ nhớ tiến trình: một mô hình ngân sách

Để lập ngân sách sơ bộ, có thể phân nhóm:

```text
Process memory footprint
  = Java heap resident/committed contribution
  + Metaspace and class space contribution
  + platform thread stacks
  + code cache and JIT/compiler memory
  + GC/runtime native structures
  + direct buffers and mapped regions
  + JNI/FFM/third-party native allocations
  + shared libraries and other OS mappings
```

Đây là mô hình tư duy, không phải công thức chính xác để cộng các metric. Một vùng committed không nhất thiết resident hoàn toàn; shared mapping có thể bị tính nhiều lần; cgroup accounting có thể tính cache và kernel memory theo chính sách riêng.

Ví dụ ngân sách giả định cho container 2 GiB:

| Nhóm | Ngân sách mục tiêu |
|---|---:|
| Heap resident/committed contribution | 1100 MiB |
| Metaspace và class space | 180 MiB |
| Thread stacks | 120 MiB |
| Code cache và JIT | 100 MiB |
| GC/runtime native | 120 MiB |
| Direct buffers | 180 MiB |
| JNI/native libraries và phần khác | 100 MiB |
| Dự phòng/dao động hệ điều hành | 148 MiB |
| **Tổng** | **2048 MiB** |

Các giá trị chỉ minh họa. Khi triển khai, phải đo workload thật và để headroom cho peak allocation, thread burst, GC, native library và page accounting. Không đặt `-Xmx` bằng toàn bộ memory limit container.

## 7. Container memory limit và OOM kill

Trong môi trường container, memory limit có thể thấp hơn RAM vật lý của máy host. JVM hiện đại có thể nhận diện container và điều chỉnh ergonomics, nhưng cấu hình vẫn cần được xác minh trong đúng runtime.

Các cờ thường gặp:

- `-XX:MaxRAMPercentage`: tỷ lệ RAM khả dụng mà JVM dùng để tính heap max theo ergonomics.
- `-XX:InitialRAMPercentage`: tỷ lệ để tính heap ban đầu theo ergonomics.
- `-XX:MaxRAM`: giới hạn RAM mà JVM dùng trong phép tính ergonomics ở các môi trường hỗ trợ.

Ví dụ:

```bash
java -XX:MaxRAMPercentage=60 -jar app.jar
```

60% không có nghĩa tổng tiến trình chỉ dùng 60% memory limit. Nó điều khiển heap sizing theo ergonomics; native memory vẫn cần ngân sách riêng.

Trên Linux cgroup v2, các file như `memory.max`, `memory.current` và `memory.events` giúp xem giới hạn, mức sử dụng và sự kiện OOM của cgroup. Trên cgroup v1, tên file và cấu trúc khác. Khi tiến trình bị kill bởi kernel, có thể không có Java `OutOfMemoryError` trong log vì JVM không có cơ hội ném exception.

## 8. Native Memory Tracking (NMT)

**Native Memory Tracking** là tính năng HotSpot dùng để theo dõi một số nhóm native memory mà JVM quản lý. NMT phải được bật khi khởi động JVM; không thể bật đầy đủ hồi tố cho tiến trình đã chạy mà chưa bật.

Khởi động ở chế độ summary:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Hoặc detail để có phân tích sâu hơn và overhead cao hơn:

```bash
java -XX:NativeMemoryTracking=detail -jar app.jar
```

Lấy baseline và xem thống kê:

```bash
jcmd 24680 VM.native_memory baseline
jcmd 24680 VM.native_memory summary
```

Sau khi chạy workload:

```bash
jcmd 24680 VM.native_memory summary.diff
```

Các nhóm thường thấy trong NMT có thể gồm:

- `Java Heap`
- `Class` (liên quan class metadata/Metaspace)
- `Thread`
- `Code`
- `GC`
- `Compiler`
- `Internal`
- `Other`

Tên nhóm và chi tiết phụ thuộc phiên bản. NMT phân loại theo cách JVM quản lý allocation; không đảm bảo theo dõi toàn bộ native allocation do thư viện bên thứ ba tự thực hiện. Vì vậy, NMT không phải phép đo đầy đủ RSS và không thay thế công cụ hệ điều hành.

### 8.1. Reserved và committed trong NMT

NMT thường hiển thị reserved và committed theo nhóm. Reserved phản ánh vùng địa chỉ JVM giữ chỗ; committed phản ánh phần được commit. Hai chỉ số này không nên được xem là RSS hoặc tổng RAM vật lý đã dùng.

Nếu `reserved` lớn nhưng `committed` nhỏ, không có nghĩa toàn bộ reserved đã chiếm RAM. Nếu RSS tăng nhưng NMT ổn định, có thể có allocation ngoài phạm vi NMT, thay đổi residency của mapping, page cache hoặc accounting khác của hệ điều hành.

## 9. Quan sát DirectByteBuffer và các buffer pool

Java cung cấp `BufferPoolMXBean` để xem số liệu các buffer pool, bao gồm direct và mapped buffer nếu runtime hỗ trợ:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public class BufferPoolMetrics {
    public static void main(String[] args) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.println("name=" + pool.getName());
            System.out.println("count=" + pool.getCount());
            System.out.println("used=" + pool.getMemoryUsed());
            System.out.println("capacity=" + pool.getTotalCapacity());
        }
    }
}
```

`getMemoryUsed()` và `getTotalCapacity()` là các số liệu theo buffer pool; chúng không nhất thiết bằng RSS tăng thêm vì page residency, alignment, allocator overhead và cách mapping hoạt động. Hãy dùng chúng như một góc nhìn bổ sung.

## 10. Công cụ hệ điều hành để xem process memory

### 10.1. Linux

Một số lệnh thường dùng:

```bash
ps -o pid,rss,vsz,comm -p 24680
cat /proc/24680/status
cat /proc/24680/smaps_rollup
```

- `VmSize`/VSZ phản ánh virtual address space theo cách Linux báo cáo.
- `VmRSS`/RSS phản ánh trang resident.
- `smaps_rollup` cung cấp tổng hợp mapping, bao gồm private/shared và PSS trên kernel hỗ trợ.

Để kiểm tra cgroup v2:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

Đường dẫn thực tế phụ thuộc cgroup namespace và cách container runtime mount hierarchy.

### 10.2. Windows

Trên Windows, có thể dùng Task Manager, Process Explorer hoặc VMMap để xem working set, private bytes, commit size và memory mappings. Các cột này không đồng nghĩa với heap used của JVM. Hãy đối chiếu PID đúng và hiểu định nghĩa từng metric trước khi so sánh.

## 11. Heap dump, NMT và OS metrics bổ sung cho nhau

| Công cụ | Trả lời câu hỏi | Giới hạn |
|---|---|---|
| Heap dump / Eclipse MAT | Object nào còn sống? Object nào giữ retained heap lớn? | Không cho biết đầy đủ native allocation |
| GC log | Heap/GC thay đổi thế nào? Pause và các pha GC ra sao? | Không liệt kê toàn bộ process memory |
| NMT | JVM quản lý native memory theo nhóm nào và tăng ở đâu? | Không bao phủ mọi allocation native bên thứ ba; không phải RSS |
| BufferPoolMXBean | Direct/mapped buffer pool đang dùng bao nhiêu theo JVM metrics? | Không bằng chính xác RSS hoặc tổng native memory |
| OS process metrics | RSS, virtual size, private/shared memory ra sao? | Không trực tiếp giải thích object graph hoặc nguồn allocation Java |
| cgroup metrics | Container đang dùng bao nhiêu memory và có sự kiện OOM không? | Phạm vi accounting tùy phiên bản cgroup/runtime |

Muốn giải thích đầy đủ, thường phải đối chiếu ít nhất heap metrics, NMT và OS/container metrics theo cùng mốc thời gian.

## 12. Quy trình điều tra khi RSS tăng nhưng heap ổn định

1. **Xác nhận đúng tiến trình và giới hạn:** lấy PID, container memory limit, `memory.current`/RSS và thời điểm tăng.
2. **Đo heap:** xem used, committed, max, GC log và xu hướng sau GC.
3. **Đo NMT:** nếu đã bật, lấy `VM.native_memory summary` và so sánh baseline bằng `summary.diff`.
4. **Kiểm tra Metaspace:** xem class count, class loader stats và xu hướng metadata.
5. **Kiểm tra thread:** xem số platform thread, `-Xss`, thread stack usage và thread dump.
6. **Kiểm tra code cache/GC:** đối chiếu NMT nhóm Code, GC, Compiler và các metrics runtime.
7. **Kiểm tra direct/mapped buffer:** đọc `BufferPoolMXBean`, cấu hình `MaxDirectMemorySize` và vòng đời buffer.
8. **Kiểm tra native allocation:** rà soát JNI, FFM, thư viện C/C++, allocator riêng và memory mapping.
9. **Đối chiếu OS:** dùng `/proc/PID/smaps_rollup`, Process Explorer/VMMap hoặc công cụ tương ứng để tìm mapping/private bytes tăng.
10. **Tái hiện và so sánh:** chạy workload có kiểm soát, lấy baseline/diff và thay đổi một yếu tố mỗi lần.

Nếu NMT ổn định nhưng RSS tăng, đừng kết luận ngay NMT sai. Có thể vùng nhớ đã reserve/commit trước đó trở nên resident, thư viện ngoài NMT cấp phát thêm, hoặc OS accounting thay đổi. Cần kết hợp mapping và native allocator diagnostics.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `-Xmx` là giới hạn bộ nhớ tiến trình | `-Xmx` chỉ giới hạn Java heap |
| Heap used bằng process RSS | RSS còn có native memory, mapping, stack và các trang khác |
| Reserved đồng nghĩa đã chiếm RAM | Reserved chủ yếu là giữ chỗ địa chỉ ảo; committed/resident là khái niệm khác |
| Heap dump cho thấy toàn bộ bộ nhớ JVM | Heap dump tập trung vào Java heap/object graph |
| Metaspace nằm trong Java heap | HotSpot cấp phát Metaspace từ native memory |
| DirectByteBuffer chỉ dùng heap | Wrapper ở heap; backing memory nằm ngoài heap theo cơ chế direct buffer |
| `MaxDirectMemorySize` giới hạn mọi native memory | Nó giới hạn direct buffer theo cơ chế JDK, không phải JNI/FFM/native library nói chung |
| NMT đo chính xác toàn bộ RSS | NMT theo dõi nhóm allocation JVM quản lý và có giới hạn phạm vi |
| Virtual thread cần một native stack `-Xss` riêng như platform thread | Virtual thread dùng continuation stack chunks; carrier platform thread có native stack |
| Container chỉ kill khi Java heap đầy | Container/kernel có thể OOM kill do tổng memory accounting vượt limit |
| RSS cao luôn có nghĩa memory leak | Có thể là page residency, cache, mapping hoặc native allocation hợp lệ; cần xem xu hướng và nguồn |

## 14. Tự kiểm tra kiến thức

1. Vì sao `-Xmx` không phải giới hạn tổng bộ nhớ tiến trình?
2. Phân biệt heap used, committed và max.
3. Metaspace, code cache và platform thread stack nằm ở đâu?
4. DirectByteBuffer có phần nào nằm trên heap và phần nào ngoài heap?
5. `MaxDirectMemorySize` giới hạn điều gì và không giới hạn điều gì?
6. Phân biệt virtual size, reserved, committed, RSS và PSS.
7. Vì sao heap dump không đủ để giải thích RSS tăng?
8. NMT phải được bật khi nào và có những giới hạn gì?
9. `BufferPoolMXBean` giúp theo dõi loại bộ nhớ nào?
10. Vì sao virtual thread không cần một native stack riêng như platform thread?
11. Khi container bị OOM kill nhưng không có Java OOME, nên kiểm tra metrics nào?
12. Xây dựng quy trình phân tích khi heap ổn định nhưng RSS tăng liên tục.

## 15. Ghi nhớ

Java heap chỉ chứa một phần bộ nhớ của tiến trình JVM. Ngoài heap còn có Metaspace, class space, platform thread stacks, code cache, GC/runtime structures, direct buffers, JNI/FFM/native libraries và memory mappings. `-Xmx` chỉ giới hạn heap; reserved, committed, RSS, PSS và cgroup memory là các số đo khác nhau. Khi RSS tăng nhưng heap ổn định, hãy đối chiếu NMT, buffer pool metrics, thread count, OS mappings và container accounting. Heap dump giải thích object retention; NMT và công cụ hệ điều hành giúp tìm phần bộ nhớ nằm ngoài heap.
