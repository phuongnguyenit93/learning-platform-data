# Đọc NMT summary, detail, baseline và phần chênh lệch

Java heap không phải toàn bộ bộ nhớ mà một JVM sử dụng. Một process Java còn cần native memory cho thread stacks, metaspace, code cache, GC structures, compiler, direct buffers, memory mapping và các thành phần native khác. Vì vậy, một ứng dụng có thể chưa chạm `-Xmx` nhưng process vẫn tăng RSS hoặc bị container OOM do native memory và tài nguyên ngoài heap.

**Native Memory Tracking (NMT)** là tính năng chẩn đoán của HotSpot giúp theo dõi các vùng native memory mà JVM quản lý. NMT có thể xuất báo cáo tổng hợp (**summary**), báo cáo chi tiết theo allocation call site (**detail**), ghi một mốc (**baseline**) rồi tính phần thay đổi (**diff**) so với mốc đó. Kết hợp các báo cáo này giúp xác định nhóm bộ nhớ nào tăng theo thời gian và thu hẹp vị trí cần điều tra.

NMT không phải heap dump và cũng không phải bộ đo RSS của hệ điều hành. Nó chỉ theo dõi những allocation nằm trong phạm vi mà HotSpot NMT instrument; native library bên thứ ba hoặc JNI code tự gọi allocator của hệ điều hành có thể không xuất hiện đầy đủ. Cần đối chiếu NMT với OS metrics, BufferPoolMXBean, JFR, GC logs và dữ liệu ứng dụng.

Bài học thuộc chương **Bộ nhớ ngoài heap** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ thực thi, mô hình bộ nhớ, GC đến luồng và quản lý tài nguyên; bài này tập trung vào cách bật NMT, đọc summary/detail, tạo baseline và diễn giải phần chênh lệch để điều tra native memory growth.

Sau bài học, bạn có thể:

- Giải thích NMT theo dõi gì và những giới hạn coverage của nó.
- Bật NMT ở chế độ `summary` hoặc `detail` ngay từ lúc JVM khởi động.
- Phân biệt `reserved`, `committed`, allocation count và RSS.
- Đọc các category như Java Heap, Class, Thread, Code, GC, Compiler và Internal.
- Dùng `jcmd VM.native_memory` để lấy summary/detail và các báo cáo diff.
- Tạo baseline ở một mốc có ý nghĩa rồi lấy `summary.diff` hoặc `detail.diff`.
- Diễn giải giá trị tăng/giảm, tránh nhầm diff với tổng mức sử dụng.
- Dùng detail call sites để tìm nguồn tăng native memory.
- Kết hợp NMT với BufferPoolMXBean, JFR, GC logs và OS/container metrics.
- Xây dựng quy trình điều tra native memory growth trong production.

## 1. Vì sao cần theo dõi bộ nhớ ngoài heap?

Java heap chứa các object được quản lý bởi garbage collector. Nhưng JVM process còn sử dụng nhiều vùng nhớ khác:

- **Metaspace:** metadata của class và class loader.
- **Thread stacks:** stack native cho platform/OS threads và cấu trúc quản lý thread.
- **Code Cache:** mã máy được JIT compiler sinh ra.
- **GC memory:** remembered sets, marking bitmaps, region metadata và cấu trúc collector.
- **Compiler memory:** dữ liệu tạm và cấu trúc của JIT compiler.
- **Direct buffers:** vùng nhớ native được NIO dùng cho một số I/O paths.
- **Mapped files:** vùng địa chỉ process ánh xạ file hoặc vùng nhớ dùng chung.
- **Native libraries/JNI:** allocations do code native thực hiện.
- **VM internal memory:** symbol tables, arenas, handles, runtime metadata và các cấu trúc khác.

Do đó, `-Xmx` không phải giới hạn tổng bộ nhớ process. Ví dụ, một JVM có heap committed 3 GB, metaspace 400 MB, thread stacks 500 MB, code cache 200 MB, GC/internal memory 600 MB và native buffers 1 GB có thể cần nhiều bộ nhớ hơn đáng kể so với heap limit 3 GB. Đây chỉ là phép cộng minh họa; cách cấp phát và mức resident thực tế còn phụ thuộc OS, collector, JDK và workload.

### 1.1. Những triệu chứng cần NMT

- Container bị OOM kill dù Java heap chưa đầy.
- RSS tăng dần trong khi heap usage sau GC tương đối ổn định.
- Số thread tăng và native memory tăng theo.
- Metaspace hoặc class metadata tăng khi ứng dụng tạo nhiều class/class loader.
- Code Cache hoặc GC memory thay đổi bất thường.
- Một đợt deploy làm native memory tăng nhưng không rõ category nào.
- Muốn phân biệt tăng trưởng dài hạn với phần tăng tạm thời trong warm-up.

NMT giúp đặt câu hỏi đúng: bộ nhớ tăng ở category nào, được cấp phát qua call site nào và phần tăng đó xuất hiện trong khoảng thời gian nào?

## 2. NMT là gì và hoạt động ở đâu?

Native Memory Tracking là tính năng của HotSpot VM. Khi bật, JVM ghi nhận một số native allocations và ánh xạ chúng vào các memory categories. NMT có thể cung cấp hai mức thông tin:

- **Summary:** tổng hợp theo category, phù hợp để quan sát xu hướng với lượng dữ liệu thấp hơn.
- **Detail:** bổ sung thông tin allocation call site/stack trace cho các vùng được theo dõi, giúp thu hẹp nguồn cấp phát.

