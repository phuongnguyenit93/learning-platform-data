# Native Memory Tracking và điều kiện bật khi khởi động

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích Native Memory Tracking (NMT) theo dõi loại bộ nhớ nào trong HotSpot JVM và những vùng nào nằm ngoài phạm vi của nó.
- Phân biệt `reserved`, `committed` và resident memory/RSS khi đọc báo cáo native memory.
- Chọn giữa NMT `summary` và `detail` theo mục tiêu điều tra.
- Bật NMT đúng cách ngay khi JVM khởi động và hiểu vì sao không thể bật hồi tố trên một tiến trình đang chạy.
- Dùng `jcmd VM.native_memory` để xem tổng quan, tạo baseline và so sánh mức tăng theo thời gian.
- Diễn giải các nhóm `Class`, `Thread`, `Code`, `GC`, `Compiler`, `Internal` và những nhóm khác.
- Kết hợp NMT với BufferPoolMXBean, heap dump, JFR và công cụ hệ điều hành để tìm nguồn memory growth.
- Đánh giá overhead, giới hạn của NMT và lập kế hoạch thu thập dữ liệu trong môi trường production.

## 1. Vì sao cần theo dõi native memory?

Một tiến trình Java sử dụng nhiều vùng bộ nhớ ngoài Java heap. Khi service chạy lâu, RSS hoặc container memory có thể tăng dù heap occupancy không tăng tương ứng. Nếu chỉ xem heap dump hoặc biểu đồ heap, ta có thể bỏ sót nguyên nhân.

Các vùng ngoài heap thường gồm:

- Metaspace và class metadata.
- Native stack của platform thread.
- JIT code cache.
- Cấu trúc dữ liệu nội bộ của GC và compiler.
- Direct/mapped buffers và các vùng native phục vụ I/O.
- Thư viện JNI, allocator, memory mapping và những vùng do native code quản lý.
- Các cấu trúc runtime, symbol table, arena và dữ liệu serviceability.

Một số vùng được HotSpot quản lý trực tiếp; một số khác do JDK library, thư viện bên thứ ba hoặc hệ điều hành cấp phát. Không phải tất cả đều xuất hiện trong cùng một công cụ hoặc cùng một nhóm thống kê.

**Native Memory Tracking (NMT)** là tính năng của HotSpot dùng để ghi nhận lượng bộ nhớ mà các thành phần nội bộ JVM reserve/commit theo nhóm và, ở mức chi tiết, theo call site. NMT giúp trả lời câu hỏi: “HotSpot đang dùng hoặc giữ những vùng native memory nào, và nhóm nào đang tăng?”

NMT không phải heap profiler và không phải công cụ đo toàn bộ RSS. Cần kết hợp nó với số liệu OS, buffer pool metrics, heap analysis và công cụ native khi điều tra đầy đủ tiến trình.

## 2. NMT theo dõi gì và không theo dõi gì?

### 2.1. Phạm vi theo dõi

NMT ghi nhận các allocation/reservation mà HotSpot quản lý và gắn nhãn được. Báo cáo thường chia thành các nhóm như:

| Nhóm NMT thường gặp | Nội dung khái quát |
|---|---|
| `Java Heap` | Vùng địa chỉ và bộ nhớ heap JVM reserve/commit |
| `Class` | Class metadata, Metaspace và các cấu trúc liên quan class loading |
| `Thread` | Native thread stack và một số cấu trúc liên quan thread |
| `Code` | Code cache chứa mã máy được JIT tạo ra |
| `GC` | Cấu trúc native phục vụ garbage collector |
| `Compiler` | Bộ nhớ cho compiler và các cấu trúc biên dịch |
| `Internal` | Các allocation nội bộ JVM không được xếp vào nhóm cụ thể khác |
| `Symbol` | Symbol và chuỗi nội bộ của VM |
| `Native Memory Tracking` | Bộ nhớ dùng cho chính cơ chế NMT |
| `Arena Chunk` và `Other` | Các nhóm arena/cấu trúc khác tùy JDK và implementation |

Tên nhóm, cách phân loại và số trường hiển thị phụ thuộc phiên bản HotSpot. Hãy đọc header và category trong output của đúng JDK đang chạy.

### 2.2. Những vùng NMT không bao quát đầy đủ