NMT được bật bằng JVM startup option. Nếu process khởi động mà NMT đang `off`, không thể lấy lại lịch sử allocation trước đó bằng cách chỉ gọi `jcmd` sau khi sự cố xảy ra. Hãy bật từ đầu nếu cần điều tra native memory trong vòng đời process.

### 2.1. NMT theo dõi những gì?

NMT theo dõi native memory mà HotSpot quản lý qua các đường allocation được instrument. Các category giúp phân loại nguồn tiêu thụ như heap reservation, class metadata, thread, code cache, GC và VM internal.

NMT có thể ghi nhận thông tin liên quan:

- Vùng địa chỉ được reserve.
- Phần memory đã commit cho mục đích sử dụng.
- Số lượng allocation hoặc mapping theo category.
- Với detail mode, call site/stack trace của allocation được theo dõi.

NMT không phải công cụ quan sát mọi byte mà process có thể chạm tới. JNI code gọi `malloc()` trực tiếp, native library riêng, allocator riêng, memory do kernel giữ và một số mapping bên ngoài đường theo dõi của HotSpot có thể không được NMT ghi nhận.

### 2.2. NMT không thay thế các công cụ khác

| Công cụ | Câu hỏi chính |
|---|---|
| NMT | HotSpot native memory categories nào đang reserve/commit và thay đổi ra sao? |
| Heap dump | Object nào còn reachable và giữ Java heap? |
| GC log | Collection nào xảy ra, pause bao lâu, heap thay đổi thế nào? |
| JFR | Allocation, thread, GC, lock và runtime events nào xuất hiện trong thời gian ghi? |
| BufferPoolMXBean | Các NIO buffer pools báo cáo bao nhiêu buffer/capacity/memory used? |
| OS/container metrics | RSS, virtual size, page residency, file descriptors, cgroup memory và native process footprint ra sao? |
| Native profiler/debugger | Native call stack hoặc allocator cụ thể nào đang cấp phát? |

Một kết luận đáng tin thường cần ghép nhiều nguồn. Ví dụ, NMT category `Thread` tăng cùng số platform threads và OS thread count tăng là bằng chứng mạnh hơn việc chỉ thấy RSS tăng.

## 3. Bật NMT lúc JVM khởi động

NMT có ba trạng thái thường dùng:

| Giá trị | Ý nghĩa |
|---|---|
| `off` | Tắt Native Memory Tracking; đây là mặc định nếu không cấu hình. |
| `summary` | Thu thập thống kê theo category. |
| `detail` | Thu thập thông tin chi tiết hơn, bao gồm allocation call sites cho các allocation được theo dõi. |

### 3.1. Bật summary

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Đây thường là lựa chọn khởi đầu khi muốn theo dõi native memory trong môi trường dài hạn. Summary đủ để thấy category nào tăng mà không tạo lượng call-site detail lớn. NMT có runtime overhead; tài liệu HotSpot thường nêu mức khoảng 5–10%, nhưng con số thực tế phụ thuộc workload, JDK build và chế độ tracking. Hãy đo overhead trước khi bật trên service nhạy latency.

### 3.2. Bật detail

```bash
java -XX:NativeMemoryTracking=detail -jar app.jar
```

Detail hữu ích khi summary cho thấy một category tăng nhưng chưa xác định được nguồn. Detail có thể tạo overhead CPU/memory lớn hơn summary; nên đo tác động trên workload đại diện và bật trong thời gian phù hợp với mục tiêu điều tra.

### 3.3. Xác nhận flag trên process

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
```

Kiểm tra process đúng PID và xác nhận `NativeMemoryTracking` đang ở chế độ mong muốn. Terminal có thể dùng JDK khác với service đang chạy.

### 3.4. Không thể bật lại lịch sử đã bỏ lỡ

Nếu JVM khởi động với NMT `off`, `jcmd <pid> VM.native_memory summary` sẽ không cung cấp đầy đủ thống kê như khi NMT đã được bật từ startup. NMT cần được khởi động cùng JVM để instrument allocation từ đầu. Với một process đang chạy mà chưa bật NMT, có thể phải dựa vào OS tools, JFR, BufferPoolMXBean hoặc native profiling; nếu cần NMT, lên kế hoạch bật ở lần restart tiếp theo.

## 4. Reserved và committed: hai con số khác nhau

NMT thường báo cáo `reserved` và `committed`. Hai khái niệm này rất dễ bị hiểu nhầm.

- **Reserved:** JVM đã đặt trước một vùng địa chỉ ảo cho mục đích sử dụng. Việc reserve địa chỉ không đồng nghĩa toàn bộ vùng đó đã được cấp backing memory vật lý.
- **Committed:** một phần vùng đã reserve được commit để JVM có thể sử dụng theo cơ chế memory management của runtime/OS.

Ví dụ minh họa:

```text
Java Heap (reserved=4096MB, committed=1024MB)
```

JVM đã reserve 4 GB không gian địa chỉ cho heap nhưng mới commit 1 GB. Điều đó không có nghĩa 4 GB đang nằm trong RAM, cũng không có nghĩa Java objects đang sử dụng đủ 1 GB. `committed` khác với heap `used`.

### 4.1. Reserved không phải RSS

Process có thể reserve vùng địa chỉ ảo lớn nhưng chỉ commit một phần. Vì vậy, không lấy tổng `reserved` của NMT để kết luận process đang chiếm đúng lượng RAM đó.

### 4.2. Committed cũng không bằng RSS tuyệt đối

Committed biểu thị memory đã commit theo JVM/OS abstraction. RSS là số trang hiện đang resident trong RAM theo cách hệ điều hành đo. Các con số có thể lệch vì page residency, lazy touching, shared pages, mapped files, guard pages, allocator behavior và các vùng ngoài phạm vi NMT.

### 4.3. Committed không phải used

Với Java heap:

- Reserved là vùng địa chỉ heap được dành trước.
- Committed là phần heap đã commit.
- Used là lượng heap đang được Java objects sử dụng theo báo cáo heap/GC.

NMT không thay thế `GC.heap_info`, GC logs hoặc heap metrics để biết heap used. Với metaspace hoặc code cache cũng cần hiểu các số liệu riêng của subsystem.

## 5. Đọc NMT summary

Sau khi bật `summary`, dùng `jcmd` để lấy báo cáo:

```bash
jcmd <pid> VM.native_memory summary
```

Có thể chọn đơn vị:

```bash
jcmd <pid> VM.native_memory summary scale=MB
```

Hoặc:

```bash
jcmd <pid> VM.native_memory summary scale=KB
```

Output cụ thể thay đổi theo JDK/vendor. Một báo cáo minh họa có thể có dạng:

```text
Native Memory Tracking:

Total: reserved=6200MB, committed=2400MB

-                 Java Heap (reserved=4096MB, committed=1024MB)
-                     Class (reserved=1100MB, committed=180MB)
-                    Thread (reserved=420MB, committed=42MB)
-                      Code (reserved=250MB, committed=120MB)
-                        GC (reserved=180MB, committed=130MB)
-                  Compiler (reserved=12MB, committed=12MB)
-                  Internal (reserved=90MB, committed=80MB)
```

Đây là số liệu giả lập để minh họa cách đọc, không phải baseline hay định mức của mọi JVM.

### 5.1. Total

`Total` tổng hợp các vùng NMT đang theo dõi. Nó không nhất thiết bằng RSS, container memory usage hoặc tổng memory của mọi native library trong process.

### 5.2. Java Heap

NMT có thể báo reserved/committed cho Java heap để đặt heap cạnh các native categories. Muốn biết heap used, hãy dùng GC/heap diagnostics tương ứng.

### 5.3. Class

Category Class thường liên quan class metadata, metaspace và compressed class space. Nếu category này tăng liên tục, hãy xem class loading/unloading, số class được nạp, class loader retention và metaspace metrics.

### 5.4. Thread

Category Thread bao gồm native memory liên quan threads, chẳng hạn stack reservation/commit và một số cấu trúc quản lý thread. Nếu thread count tăng, phần reserved có thể tăng đáng kể dù committed stacks chưa tăng cùng tỷ lệ.

### 5.5. Code

Category Code thường liên quan code cache chứa mã máy do JIT sinh ra và các cấu trúc liên quan. Theo dõi cùng code cache usage/compilation metrics nếu category này tăng.

### 5.6. GC

Category GC bao gồm các cấu trúc native phục vụ collector, ví dụ metadata, bitmaps, remembered sets hoặc cấu trúc theo region tùy collector. Kích thước có thể phụ thuộc heap size, collector và workload.

### 5.7. Compiler và Internal

Compiler liên quan hoạt động biên dịch/JIT; Internal là nhóm cấu trúc nội bộ VM không được phân loại vào category cụ thể hơn. Một số category có thể xuất hiện hoặc đổi tên tùy JDK.

### 5.8. Các category khác

Tùy phiên bản, báo cáo có thể có Symbol, Arena Chunk, Module, Synchronization, Safepoint, Serviceability, NMT hoặc các category khác. Không nên xem bảng category cố định trong một bài viết là danh sách đầy đủ cho mọi runtime; hãy đọc header và category thực tế của process.

## 6. Summary và detail khác nhau thế nào?

Summary trả lời câu hỏi **“nhóm nào đang chiếm memory?”**. Detail giúp trả lời câu hỏi **“allocation nào/call site nào góp phần tạo ra nhóm memory đó?”**.

| Tiêu chí | Summary | Detail |
|---|---|---|
| Độ chi tiết | Tổng hợp theo category. | Có allocation call sites/stack traces cho allocation được theo dõi. |
| Dùng để | Baseline, xu hướng, khoanh vùng category. | Điều tra nguồn tăng cụ thể. |
| Lượng dữ liệu | Thấp hơn. | Cao hơn. |
| Overhead | Thường thấp hơn detail. | Thường cao hơn; cần đánh giá trên workload. |
| Câu hỏi phù hợp | Thread, Class, Code hay GC tăng? | Call path nào tạo allocation trong category đó? |

### 6.1. Lấy detail report

```bash
jcmd <pid> VM.native_memory detail
```

Chọn đơn vị:

```bash
jcmd <pid> VM.native_memory detail scale=KB
```

Detail có thể liệt kê virtual memory map, allocation sites, call stacks và các số liệu theo nhóm. Output có thể dài; lưu file và lọc theo category/call site khi cần.

### 6.2. Detail không phải native heap profiler hoàn chỉnh

Detail chỉ có ý nghĩa với allocation nằm trong phạm vi NMT theo dõi. Nếu JNI library tự gọi allocator ngoài HotSpot, call site đó có thể không xuất hiện. Không thấy call site trong NMT không chứng minh không có native allocation ở nơi khác.

## 7. Tạo baseline

Baseline là snapshot NMT dùng làm mốc so sánh. Muốn hiểu memory growth, cần chọn mốc có ý nghĩa và so sánh với snapshot sau đó trong cùng một JVM process.

Tạo baseline:

```bash
jcmd <pid> VM.native_memory baseline
```

Sau khi chạy workload một khoảng thời gian, lấy diff:

```bash
jcmd <pid> VM.native_memory summary.diff scale=MB
```

Nếu NMT ở detail mode, có thể lấy:

```bash
jcmd <pid> VM.native_memory detail.diff scale=KB
```

### 7.1. Baseline nên được tạo khi nào?

Một quy trình hữu ích:

1. Khởi động JVM với NMT.
2. Chờ class loading, JIT warm-up và startup allocations ổn định ở mức phù hợp.
3. Đưa ứng dụng về trạng thái workload đại diện hoặc idle baseline.
4. Ghi lại metrics ứng dụng và OS tại cùng thời điểm.
5. Gọi `VM.native_memory baseline`.
6. Chạy workload hoặc chờ khoảng thời gian cần điều tra.
7. Gọi `summary.diff` để xem thay đổi.

Nếu tạo baseline ngay sau khi JVM vừa khởi động rồi so sánh sau warm-up, diff có thể chủ yếu phản ánh class loading, JIT compilation, thread creation và initialization bình thường. Điều đó không tự động là leak.

### 7.2. Baseline thuộc về một process

Baseline được lưu trong JVM đang chạy. Không dùng baseline từ PID này để diễn giải diff của PID khác. Khi process restart, baseline cũ không còn là mốc hợp lệ cho process mới.

### 7.3. Có thể tạo baseline mới

Gọi `baseline` lần nữa sẽ đặt lại mốc so sánh cho các diff tiếp theo theo semantics của command. Ghi lại thời gian và lý do mỗi lần reset để tránh so sánh nhầm cửa sổ.

## 8. Đọc phần chênh lệch (diff)

Diff cho biết số liệu thay đổi so với baseline, không phải tổng memory hiện tại.

Ví dụ minh họa:

```text
Native Memory Tracking:

Total: reserved=+180MB, committed=+96MB

-                 Java Heap (reserved=+0MB, committed=+64MB)
-                     Class (reserved=+24MB, committed=+18MB)
-                    Thread (reserved=+80MB, committed=+8MB)
-                      Code (reserved=+12MB, committed=+10MB)
-                        GC (reserved=+16MB, committed=+12MB)
```

Đây là ví dụ giả lập. Có thể đọc:

- Tổng reserved tăng 180 MB so với baseline.
- Tổng committed tăng 96 MB.
- Thread reserved tăng nhiều hơn Thread committed; có thể số stack reservations/thread structures tăng nhưng phần committed chưa tăng cùng tỷ lệ.
- Class và Code tăng có thể liên quan class loading và JIT warm-up.
- GC tăng có thể liên quan heap/collector structures hoặc workload; cần xem collector và thời điểm.

Không kết luận ngay Thread category tăng là thread leak. Cần kiểm tra số platform threads, virtual threads, stack configuration và OS thread count. NMT Thread category không phải bộ đếm chính xác số Java threads.

### 8.1. Giá trị dương và âm

- **Dương:** reserved/committed tăng so với baseline.
- **Âm:** reserved/committed giảm so với baseline.
- **Gần 0:** không có thay đổi đáng kể ở metric đó trong cửa sổ đo, hoặc thay đổi nhỏ hơn độ phân giải/rounding.

Một category có thể committed tăng trong khi reserved gần như không đổi vì JVM đang commit thêm từ vùng đã reserve. Ngược lại, reserved tăng nhưng committed ít thay đổi khi JVM đặt trước thêm address space.

### 8.2. Diff không chứng minh leak

Memory growth trong một cửa sổ có thể là:

- Warm-up hoặc JIT compilation.
- Tăng thread count hợp lệ theo tải.
- Class loading hợp lệ.
- Cache hoặc pool tăng đến capacity dự kiến.
- Native buffer allocation theo workload.
- Leak thật hoặc resource lifecycle không được giải phóng.

Để nghi ngờ leak, cần nhiều baseline/diff theo thời gian, workload tương đương và bằng chứng memory không giảm sau khi tải kết thúc hoặc resource được đóng.

## 9. Dùng detail.diff để tìm allocation call site

Khi `summary.diff` chỉ ra một category tăng đáng kể, detail mode có thể giúp khoanh vùng call sites.

Quy trình:

1. Khởi động process với `-XX:NativeMemoryTracking=detail`.
2. Chờ warm-up và tạo baseline.
3. Chạy đúng workload đang gây tăng memory.
4. Lấy `detail.diff`.
5. Tìm các allocation sites có committed/reserved tăng nhiều.
6. Đối chiếu stack trace với subsystem hoặc component tương ứng.
7. Lặp lại với workload đã giảm hoặc sau khi đóng resource để kiểm tra giả thuyết.

Ví dụ:

```bash
jcmd <pid> VM.native_memory baseline
# Chạy workload điều tra trong một khoảng thời gian.
jcmd <pid> VM.native_memory detail.diff scale=KB
```

### 9.1. Đọc call stack

Detail report có thể chứa allocation call stack hoặc vị trí trong HotSpot code. Đây thường là call site của VM/native allocation chứ không phải stack Java application đầy đủ. Đừng mong mọi allocation native đều ánh xạ trực tiếp đến một method Java.

Hãy nhận diện subsystem như thread creation, class metadata, compiler, GC, code cache hoặc internal arena. Sau đó dùng công cụ chuyên biệt của subsystem để xác minh.

### 9.2. Vì sao summary và detail có thể không giải thích cùng một thứ?

Summary và detail là hai mức quan sát khác nhau trên các allocation được instrument. Một số con số có thể được tổng hợp hoặc phân nhóm khác nhau; call site không nhất thiết xuất hiện cho mọi byte được OS báo cáo. So sánh category và trend trước, sau đó dùng detail như bằng chứng bổ sung.

## 10. Những category thường cần điều tra

### 10.1. Thread tăng

NMT `Thread` reserved tăng có thể xuất hiện khi platform threads được tạo thêm. Mỗi platform thread thường cần native stack reservation và cấu trúc runtime. Số committed có thể khác số reserved vì stack pages được commit theo nhu cầu/OS behavior.

Kiểm tra:

- `jcmd <pid> Thread.print -l` hoặc thread dump phù hợp JDK.
- OS thread count (`ps -L`, `top -H`, Process Explorer hoặc công cụ tương đương).
- Thread creation rate và thread pool sizing.
- `-Xss` và stack usage/commit behavior.
- Virtual threads có được phân biệt với platform threads trong công cụ đang dùng không.

Không nhân số virtual threads với `-Xss` như thể mỗi virtual thread có native stack riêng. Virtual-thread stacks được quản lý khác platform thread stacks.

### 10.2. Class/Metaspace tăng

Class category tăng có thể do class loading, dynamic proxies, generated classes, scripting engines hoặc class loaders không được giải phóng.

Kiểm tra:

- Class loading/unloading metrics.
- Metaspace used/committed/capacity.
- Class loader statistics.
- Redeploy cycles và plugin lifecycle.
- JFR class loading events nếu runtime hỗ trợ.

Nếu class loader còn reachable từ static registry, thread context class loader, ThreadLocal hoặc listener, class metadata có thể không được thu hồi.

### 10.3. Code tăng

Code category tăng có thể liên quan JIT compilation và code cache. Trong warm-up, đây có thể là tăng trưởng bình thường. Nếu code cache đầy hoặc gần ngưỡng, kiểm tra code cache usage, compilation logs và compiler activity.

### 10.4. GC tăng

GC category có thể phản ánh native structures của collector, remembered sets, bitmaps, marking queues hoặc region metadata. Các cấu trúc này phụ thuộc collector, heap geometry và workload.

Đối chiếu:

- GC logs và collector configuration.
- Heap size, region size và occupancy.
- Concurrent marking/mixed collection activity.
- JFR GC events.

### 10.5. Internal/Arena tăng

Internal hoặc Arena Chunk tăng có thể phản ánh các vùng cấp phát nội bộ của VM. Cần xem detail call sites, JDK build và thời điểm để phân biệt startup/warm-up với growth không ổn định.

## 11. NMT và direct/mapped buffers

NIO direct buffers có thể sử dụng native memory thay vì lưu payload trực tiếp trong Java heap. Mapped buffers ánh xạ file vào không gian địa chỉ process. Chúng có Java wrapper objects trên heap và phần backing memory ngoài heap.

NMT coverage cho từng đường allocation phụ thuộc implementation và đường cấp phát. Không giả định mọi direct buffer hoặc memory mapping sẽ được phản ánh đầy đủ trong một category duy nhất. Dùng thêm `BufferPoolMXBean` để xem các buffer pools mà JVM công bố.

Ví dụ lấy buffer pool metrics:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public class BufferPoolReport {
    public static void main(String[] args) {
        for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.printf(
                    "%s: count=%d, used=%d bytes, capacity=%d bytes%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getMemoryUsed(),
                    pool.getTotalCapacity());
        }
    }
}
```