NMT không theo dõi mọi allocation native trong process. Những nguồn có thể nằm ngoài phạm vi hoặc không được phân loại đầy đủ gồm:

- `malloc()`/`mmap()` do thư viện JNI hoặc thư viện C/C++ bên thứ ba tự gọi.
- Allocation nội bộ của một số JDK class libraries không được HotSpot NMT instrument.
- Bộ nhớ của driver, agent hoặc thư viện native ngoài JVM.
- File-backed mapping, shared memory và các vùng do OS quản lý mà không đi qua allocation path được NMT theo dõi.
- Một số chi phí của allocator, fragmentation hoặc resident pages không phản ánh trực tiếp bằng số committed của NMT.

Vì vậy, nếu RSS tăng mạnh nhưng tổng NMT gần như ổn định, không thể kết luận số liệu OS sai. Có thể memory tăng đến từ thư viện native, mapping, allocator fragmentation hoặc vùng không nằm trong phạm vi NMT.

### 2.3. NMT không giải thích object Java còn sống

NMT không cho biết object Java nào đang giữ heap hoặc object nào tham chiếu đến object khác. Để tìm memory leak trong Java heap, dùng heap dump và công cụ như Eclipse MAT. NMT có nhóm `Java Heap` để báo cáo vùng heap reserve/commit, nhưng không thay thế histogram, dominator tree hoặc retained-size analysis.

## 3. Phân biệt reserved, committed và RSS

Đây là ba khái niệm rất dễ bị nhầm khi đọc báo cáo native memory.

### 3.1. Reserved memory

`Reserved` là vùng địa chỉ ảo mà JVM đã dành chỗ để có thể sử dụng. Reserve không có nghĩa toàn bộ vùng đó đã được cấp backing memory vật lý hoặc đang chiếm RAM tương ứng.

Ví dụ, JVM có thể reserve một vùng heap lớn để có không gian địa chỉ liên tục, nhưng chỉ commit một phần theo nhu cầu và chính sách collector/OS.

### 3.2. Committed memory

`Committed` là lượng vùng mà JVM đã commit để có thể sử dụng theo cơ chế quản lý bộ nhớ của runtime/OS. Committed thường là chỉ số gần hơn với lượng memory đã được cấp backing so với reserved, nhưng không đồng nghĩa chính xác với số byte đang resident trong RAM tại mọi thời điểm.

Việc commit, page-in, page-out và residency phụ thuộc hệ điều hành, page policy, memory mapping và cách JVM quản lý từng vùng.

### 3.3. RSS / resident memory

RSS (Resident Set Size) phản ánh các trang của process đang resident trong RAM theo cách đo của OS. RSS có thể bao gồm:

- Trang heap và native memory đang resident.
- Shared libraries hoặc file-backed mappings.
- Stack pages của thread.
- Các mapping và allocation ngoài phạm vi NMT.

RSS cũng có cách tính riêng với shared pages và có thể khác giữa công cụ. Không nên cộng tất cả category NMT rồi kỳ vọng bằng RSS chính xác.

```mermaid
flowchart TB
    A[Virtual address space cua process] --> B[Reserved regions]
    B --> C[Committed regions]
    C --> D[Pages dang resident]
    A --> E[Mapping / shared / native allocations khac]
    E --> D
    B -. khong phai tat ca deu commit .-> F[Reserved chua commit]
```

Sơ đồ thể hiện quan hệ khái niệm. Reserved, committed và resident không phải ba tập hợp có thể cộng/trừ đơn giản trong mọi hệ điều hành.

### 3.4. Ví dụ đọc một dòng NMT

Một báo cáo có thể hiển thị dạng:

```text
-                    Java Heap (reserved=4096MB, committed=1024MB)
                            (mmap: reserved=4096MB, committed=1024MB)
```

Đây là ví dụ minh họa. Có thể diễn giải rằng JVM reserve 4 GiB địa chỉ cho heap và commit 1 GiB tại thời điểm báo cáo. Không thể kết luận RSS của heap đúng bằng 1 GiB chỉ từ dòng này.

## 4. Điều kiện quan trọng: bật NMT khi JVM khởi động

### 4.1. NMT mặc định tắt

Native Memory Tracking thường mặc định ở trạng thái `off`. Muốn có dữ liệu NMT, phải khởi động JVM với tùy chọn phù hợp:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Hoặc bật mức chi tiết:

```bash
java -XX:NativeMemoryTracking=detail -jar application.jar
```

Giá trị thường dùng:

| Giá trị | Ý nghĩa |
|---|---|
| `off` | Tắt NMT; đây thường là mặc định |
| `summary` | Theo dõi tổng quan theo nhóm/category |
| `detail` | Theo dõi chi tiết hơn, gồm allocation call site và thông tin virtual memory map theo khả năng JDK |

### 4.2. Không thể bật hồi tố cho tiến trình đang chạy

NMT cần được khởi tạo trong quá trình JVM startup để instrument và ghi nhận các allocation/reservation ngay từ đầu. Không thể dùng `jcmd` để bật NMT đầy đủ cho một JVM đã chạy mà trước đó không bật tracking.

Nếu truy vấn một tiến trình không bật NMT, lệnh `VM.native_memory` sẽ báo NMT chưa được bật hoặc không có dữ liệu tương ứng. Cách xử lý là lên kế hoạch restart tiến trình với flag phù hợp, sau đó thu thập baseline mới.

Đây là lý do cần quyết định NMT trước khi deploy hoặc trước khi tái khởi động service dùng để điều tra. Bật NMT sau khi RSS đã tăng không thể khôi phục lịch sử allocation trước thời điểm bật.

### 4.3. Chọn mức tracking ngay từ đầu

- Chọn `summary` nếu cần xu hướng theo nhóm memory với chi phí tracking thấp hơn.
- Chọn `detail` nếu cần xác định call site native allocation của HotSpot hoặc cần thông tin chi tiết hơn về vùng memory.
- Nếu chưa biết có cần detail hay không, có thể bắt đầu bằng summary trong một lần restart có kiểm soát, rồi dùng detail ở lần chạy điều tra chuyên sâu.

Không thể giả định chuyển từ summary sang detail sau khi tiến trình đã chạy sẽ tái tạo đầy đủ lịch sử chi tiết. Hãy kiểm tra giới hạn của JDK; thông thường mức tracking được chọn khi startup.

## 5. Overhead và cách chọn môi trường bật NMT

NMT cần thêm metadata và công việc ghi nhận allocation. Vì vậy nó có thể làm tăng memory usage và giảm hiệu năng ở mức độ phụ thuộc workload, JDK và tracking level. `detail` thường có chi phí cao hơn `summary`.

Một số tài liệu HotSpot ghi nhận overhead hiệu năng ở mức vài phần trăm, đôi khi khoảng 5–10% trong workload nhất định; đây không phải con số cố định cho mọi ứng dụng. Hãy đo trên JDK và workload thực tế trước khi bật rộng rãi.

Gợi ý lựa chọn:

| Mục tiêu | Mức nên cân nhắc | Lưu ý |
|---|---|---|
| Theo dõi xu hướng native memory trong một lần chạy có kiểm soát | `summary` | Ít chi tiết hơn, phù hợp khoanh vùng category tăng |
| Điều tra một category HotSpot tăng bất thường | `detail` | Có thể cung cấp call site sâu hơn; overhead cao hơn |
| So sánh memory theo các giai đoạn load test | `summary` hoặc `detail` tùy câu hỏi | Cần giữ cùng mức tracking giữa các lần so sánh |
| Production nhạy latency | Đánh giá overhead trước, rollout có kiểm soát | Không bật detail diện rộng khi chưa đo |
| Tiến trình đã chạy với NMT off | Cần restart để thu thập NMT | Không có cách bật hồi tố đầy đủ |

Nếu cần xác định native leak do thư viện bên thứ ba, NMT có thể không đủ ngay cả ở `detail`; có thể cần native profiler, allocator profiling hoặc OS mapping inspection.

## 6. Xem báo cáo bằng `jcmd VM.native_memory`

`jcmd` attach vào một JVM đang chạy và gửi diagnostic command. Các lệnh dưới đây là ví dụ phổ biến trên HotSpot; cú pháp chi tiết và quyền attach phụ thuộc JDK/OS.

### 6.1. Xem summary

```bash
jcmd <pid> VM.native_memory summary
```

Có thể yêu cầu đơn vị dễ đọc:

```bash
jcmd <pid> VM.native_memory summary scale=MB
```

Báo cáo thường có tổng reserved/committed và breakdown theo category. Hãy ghi lại thời điểm, PID, JDK và mức tracking để có thể so sánh chính xác.

### 6.2. Xem detail

```bash
jcmd <pid> VM.native_memory detail scale=MB
```

Ở mức `detail`, output có thể chứa call site/stack trace của các allocation mà NMT theo dõi và thông tin virtual memory map. Điều này giúp xác định component hoặc đường gọi HotSpot tạo ra vùng memory.

Detail không phải stack trace cho mọi native allocation trong process. Nếu allocation đến từ thư viện ngoài phạm vi instrument của HotSpot, nó có thể không xuất hiện.

### 6.3. Xem trạng thái NMT

```bash
jcmd <pid> VM.native_memory
```

Output cho biết trạng thái tracking và các thông tin NMT mà JVM hỗ trợ. Nếu không chắc lệnh nào khả dụng, chạy:

```bash
jcmd <pid> help VM.native_memory
```

hoặc xem danh sách lệnh:

```bash
jcmd <pid> help
```

Không nên dùng PID của một tiến trình khác hoặc chạy lệnh trên một JVM không bật NMT rồi suy luận rằng native memory bằng zero.

## 7. Baseline và diff: tìm category đang tăng

Một snapshot chỉ cho biết trạng thái tại một thời điểm. Muốn tìm nguồn tăng, cần tạo baseline rồi so sánh sau khi workload chạy.

### 7.1. Quy trình cơ bản