Các pool thường có tên như `direct` hoặc `mapped`, nhưng danh sách và semantics phụ thuộc JVM. `getMemoryUsed()` và `getTotalCapacity()` là các số liệu của buffer pool; chúng không phải RSS process.

### 11.1. Direct buffer lifecycle

Direct buffers có thể được thu hồi thông qua lifecycle của wrapper/cleaner và cơ chế runtime. Nếu ứng dụng tạo buffer nhanh hơn tốc độ giải phóng, native memory pressure có thể xảy ra dù heap wrapper objects nhỏ. Nên tái sử dụng buffer theo thiết kế có giới hạn hoặc đóng/giải phóng theo API phù hợp; không dựa vào `System.gc()` như cơ chế quản lý lifecycle.

### 11.2. Mapped files

Memory-mapped files có thể làm process virtual size lớn và resident pages tăng khi truy cập. NMT, BufferPoolMXBean và OS metrics có thể báo các khía cạnh khác nhau. Hãy kiểm tra unmap/close lifecycle, số file mapping, kích thước file và page residency.

## 12. NMT, JNI và native libraries

JNI code có thể cấp phát native memory bằng `malloc`, allocator riêng hoặc API hệ điều hành. Những allocations nằm ngoài đường theo dõi của HotSpot có thể không được NMT ghi nhận.

Ví dụ native code:

```c
#include <jni.h>
#include <stdlib.h>
#include <stdint.h>

JNIEXPORT jlong JNICALL
Java_NativeStore_allocate(JNIEnv *env, jclass type, jlong size) {
    void *memory = malloc((size_t) size);
    if (memory == NULL) {
        return 0;
    }
    return (jlong) (intptr_t) memory;
}

JNIEXPORT void JNICALL
Java_NativeStore_release(JNIEnv *env, jclass type, jlong address) {
    free((void *) (intptr_t) address);
}
```

Đây là ví dụ minh họa quản lý con trỏ native; code production cần kiểm tra size, xử lý overflow, kiểm soát ownership và không để Java truyền địa chỉ sai. Nếu `malloc/free` được thực hiện trực tiếp bởi thư viện, NMT có thể không phản ánh allocation đó.

Để điều tra native library:

- Kiểm tra API có cặp allocate/release rõ ràng không.
- Kiểm tra mọi error path có gọi release không.
- Theo dõi số handle/native objects đang sống.
- Dùng allocator profiler hoặc native memory profiler phù hợp OS.
- Dùng ASan/Valgrind hoặc công cụ tương ứng trong môi trường thử nghiệm khi phù hợp.
- Đối chiếu RSS và cgroup memory với NMT để nhận ra phần memory ngoài coverage.

## 13. So sánh NMT với RSS và container memory

NMT và OS metrics đo các khía cạnh khác nhau.

| Metric | Đo điều gì | Giới hạn diễn giải |
|---|---|---|
| NMT reserved | Vùng địa chỉ ảo được JVM reserve trong phạm vi theo dõi. | Không phải RAM resident. |
| NMT committed | Memory JVM commit cho sử dụng. | Không nhất thiết bằng RSS. |
| RSS | Các trang process đang resident trong RAM theo OS. | Có thể gồm shared/mapped pages; không phân loại theo JVM category. |
| Virtual size/VSS | Không gian địa chỉ ảo process. | Có thể lớn hơn RAM rất nhiều. |
| cgroup memory usage | Memory được tính vào container theo phiên bản/config cgroup. | Có thể gồm page cache, kernel memory và các process khác trong cgroup. |
| Heap used | Java heap đang dùng cho object theo JVM metrics. | Không bao gồm toàn bộ native memory. |

### 13.1. Ví dụ diễn giải chênh lệch

Giả sử sau một giờ:

- NMT committed tăng 200 MB.
- RSS tăng 700 MB.
- Java heap used sau GC ổn định.

Không thể kết luận 500 MB chênh lệch còn lại là leak. Có thể có native library allocations ngoài NMT, mapped file pages resident, direct buffers, allocator fragmentation, shared libraries hoặc page cache tùy metric. Cần dùng OS-level maps/profilers và buffer pool metrics để tách nguyên nhân.

Ngược lại, NMT committed tăng nhưng RSS ít đổi có thể do pages chưa được chạm hoặc residency thay đổi. Hãy phân tích xu hướng nhiều điểm và hiểu semantics của từng metric.

## 14. Quy trình thực tế: summary → baseline → diff → detail

Một quy trình điều tra có kiểm soát:

1. **Xác nhận process:** PID, JDK vendor/version, startup command và container limits.
2. **Kiểm tra NMT:** xác nhận đang bật `summary` hay `detail`.
3. **Lấy summary ban đầu:** ghi reserved/committed theo category.
4. **Ổn định workload:** chờ startup/JIT warm-up hoặc chọn trạng thái baseline có chủ đích.
5. **Tạo baseline:** gọi `VM.native_memory baseline`.
6. **Chạy workload đại diện:** ghi lại request rate, thread count, heap, RSS và thời gian.
7. **Lấy summary.diff:** tìm category có committed/reserved tăng.
8. **Lặp lại theo thời gian:** xác định growth có tiếp tục, ổn định hay giảm sau khi tải kết thúc.
9. **Dùng detail nếu cần:** nếu category vẫn tăng mà chưa rõ nguồn, khởi động process thử nghiệm với detail và lấy `detail.diff`.
10. **Đối chiếu subsystem:** Thread, Class, Code, GC, direct buffer hoặc native library.
11. **Xác minh bằng công cụ phù hợp:** JFR, BufferPoolMXBean, thread dump, class loader stats, OS maps/profiler.
12. **Thử sửa có kiểm soát:** giới hạn resource, đóng lifecycle, sửa leak hoặc điều chỉnh cấu hình.
13. **Đo lại:** cùng workload, cùng cửa sổ, cùng loại baseline để so sánh.

## 15. Các lệnh NMT thường dùng

Các lệnh sau cần `jcmd` tương thích với JVM mục tiêu và quyền attach phù hợp.

### 15.1. Summary hiện tại

```bash
jcmd <pid> VM.native_memory summary scale=MB
```

### 15.2. Detail hiện tại

```bash
jcmd <pid> VM.native_memory detail scale=KB
```

### 15.3. Tạo baseline

```bash
jcmd <pid> VM.native_memory baseline
```

### 15.4. Summary diff

```bash
jcmd <pid> VM.native_memory summary.diff scale=MB
```

### 15.5. Detail diff

```bash
jcmd <pid> VM.native_memory detail.diff scale=KB
```

### 15.6. Xác nhận cú pháp trên runtime

```bash
jcmd <pid> help VM.native_memory
```

Các command và option có thể thay đổi theo JDK/vendor. Không copy nguyên cú pháp sang mọi runtime mà không xác nhận. Khi lưu báo cáo, ghi lại PID, thời điểm, JDK version, NMT mode, scale và baseline window.

## 16. Ví dụ một chuỗi baseline và diff

Giả sử JVM đã khởi động với:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Sau startup và warm-up, lấy summary:

```bash
jcmd 12345 VM.native_memory summary scale=MB
```

Tạo baseline:

```bash
jcmd 12345 VM.native_memory baseline
```

Chạy tải trong 30 phút rồi lấy diff:

```bash
jcmd 12345 VM.native_memory summary.diff scale=MB
```

Giả sử category Thread committed tăng 40 MB và reserved tăng 300 MB. Các giả thuyết:

- Số platform threads tăng.
- Stack reservations tăng nhưng phần stack pages committed tăng ít hơn.
- Thread pool hoặc task executor tạo thêm workers.
- Một số thread không kết thúc sau khi workload hoàn tất.

Các bước xác minh:

1. So sánh OS thread count trước/sau.
2. Chụp thread dump và nhóm theo thread name/stack.
3. Kiểm tra pool size, thread creation rate và shutdown behavior.
4. So sánh sau khi workload kết thúc hoặc executor đóng.
5. Nếu thread count không giảm theo thiết kế, điều tra thread lifecycle.

Nếu category Class tăng, xem class loading/unloading và class loader lifecycle. Nếu Code tăng trong warm-up rồi ổn định, có thể là JIT bình thường. Nếu GC tăng cùng heap/region changes, đối chiếu GC logs trước khi kết luận.

## 17. NMT trong vận hành production

### 17.1. Chọn summary hay detail?

- Bật `summary` khi cần xu hướng category trong thời gian dài hoặc baseline vận hành.
- Dùng `detail` trong môi trường staging/canary hoặc cửa sổ điều tra có mục tiêu khi summary đã khoanh vùng category.
- Đo overhead trước khi bật detail trên workload nhạy latency.
- Không bật NMT sau khi sự cố xảy ra rồi kỳ vọng lấy lại lịch sử trước đó.

### 17.2. Lưu baseline cùng metadata

Khi lưu một báo cáo, kèm:

- PID/process instance và container/pod id.
- JDK vendor/version/build.
- NMT mode và JVM flags.
- Collector và heap settings.
- Thời điểm baseline và thời điểm diff.
- Workload rate, request mix và số thread.
- RSS, cgroup memory, heap used/committed và direct buffer metrics.

Nếu thiếu context, hai diff ở hai thời điểm có thể không so sánh được.

### 17.3. Bảo vệ quyền truy cập

NMT detail có thể chứa call paths và thông tin nội bộ của process. Chỉ cấp quyền attach/đọc cho người vận hành phù hợp; quản lý nơi lưu báo cáo và retention theo chính sách môi trường.

## 18. Các giới hạn và lỗi diễn giải thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| NMT theo dõi mọi native byte trong process. | NMT theo dõi allocation trong phạm vi HotSpot instrument; native libraries/JNI allocator riêng có thể nằm ngoài coverage. |
| `reserved` là RAM đang dùng. | Reserved là vùng địa chỉ ảo được dành trước, không phải RSS. |
| `committed` bằng heap used. | Committed là memory đã commit; heap used là metric khác. |
| NMT committed phải bằng RSS. | OS residency, mappings, shared pages, allocator và phần ngoài NMT làm hai số khác nhau. |
| `summary.diff` hiển thị tổng hiện tại. | Diff là thay đổi so với baseline của cùng process. |
| Diff dương chứng minh leak. | Warm-up, workload growth, cache hoặc thread creation cũng làm tăng memory hợp lệ. |
| Diff âm là lỗi. | Có thể memory được release/uncommit hoặc vùng được giải phóng sau workload. |
| Summary cho biết chính xác method gây allocation. | Summary chỉ tổng hợp category; detail mới có call-site information trong phạm vi được theo dõi. |
| Detail có mọi native stack từ JNI. | JNI/native allocations dùng allocator ngoài HotSpot có thể không được ghi. |
| Có thể bật NMT cho process cũ bằng `jcmd`. | NMT cần được bật từ JVM startup để theo dõi allocation; không lấy lại lịch sử đã bỏ lỡ. |
| Thread category tăng nghĩa chắc chắn thread leak. | Cần đối chiếu OS thread count, thread dump và lifecycle. |
| Code category tăng luôn là leak. | JIT warm-up và code cache growth có thể là hành vi bình thường rồi ổn định. |
| NMT thay thế heap dump/JFR/OS profiler. | Mỗi công cụ đo một khía cạnh khác nhau; cần ghép bằng chứng. |

## 19. Bài thực hành: đo native memory growth bằng NMT

Mục tiêu là bật NMT summary, tạo baseline sau warm-up, chạy workload và đọc phần chênh lệch. Thực hiện trên môi trường thử nghiệm; không dùng `detail` nếu chưa đánh giá overhead.

### 19.1. Khởi động JVM với NMT summary

```bash
java -XX:NativeMemoryTracking=summary -Xms256m -Xmx256m -jar app.jar
```

Lấy PID và xác nhận runtime:

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
```

### 19.2. Lấy summary trước baseline

```bash
jcmd <pid> VM.native_memory summary scale=MB
```

Lưu output cùng timestamp và workload metrics.

### 19.3. Tạo baseline sau warm-up

```bash
jcmd <pid> VM.native_memory baseline
```

Ghi lại thời điểm baseline, số request đang xử lý, số platform threads, heap used, RSS và direct buffer usage.

### 19.4. Chạy workload

Tạo tải đại diện trong một cửa sổ cố định. Ví dụ, nếu ứng dụng mở nhiều platform threads hoặc direct buffers, tăng tải theo từng bước và ghi lại số lượng tài nguyên. Không chạy tải không giới hạn hoặc làm cạn tài nguyên host.

### 19.5. Lấy summary diff

```bash
jcmd <pid> VM.native_memory summary.diff scale=MB
```

Ghi category có reserved/committed tăng lớn nhất. Nếu Thread tăng, đối chiếu thread count. Nếu Class tăng, kiểm tra class loading. Nếu Code tăng, kiểm tra JIT warm-up. Nếu category không giải thích RSS growth, kiểm tra native allocations ngoài NMT và OS memory maps.

### 19.6. Thử detail trong lần chạy riêng

Khởi động một process thử nghiệm mới với:

```bash
java -XX:NativeMemoryTracking=detail -jar app.jar
```

Sau warm-up, tạo baseline và lấy:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory detail.diff scale=KB
```