```bash
# 1. Tao baseline sau startup/warm-up
jcmd <pid> VM.native_memory baseline

# 2. Chay workload dai dien trong mot khoang thoi gian

# 3. So sanh tong quan voi baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

`summary.diff` hiển thị thay đổi so với baseline theo category. Tùy output, có thể thấy mức tăng/giảm của reserved và committed.

### 7.2. Detail diff

Nếu JVM được khởi động với `detail`, có thể xem thay đổi chi tiết:

```bash
jcmd <pid> VM.native_memory detail.diff scale=MB
```

Detail diff giúp tìm call site hoặc vùng memory tăng trong khoảng đo. Nó hữu ích khi summary cho thấy `Thread`, `Class`, `Code` hoặc `Internal` tăng nhưng chưa biết đường cấp phát cụ thể.

### 7.3. Đo qua nhiều giai đoạn

Một quy trình điều tra có thể dùng nhiều mốc:

1. Warm-up xong, tạo baseline A.
2. Chạy workload ổn định 10–15 phút, lấy summary diff A.
3. Dừng workload và đợi cleanup/GC/runtime settle, tạo baseline B nếu cần.
4. Chạy workload khác hoặc tăng concurrency, lấy diff B.
5. So sánh các category và call site tăng theo từng giai đoạn.

Khoảng thời gian chỉ là ví dụ. Chọn theo thời gian sống của workload và tốc độ tăng memory. Giữ cùng PID; nếu JVM restart, baseline cũ không còn có ý nghĩa cho tiến trình mới.

### 7.4. Diff tăng không tự động là leak

Một category tăng có thể là tăng trưởng bình thường:

- Thread count tăng làm thread stack và cấu trúc thread tăng.
- Class loading làm Metaspace/class metadata tăng.
- JIT warm-up làm code cache tăng.
- GC mở rộng internal structures theo heap/workload.
- Buffer pool hoặc cache native tăng theo concurrency.

Để nghi ngờ leak, quan sát xu hướng qua nhiều chu kỳ workload và sau khi workload kết thúc. Nếu memory tiếp tục tăng đơn điệu mà không có lý do lifecycle, cần điều tra sâu hơn.

## 8. Diễn giải các category thường gặp

### 8.1. `Class`

Category `Class` liên quan class metadata và các cấu trúc class loading. Metaspace tăng có thể là bình thường khi ứng dụng load thêm class hoặc tạo proxy/lambda/generated class.

Nếu tăng liên tục qua nhiều lần redeploy hoặc sau khi plugin/module được unload, kiểm tra:

- ClassLoader còn được giữ bởi thread, ThreadLocal, static registry hoặc JNI global reference.
- Class/proxy được sinh liên tục do cấu hình cache hoặc framework.
- Class unloading có diễn ra sau khi class loader không còn reachable không.
- Metaspace committed/reserved và class count thay đổi ra sao.

NMT cho biết lượng memory theo category; để tìm class/class loader cụ thể cần dùng classloader statistics, heap dump hoặc công cụ tương ứng.

### 8.2. `Thread`

Category `Thread` có thể phản ánh native stack và các cấu trúc quản lý thread. Khi platform thread count tăng, native stack reservation có thể tăng đáng kể.

Điều tra:

- Số platform thread đang sống và peak thread count.
- Thread pool có tạo thread không giới hạn không.
- `-Xss` có đang đặt quá lớn so với call depth cần thiết không.
- Thread có bị leak do executor không shutdown hoặc thread chờ vô hạn không.

Virtual thread không đồng nghĩa một native stack riêng cho mỗi virtual thread. Virtual thread được mount lên carrier platform thread; stack/chunk của virtual thread có mô hình lưu trữ khác. Không nên nhân số virtual thread với `-Xss` để ước lượng native stack.

### 8.3. `Code`

Category `Code` thường liên quan code cache chứa mã máy do JIT compiler tạo ra. Tăng trong giai đoạn warm-up có thể là bình thường. Nếu code cache gần đầy, JIT có thể bị hạn chế compile hoặc có cảnh báo code cache full tùy cấu hình.

Đối chiếu NMT với code cache statistics và compiler log/diagnostics; không kết luận code cache leak chỉ từ một snapshot tăng.

### 8.4. `GC`

Category `GC` chứa các cấu trúc native phục vụ collector, ví dụ metadata/bitmap/remembered-set-related structures tùy collector. Kích thước có thể phụ thuộc heap size, region count, collector và workload.

Nếu `GC` tăng, đối chiếu heap capacity, collector, region size, số region, GC log và flags. Một heap lớn hơn có thể kéo theo cấu trúc GC lớn hơn mà không phải leak.

### 8.5. `Compiler` và `Internal`

`Compiler` liên quan bộ nhớ cho JIT/compiler. `Internal` là nhóm tổng hợp cho nhiều allocation nội bộ HotSpot. Hãy dùng `detail` để xem call site nếu cần, nhưng nhớ rằng category là cách phân loại implementation và có thể thay đổi theo JDK.

### 8.6. `Native Memory Tracking`

NMT tự dùng bộ nhớ để ghi nhận các allocation. Khi bật tracking, category này có thể xuất hiện trong báo cáo. Đây là một phần overhead cần tính khi so sánh một lần chạy bật NMT với một lần chạy tắt NMT.

## 9. Đối chiếu NMT với công cụ khác

### 9.1. NMT và OS RSS

Trên Linux, có thể xem thông tin process memory bằng:

```bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
```

`smaps_rollup` và `pmap` cung cấp góc nhìn mapping/resident/dirty pages theo OS. Trên Windows, Process Explorer hoặc VMMap có thể giúp phân tích virtual memory, committed và working set.

Nếu NMT committed tăng cùng RSS, category tương ứng có thể là hướng điều tra tốt. Nếu RSS tăng nhưng NMT không tăng tương ứng, xem xét allocation ngoài NMT, shared/file-backed mappings, allocator fragmentation và native library.

### 9.2. Direct buffer metrics

NIO direct/mapped buffers có thể được theo dõi bằng `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s: count=%d, memoryUsed=%d, totalCapacity=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity()
    );
}
```

Các pool phổ biến có thể có tên `direct` và `mapped`, tùy runtime. Metrics cho biết số buffer, memory used và total capacity theo pool. Chúng bổ sung góc nhìn về NIO buffers nhưng không phải báo cáo toàn bộ native memory.

### 9.3. NMT và heap dump

- NMT: theo dõi vùng native memory HotSpot quản lý.
- Heap dump: object Java còn sống, object graph, dominator và retained size.
- JFR: allocation, GC, thread, CPU và event theo timeline.
- OS memory maps: RSS, mappings, resident/dirty pages và các vùng ngoài phạm vi JVM.

Kết hợp các công cụ giúp phân biệt heap leak, native allocation growth, thread stack growth, class metadata growth và memory mapping.

## 10. Ví dụ điều tra native memory tăng

Giả sử một service có RSS tăng từ 1,5 GiB lên 3 GiB sau vài giờ, trong khi heap occupancy sau GC gần như ổn định.

Quy trình:

1. Xác nhận JVM đã bật NMT từ startup bằng `jcmd <pid> VM.native_memory`.
2. Lấy `summary scale=MB` để ghi baseline hiện tại.
3. Quan sát workload đại diện và lấy `summary.diff scale=MB` sau một khoảng thời gian.
4. Xác định category tăng rõ nhất, ví dụ `Thread`, `Class`, `Code` hoặc `Internal`.
5. Nếu cần, restart lần kế tiếp với `detail` và dùng `detail.diff` để tìm call site HotSpot.
6. Đối chiếu thread count, class loader statistics, code cache, GC log và direct buffer metrics.
7. So sánh NMT committed với RSS/`smaps_rollup`.
8. Nếu RSS tăng nhưng NMT ổn định, dùng native allocator profiler, OS mapping inspection hoặc công cụ của thư viện JNI để tìm nguồn ngoài phạm vi.
9. Sau khi workload dừng, theo dõi memory có giảm/ổn định không; phân biệt cache có chủ đích với leak.
10. Kiểm tra lại sau khi sửa bằng cùng workload và cùng NMT level.

### 10.1. Ví dụ giả lập về category diff

```text
Category         Reserved change     Committed change
Thread           +128 MB              +64 MB
Class             +12 MB              +10 MB
Code               +4 MB               +4 MB
GC                 +2 MB               +2 MB
Internal           +1 MB               +1 MB
```

Các số trên chỉ minh họa cách đọc, không phải kết quả đo. `Thread` tăng nổi bật gợi ý kiểm tra thread count, thread stack và executor lifecycle. Chưa đủ dữ liệu để kết luận thread leak: cần so sánh số thread thực tế và xem chúng có kết thúc sau khi workload giảm không.

## 11. Điều kiện vận hành và lưu ý bảo mật

### 11.1. NMT cần được lên kế hoạch ở startup

Nếu cần NMT trong môi trường test/performance, thêm flag vào đúng JVM launch command hoặc container entrypoint. Kiểm tra command line thực tế sau khi deploy, vì wrapper script hoặc orchestration có thể ghi đè `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` hoặc biến môi trường khác.

Không ghi nhận rằng NMT đã bật chỉ vì manifest có flag. Xác minh bằng `jcmd` trên PID đang chạy.

### 11.2. Quyền attach và môi trường production

`jcmd` cần attach vào tiến trình và có thể bị giới hạn bởi user identity, container namespace, PID visibility hoặc security policy. Chạy bằng user phù hợp và trong đúng container/host namespace.

Không mở rộng quyền attach hoặc chạy diagnostic command bằng tài khoản đặc quyền nếu không cần thiết. Thu thập output NMT theo quy trình vận hành và bảo vệ file log như dữ liệu nội bộ của hệ thống.

### 11.3. Giữ cùng điều kiện khi so sánh

So sánh NMT giữa hai phiên bản cần giữ nhất quán:

- JDK vendor/version và NMT level.
- Heap/collector flags và CPU/memory limits.
- Workload, concurrency, warm-up và thời gian đo.
- Trạng thái service (startup, steady state, shutdown).

Nếu thay đổi NMT level, JDK hoặc workload cùng lúc, không thể quy toàn bộ chênh lệch memory cho code change.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Cố bật NMT bằng `jcmd` sau khi JVM đã chạy với NMT off | Không có lịch sử/metadata cần thiết để bật đầy đủ | Bật bằng startup flag và restart có kiểm soát |
| Coi reserved là RAM đã dùng | Đánh giá quá cao memory thực tế | Phân biệt reserved, committed và RSS |
| Coi committed bằng RSS | Không thấy khác biệt mapping/residency và shared pages | Đối chiếu `/proc`, VMMap hoặc Process Explorer |
| Coi NMT là công cụ đo toàn bộ process native memory | Bỏ sót JNI/third-party/native library allocations | Kết hợp native profiler và OS memory maps |
| Dùng heap dump để tìm native allocation | Heap dump không mô tả đầy đủ vùng native | Dùng NMT/OS/native tools; heap dump chỉ cho Java object graph |
| Chỉ lấy một snapshot | Không biết category đang tăng hay chỉ có dung lượng ổn định | Tạo baseline và dùng diff qua nhiều giai đoạn |
| Bật detail trên mọi production instance mà chưa đo | Overhead và log/diagnostic cost không cần thiết | Bắt đầu summary, thử detail có kiểm soát |
| Category tăng đồng nghĩa leak | Có thể là warm-up, cache, thread growth hoặc heap sizing | Kiểm tra lifecycle và xu hướng sau khi tải giảm |
| So sánh hai run khác JDK/NMT level | Kết luận sai về memory growth | Giữ cùng runtime và điều kiện đo |

## 13. Quy trình bật và sử dụng NMT

1. **Xác định câu hỏi:** cần tổng quan category hay cần call site chi tiết?
2. **Chọn mức:** `summary` cho khoanh vùng; `detail` cho điều tra sâu hơn.
3. **Thêm startup flag:** `-XX:NativeMemoryTracking=summary` hoặc `detail`.
4. **Khởi động lại có kiểm soát:** NMT không thể được bật hồi tố đầy đủ.
5. **Xác minh:** dùng `jcmd <pid> VM.native_memory` và kiểm tra trạng thái tracking.
6. **Lấy snapshot:** `summary scale=MB` hoặc `detail scale=MB`.
7. **Tạo baseline:** `VM.native_memory baseline` sau warm-up hoặc tại mốc so sánh đã định.
8. **Chạy workload:** giữ concurrency và thời gian đủ đại diện.
9. **Xem diff:** `summary.diff` hoặc `detail.diff`; xác định category/call site tăng.
10. **Đối chiếu OS/JVM metrics:** RSS, `smaps_rollup`, BufferPoolMXBean, heap, thread count, JFR và class loading.
11. **Xác minh leak:** theo dõi sau khi workload giảm và kiểm tra lifecycle/retention.
12. **Đo lại sau sửa:** giữ cùng JDK, flags, workload và NMT level.

## 14. Tự kiểm tra sau bài học

1. NMT theo dõi loại allocation nào và vì sao nó không đại diện cho toàn bộ RSS?
2. Phân biệt reserved, committed và resident memory.
3. Vì sao NMT phải được bật lúc JVM khởi động?
4. `summary` và `detail` khác nhau ở mức thông tin nào?
5. Lệnh `VM.native_memory baseline` và `summary.diff` dùng trong quy trình nào?
6. Nếu category `Thread` tăng, cần kiểm tra thêm những thông tin nào?
7. Vì sao category `Class` tăng sau warm-up chưa đủ kết luận classloader leak?
8. NMT detail có thể bỏ sót allocation từ thư viện JNI bên thứ ba như thế nào?
9. Khi RSS tăng nhưng NMT committed ổn định, những nguồn memory nào cần xem xét?
10. BufferPoolMXBean bổ sung dữ liệu gì khi điều tra direct/mapped buffers?
11. Vì sao virtual thread count không thể nhân trực tiếp với `-Xss` để ước lượng native stack memory?
12. Cần giữ những điều kiện nào giống nhau khi so sánh hai lần đo NMT?

## Ghi nhớ

Native Memory Tracking là công cụ của HotSpot để theo dõi reserved/committed memory do các thành phần JVM quản lý, phân loại theo nhóm và có thể cung cấp call site ở mức `detail`. NMT mặc định tắt và phải được bật ngay khi JVM khởi động bằng `-XX:NativeMemoryTracking=summary` hoặc `detail`; không thể bật hồi tố đầy đủ cho tiến trình đã chạy với NMT off. `reserved` là vùng địa chỉ ảo đã dành chỗ, `committed` là vùng đã commit theo cơ chế runtime/OS, còn RSS là resident pages do hệ điều hành báo cáo; ba số này không thể coi là bằng nhau. Dùng `jcmd VM.native_memory`, tạo baseline và so sánh `summary.diff`/`detail.diff` để tìm category tăng. NMT không theo dõi mọi allocation JNI/third-party hoặc mọi vùng native trong process, vì vậy cần kết hợp OS memory maps, BufferPoolMXBean, heap dump, JFR và native profiler. Chọn mức tracking theo câu hỏi, đo overhead trên workload mục tiêu và giữ cùng điều kiện khi so sánh.