Tìm call sites liên quan category tăng. Không so sánh trực tiếp overhead hoặc con số tuyệt đối giữa summary process và detail process nếu workload, JDK flags và thời điểm không tương đương.

### 19.7. Bảng ghi kết quả

| Chỉ số | Trước baseline | Sau workload | Diff/ghi chú |
|---|---:|---:|---|
| NMT total reserved | Ghi từ summary | Ghi từ summary | So sánh với baseline |
| NMT total committed | Ghi từ summary | Ghi từ summary | So sánh với baseline |
| Thread reserved/committed | Ghi từ category | Ghi từ category | Đối chiếu OS thread count |
| Class reserved/committed | Ghi từ category | Ghi từ category | Đối chiếu metaspace/class loaders |
| Code reserved/committed | Ghi từ category | Ghi từ category | Đối chiếu JIT/code cache |
| GC reserved/committed | Ghi từ category | Ghi từ category | Đối chiếu GC logs |
| RSS/cgroup memory | Ghi từ OS | Ghi từ OS | Không kỳ vọng bằng NMT committed |
| Direct buffer usage | Ghi từ MXBean | Ghi từ MXBean | Đối chiếu buffer lifecycle |

## 20. Checklist điều tra native memory growth

1. NMT có được bật từ startup không và đang ở `summary` hay `detail`?
2. PID, JDK version/vendor và container instance có đúng không?
3. Baseline được tạo sau startup/warm-up hay ở thời điểm có chủ đích?
4. Workload giữa baseline và diff có tương đương/được ghi lại không?
5. Category nào tăng reserved và category nào tăng committed?
6. Đã phân biệt reserved, committed, heap used và RSS chưa?
7. Thread category có tăng cùng OS thread count không?
8. Class category có tăng cùng class loading/metaspace không?
9. Code category có tăng trong JIT warm-up rồi ổn định không?
10. Direct/mapped buffers có được đo bằng BufferPoolMXBean không?
11. JNI/native libraries có allocator riêng ngoài NMT không?
12. Detail call sites có hỗ trợ giả thuyết không?
13. OS maps/profiler có chỉ ra phần RSS nằm ngoài NMT không?
14. Sau khi workload dừng hoặc resource đóng, memory có giảm/ổn định không?
15. Đã đo lại sau thay đổi với cùng điều kiện chưa?

## 21. Tự kiểm tra

**Tình huống 1:** NMT báo Java Heap `reserved=4GB`, `committed=1GB`. Có thể nói process đang dùng 4 GB RAM không?

**Gợi ý:** Không. Reserved là vùng địa chỉ ảo; committed là phần heap đã commit. RSS và heap used là các metric khác.

**Tình huống 2:** `summary.diff` cho thấy Thread reserved tăng 250 MB nhưng committed chỉ tăng 20 MB. Nên kiểm tra gì?

**Gợi ý:** Số platform threads, stack reservation, `-Xss`, OS thread count và thread lifecycle. Không kết luận thread leak chỉ từ một category.

**Tình huống 3:** NMT không tăng nhưng RSS tăng 600 MB. Có thể kết luận không có native memory growth?

**Gợi ý:** Không. Native libraries/JNI allocator, mapped pages, shared memory hoặc phần ngoài NMT có thể làm RSS tăng.

**Tình huống 4:** Vì sao cần tạo baseline sau JIT warm-up?

**Gợi ý:** Nếu baseline quá sớm, diff có thể chủ yếu phản ánh class loading, compiler và startup initialization bình thường.

**Tình huống 5:** Summary cho thấy Class committed tăng. Bước tiếp theo là gì?

**Gợi ý:** Kiểm tra metaspace, số class loaded/unloaded, class loader lifecycle và dùng detail/công cụ class loading nếu cần.

**Tình huống 6:** NMT detail không hiển thị call stack của một JNI library đang dùng `malloc`. Điều đó chứng minh library không cấp phát memory?

**Gợi ý:** Không. Allocation có thể nằm ngoài đường instrument của HotSpot; dùng native allocator profiler/OS tools.

**Tình huống 7:** `summary.diff` cho thấy Code committed tăng trong 10 phút đầu rồi ổn định. Có thể là gì?

**Gợi ý:** JIT warm-up/code cache growth bình thường; kiểm tra compilation activity và code cache metrics.

**Tình huống 8:** Khi nào nên dùng detail thay summary?

**Gợi ý:** Khi summary đã xác định category tăng nhưng cần call-site evidence để tìm nguồn; hãy đánh giá overhead và ưu tiên cửa sổ điều tra có mục tiêu.

## Kết luận

NMT giúp quan sát native memory mà HotSpot theo dõi theo category, với hai mức summary và detail. Summary cho biết nhóm nào reserve/commit memory; detail bổ sung allocation call sites để khoanh vùng nguồn. Baseline tạo mốc trong cùng process, còn `summary.diff` và `detail.diff` cho biết phần tăng/giảm so với mốc đó. Khi đọc báo cáo, phải phân biệt reserved, committed, heap used và RSS; diff dương chưa đủ chứng minh leak. NMT cũng không bao phủ mọi allocation của JNI/native libraries, vì vậy hãy đối chiếu thread dump, class/metaspace metrics, BufferPoolMXBean, JFR, GC logs và OS/container memory. Quy trình hiệu quả là bật NMT từ startup, chọn baseline sau warm-up, chạy workload có kiểm soát, khoanh vùng category qua summary.diff rồi chỉ dùng detail khi cần tìm call site cụ thể.
