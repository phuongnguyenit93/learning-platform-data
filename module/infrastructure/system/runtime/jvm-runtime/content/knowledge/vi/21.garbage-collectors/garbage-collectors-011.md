# Nhận diện CMS và tùy chọn lịch sử trong tài liệu cũ

Khi đọc tài liệu vận hành Java cũ, bạn có thể gặp các tên như CMS, Concurrent Mark Sweep, ParNew, CMSInitiatingOccupancyFraction hoặc UseConcMarkSweepGC. Đây là các thuật ngữ gắn với một thế hệ Garbage Collector của HotSpot, từng được dùng để giảm thời gian dừng ứng dụng ở old generation. Chúng vẫn xuất hiện trong runbook, script khởi động, dashboard và log của hệ thống lâu năm, dù CMS đã bị deprecated rồi bị loại khỏi các bản JDK hiện đại.

CMS là viết tắt của **Concurrent Mark Sweep**. Đây là collector cho old generation, làm phần lớn công việc đánh dấu và quét đồng thời với application thread. Trong cấu hình generational lịch sử thường gặp, ParNew đảm nhiệm young generation còn CMS xử lý old generation. CMS giảm một số khoảng dừng dài so với collector stop-the-world kiểu cũ, nhưng vẫn có các pha dừng, tiêu tốn CPU chạy song song, có thể gặp concurrent mode failure và dễ bị phân mảnh vì chu kỳ sweep thông thường không compact toàn bộ old generation.

Bài học này giúp bạn nhận diện đúng ý nghĩa của CMS và các tùy chọn cũ khi đọc tài liệu lịch sử. Mục tiêu là hiểu hệ thống đã được cấu hình và vận hành như thế nào, biết flag nào chỉ có ý nghĩa với JDK cũ, và tránh sao chép nguyên cấu hình đó sang một runtime mới.

Bài học thuộc chương **Các bộ thu gom** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Nhận diện CMS và hiểu vai trò của nó trong old generation.
- Giải thích quan hệ lịch sử giữa CMS và ParNew.
- Mô tả các pha chính của chu kỳ Concurrent Mark Sweep.
- Phân biệt pause stop-the-world với các pha concurrent.
- Giải thích floating garbage, fragmentation, promotion failure và concurrent mode failure.
- Đọc ý nghĩa các flag CMS thường gặp trong tài liệu cũ.
- Nhận diện khác biệt giữa JDK 8, JDK 9 và JDK 14 đối với CMS.
- Hiểu vì sao flag cũ có thể cảnh báo hoặc không còn được JVM nhận diện.
- Đọc GC log cũ để xác định CMS cycle, Full GC và nguyên nhân pause.
- Lập kế hoạch kiểm tra cấu hình lịch sử và chuyển đổi sang collector còn được hỗ trợ.

## 1. CMS là gì?

CMS là một garbage collector của HotSpot có tên đầy đủ **Concurrent Mark Sweep**. Nó được thiết kế để giảm thời gian dừng ứng dụng khi thu gom old generation bằng cách thực hiện phần lớn công việc đánh dấu và quét đồng thời với application thread.

CMS thường được mô tả là collector ưu tiên thời gian phản hồi (low-pause) hơn việc tối đa hóa throughput. Đây là mục tiêu thiết kế tương đối so với các collector cùng thời; CMS không bảo đảm pause luôn ngắn hoặc không có stop-the-world pause.

### Vai trò của CMS trong heap generational

Trong cấu hình HotSpot generational phổ biến của thời kỳ CMS:

- Young generation được thu gom bằng ParNew.
- Old generation được thu gom bằng CMS.
- Object sống sót qua các young collection có thể được promote lên old generation.
- CMS chạy chu kỳ concurrent khi cần thu hồi old generation.

~~~text
Java Heap
+------------------------------------+
| Young Generation                   |
| Eden | Survivor 0 | Survivor 1     |
|          ParNew                    |
+------------------------------------+
| Old Generation                     |
|          CMS                       |
+------------------------------------+
~~~

Đây là sơ đồ khái niệm của cấu hình lịch sử. Chi tiết phân vùng heap, cách promote object và cách phối hợp collector phụ thuộc phiên bản HotSpot cùng các flags.

### Vì sao CMS từng được dùng?

Các ứng dụng server có heap lớn và yêu cầu latency thấp thường muốn tránh một Full GC kéo dài. CMS cố gắng thực hiện marking và sweeping trong lúc ứng dụng vẫn chạy, nhờ vậy giảm một số pause dài so với collector thu gom old generation theo kiểu stop-the-world.

Đổi lại, CMS cần CPU và bộ nhớ dự phòng để chạy concurrent; nó cũng không compact old generation trong chu kỳ sweep thông thường. Những trade-off này khiến CMS không phù hợp với mọi workload.

## 2. CMS và ParNew: hai phần của cấu hình lịch sử

ParNew là một young-generation collector dựa trên cách thu gom kiểu copying/parallel cho các vùng trẻ. Trong cấu hình CMS generational thường gặp, ParNew thu gom young generation còn CMS thu gom old generation.

### Vì sao cần ParNew?

Young collection thường cần dừng application thread trong một khoảng ngắn để xác định object còn sống trong Eden/Survivor và di chuyển chúng. ParNew dùng nhiều GC worker để thực hiện phần việc này song song.

CMS xử lý old generation bằng các pha mark và sweep phần lớn concurrent. Hai collector phục vụ hai vùng khác nhau trong cấu hình heap generational.

### Cách đọc một dòng cấu hình cũ

~~~bash
-XX:+UseConcMarkSweepGC
-XX:+UseParNewGC
~~~

Trong một tài liệu JDK 8 hoặc môi trường HotSpot cũ, đây thường là dấu hiệu hệ thống chọn CMS cho old generation và ParNew cho young generation.

Không nên suy ra rằng hai flag này còn hợp lệ trên JDK mới. CMS và các tùy chọn gắn với nó đã bị deprecated rồi bị loại bỏ; trên JDK hiện đại, JVM có thể báo lỗi không nhận diện tùy chọn.

### Không nhầm CMS với G1

CMS và G1 đều hướng tới giảm pause so với các collector stop-the-world truyền thống, nhưng thiết kế khác nhau:

- CMS là collector generational kiểu cũ, xử lý old generation bằng concurrent mark-sweep và thường phối hợp ParNew.
- G1 chia heap thành các region và lựa chọn collection set theo chính sách của collector.
- G1 có cơ chế evacuation/compaction trong quá trình thu gom region; CMS có vấn đề fragmentation do sweep không compact thường xuyên.

Không dùng flag CMS để cấu hình G1; cũng không diễn giải log G1 bằng tên phase CMS.

## 3. Chu kỳ Concurrent Mark Sweep

Một chu kỳ CMS cổ điển thường có các pha chính:

1. Initial mark.
2. Concurrent mark.
3. Concurrent preclean.
4. Remark.
5. Concurrent sweep.
6. Concurrent reset.

Tên gọi và chi tiết log có thể khác theo phiên bản JDK và cấu hình. Một số pha có thể được bỏ qua, lặp lại hoặc được thể hiện khác trong log.

~~~text
Application running
       |
       v
Initial Mark (STW)
       |
       v
Concurrent Mark
       |
       v
Concurrent Preclean
       |
       v
Remark (STW)
       |
       v
Concurrent Sweep
       |
       v
Concurrent Reset
       |
       v
Application continues; next cycle when needed
~~~

STW là viết tắt của stop-the-world: application thread bị tạm dừng để JVM thực hiện pha cần trạng thái nhất quán. Concurrent nghĩa là GC thread làm việc trong lúc application thread tiếp tục chạy.

### Initial mark

Initial mark xác định các root và đánh dấu những object trực tiếp reachable từ root ở thời điểm bắt đầu pha. Pha này thường là stop-the-world nhưng được thiết kế ngắn hơn việc đánh dấu toàn bộ old generation.

### Concurrent mark

GC thread lần theo object graph từ các object đã đánh dấu. Application thread vẫn chạy, vì vậy reference graph có thể thay đổi trong khi marking diễn ra.

CMS dùng cơ chế ghi nhận thay đổi reference (write barrier/card marking) để hỗ trợ xử lý những thay đổi phát sinh trong lúc concurrent mark. Chi tiết triển khai phụ thuộc HotSpot version.

### Concurrent preclean

Pha preclean xử lý thêm một phần thay đổi reference xảy ra trong concurrent mark, nhằm giảm lượng công việc phải hoàn tất ở remark. Pha này chạy concurrent trong cấu hình CMS điển hình.

### Remark

Remark hoàn tất việc đánh dấu sau khi ứng dụng đã tiếp tục thay đổi object graph trong concurrent phases. Đây thường là một pha stop-the-world quan trọng; nó phải bảo đảm các object còn sống không bị bỏ sót.

Một số tùy chọn lịch sử cho phép thực hiện remark song song bằng nhiều GC thread để giảm thời gian pause trên máy nhiều CPU.

### Concurrent sweep

Collector quét các vùng old generation để thu hồi object không còn sống. Phần lớn sweep chạy concurrent với ứng dụng.

CMS sweep thông thường không compact toàn bộ old generation. Các khoảng trống được tạo ra khi thu hồi object có thể nằm rải rác trong heap.

### Concurrent reset

Sau khi sweep hoàn tất, CMS đặt lại trạng thái nội bộ để chuẩn bị cho chu kỳ kế tiếp.

## 4. Stop-the-world và concurrent không có nghĩa giống nhau

Tên Concurrent Mark Sweep dễ khiến người đọc nghĩ toàn bộ chu kỳ không dừng ứng dụng. Thực tế, CMS có các pha stop-the-world và các pha concurrent.

| Pha | Tính chất thường gặp | Mục đích |
|---|---|---|
| Initial mark | STW | Đánh dấu root và object trực tiếp liên quan |
| Concurrent mark | Concurrent | Duyệt object graph |
| Concurrent preclean | Concurrent | Xử lý một phần thay đổi reference |
| Remark | STW | Hoàn tất marking chính xác |
| Concurrent sweep | Concurrent | Thu hồi vùng object không sống |
| Concurrent reset | Concurrent | Chuẩn bị trạng thái cho chu kỳ tiếp theo |

Thời gian pause thực tế còn phụ thuộc heap size, object graph, số reference mutation, số GC thread, CPU contention và workload.

### Vì sao remark có thể dài?

Nếu ứng dụng thay đổi reference nhanh, lượng dirty card hoặc công việc cần xử lý ở remark có thể tăng. Heap có nhiều object/reference hoặc GC thread thiếu CPU cũng có thể làm pha này kéo dài.

### Concurrent vẫn tiêu tốn tài nguyên

Trong concurrent mark/sweep, application thread và GC thread cùng dùng CPU, memory bandwidth và cache. Nếu máy hoặc container bị giới hạn CPU, concurrent GC có thể kéo dài và cạnh tranh với application work.

Do đó, CMS giảm một số pause nhưng có thể làm giảm throughput tổng thể.

## 5. Floating garbage

Trong lúc concurrent mark, application thread vẫn chạy. Một object được đánh dấu sống có thể trở thành unreachable sau khi collector đã đi qua nó.

Object này có thể không được thu hồi trong chu kỳ CMS hiện tại. Nó được gọi là **floating garbage**: object không còn cần thiết nhưng vẫn được giữ lại cho tới chu kỳ sau.

Ví dụ khái niệm:

~~~text
Initial mark / concurrent mark:
Root ---> A ---> B
                 B được đánh dấu live

Application thay đổi reference:
Root ---> A
B không còn reachable

CMS đã đánh dấu B:
B có thể còn được giữ đến chu kỳ sau
~~~

Floating garbage là hệ quả của concurrent collection và không nhất thiết là memory leak. Nếu object không còn được tham chiếu, một chu kỳ sau có thể thu hồi nó.

### Phân biệt floating garbage với retention leak

- Floating garbage: object trở nên unreachable sau khi collector đã đánh dấu nó trong chu kỳ hiện tại; nó có thể được thu hồi ở chu kỳ sau.
- Retention leak: object vẫn reachable qua một đường tham chiếu ngoài ý muốn, chẳng hạn static cache hoặc listener không unregister.

Nếu heap used không giảm như mong đợi, cần xem heap dump/path to GC roots để phân biệt hai trường hợp.

## 6. Fragmentation trong CMS

CMS thu hồi object bằng cách sweep các vùng không còn sống. Chu kỳ sweep thông thường không compact toàn bộ old generation. Vì vậy, heap có thể còn nhiều khoảng trống nhưng chúng bị chia thành nhiều mảnh nhỏ.

~~~text
Old generation (minh họa)
+----+----+----+----+----+----+----+
|Live|Free|Live|Free|Live|Free|Live|
+----+----+----+----+----+----+----+

Tổng free space có thể lớn,
nhưng không có một vùng liên tục đủ lớn cho allocation yêu cầu.
~~~

### Vì sao fragmentation quan trọng?

Một object lớn hoặc một promotion cần vùng liên tục phù hợp. Nếu free space bị chia nhỏ, CMS có thể gặp khó dù tổng free bytes có vẻ đủ.

Điều này có thể dẫn tới promotion failure hoặc yêu cầu Full GC/compaction theo đường fallback của runtime.

### Dấu hiệu cần theo dõi

- Old generation có nhiều free space nhưng allocation/promotion vẫn thất bại.
- Full GC xảy ra sau các CMS cycle.
- Pause tăng mạnh khi runtime phải compact.
- CMS cycle chạy thường xuyên hơn vì heap không có đủ contiguous free space.

### Không nhầm fragmentation với memory leak

Fragmentation liên quan tới bố trí vùng trống trong heap. Memory leak liên quan tới object không còn cần thiết nhưng vẫn reachable. Hai vấn đề có thể cùng xuất hiện nhưng cần cách điều tra khác nhau.

## 7. Concurrent mode failure và promotion failure

Hai tình huống này là dấu hiệu quan trọng khi đọc log CMS cũ.

### Concurrent mode failure

Concurrent mode failure xảy ra khi CMS không hoàn tất chu kỳ concurrent kịp trước khi old generation cần thêm chỗ cho allocation/promotion.

Khi đó, JVM có thể phải dùng một đường Full GC stop-the-world để xử lý tình trạng thiếu chỗ. Pause có thể dài và gây latency spike.

Các nguyên nhân thường gặp:

- Allocation/promotion rate cao.
- CMS bắt đầu chu kỳ quá muộn.
- Concurrent GC thiếu CPU.
- Old generation có quá ít headroom.
- Fragmentation khiến vùng trống không phù hợp.

### Promotion failure

Promotion failure xảy ra khi object sống sót từ young generation cần được promote nhưng old generation không có vùng phù hợp để nhận chúng.

Tình trạng này có thể kích hoạt xử lý fallback và Full GC. Nó có thể liên quan đến old generation đầy, fragmentation hoặc tốc độ promotion vượt khả năng thu gom.

### Phân biệt hai khái niệm

| Hiện tượng | Ý nghĩa |
|---|---|
| Concurrent mode failure | CMS không kịp hoàn tất concurrent cycle trước nhu cầu allocation |
| Promotion failure | Không thể promote object sống sót từ young generation vào old generation |
| Full GC fallback | Runtime thực hiện một đường thu gom dừng ứng dụng để khôi phục khả năng cấp phát |
| Fragmentation | Free space bị chia nhỏ, gây khó khăn cho allocation/promotion dù tổng free space có thể còn |

Tên event và cách log biểu diễn có thể khác giữa các bản HotSpot. Khi điều tra, đọc cả GC cause, heap occupancy và các event ngay trước Full GC.

## 8. Vì sao CMS phải bắt đầu cycle sớm?

Vì phần lớn công việc CMS chạy concurrent, collector cần thời gian hoàn tất trong khi ứng dụng tiếp tục allocate và promote object.

Nếu old generation tiếp tục tăng nhanh trong lúc CMS đang mark/sweep, heap có thể đầy trước khi cycle hoàn tất.

CMS vì thế cần một ngưỡng khởi động chu kỳ đủ sớm và đủ headroom.

### CMSInitiatingOccupancyFraction

Một tùy chọn lịch sử thường thấy:

~~~bash
-XX:CMSInitiatingOccupancyFraction=70
~~~

Nó biểu thị ngưỡng occupancy old generation được dùng để quyết định khi nào khởi động CMS cycle trong cấu hình liên quan. Giá trị cụ thể và cách áp dụng phụ thuộc JDK/flags đi kèm.

### UseCMSInitiatingOccupancyOnly

~~~bash
-XX:+UseCMSInitiatingOccupancyOnly
~~~

Tùy chọn này yêu cầu CMS dựa vào occupancy fraction đã cấu hình thay vì dùng cơ chế điều chỉnh ngưỡng thích nghi theo chính sách runtime.

Nếu chỉ đặt CMSInitiatingOccupancyFraction mà không hiểu adaptive policy, ngưỡng quan sát có thể không hoạt động như người vận hành kỳ vọng.

### Không có một ngưỡng tối ưu cho mọi ứng dụng

Ngưỡng quá cao có thể khiến CMS bắt đầu muộn, tăng nguy cơ concurrent mode failure. Ngưỡng quá thấp có thể làm CMS chạy thường xuyên, tốn CPU và giảm throughput.

Hãy xác định allocation rate, promotion rate, cycle duration, old-gen occupancy và CPU headroom trước khi cân nhắc thay đổi.

## 9. Các tùy chọn CMS lịch sử thường gặp

Tài liệu cũ có thể liệt kê nhiều flag CMS. Cần hiểu mục đích lịch sử của chúng và xác minh flag có còn tồn tại trên JDK mục tiêu hay không.

| Flag lịch sử | Ý nghĩa khái quát trong HotSpot cũ | Lưu ý |
|---|---|---|
| **UseConcMarkSweepGC** | Chọn CMS cho old generation | CMS bị deprecated rồi bị loại bỏ |
| **UseParNewGC** | Chọn ParNew cho young generation trong cấu hình phù hợp | Gắn với cấu hình generational CMS cũ |
| **CMSInitiatingOccupancyFraction=N** | Đặt ngưỡng occupancy để khởi động CMS cycle | Cần hiểu adaptive initiation |
| **UseCMSInitiatingOccupancyOnly** | Dùng ngưỡng occupancy đã đặt thay cho adaptive policy | Tùy chọn CMS-only |
| **CMSClassUnloadingEnabled** | Cho phép class unloading trong chu kỳ CMS theo cấu hình | Liên quan class metadata/class loader |
| **CMSParallelRemarkEnabled** | Dùng nhiều thread cho remark trong cấu hình hỗ trợ | Mục tiêu giảm remark pause |
| **ExplicitGCInvokesConcurrent** | Yêu cầu explicit GC kích hoạt đường CMS concurrent trong cấu hình hỗ trợ | Không bảo đảm mọi collector/JDK xử lý giống nhau |
| **UseCMSCompactAtFullCollection** | Điều khiển việc compact trong Full GC liên quan CMS | Gắn với hành vi CMS cũ |
| **CMSFullGCsBeforeCompaction=N** | Điều khiển số Full GC trước khi compact theo chính sách cũ | Không dùng như tuning hiện đại |
| **ParallelCMSThreads=N** | Số thread dành cho một số công việc CMS concurrent | Tên/ý nghĩa phụ thuộc JDK |

Đây là bảng nhận diện tài liệu lịch sử, không phải cấu hình khuyến nghị để sao chép vào production hiện đại.

### Đọc flag theo nhóm chức năng

Có thể nhóm các flag thành:

- **Chọn collector:** UseConcMarkSweepGC, UseParNewGC.
- **Thời điểm bắt đầu cycle:** CMSInitiatingOccupancyFraction, UseCMSInitiatingOccupancyOnly.
- **Parallelism và pause:** CMSParallelRemarkEnabled, ParallelCMSThreads.
- **Class unloading:** CMSClassUnloadingEnabled.
- **Explicit collection:** ExplicitGCInvokesConcurrent.
- **Compaction fallback:** UseCMSCompactAtFullCollection, CMSFullGCsBeforeCompaction.

Khi gặp một flag lạ, hãy xác định JDK version trước khi suy luận. Tên flag không bảo đảm flag còn tồn tại hoặc giữ nguyên ý nghĩa qua các phiên bản.

## 10. Các flag PermGen trong tài liệu rất cũ

Một số tài liệu CMS cũ hơn còn nhắc tới PermGen, chẳng hạn:

- CMSInitiatingPermOccupancyFraction
- CMSPermGenSweepingEnabled
- CMSClassUnloadingEnabled

PermGen là vùng quản lý class metadata trong các HotSpot JDK cũ. Từ JDK 8, PermGen được thay thế bằng Metaspace. Vì vậy, các flag liên quan PermGen là dấu hiệu tài liệu được viết cho một thế hệ JDK cũ hơn nữa.

### Đừng thay tên flag theo suy đoán

Metaspace và PermGen không phải hai tên khác nhau của cùng một vùng với toàn bộ hành vi giống nhau. Chính sách sizing, class metadata allocation và các flag điều khiển đã thay đổi.

Nếu thấy MaxPermSize, PermSize hoặc CMSInitiatingPermOccupancyFraction trong runbook, hãy xác định JDK mà tài liệu nhắm tới. Không chuyển nguyên cấu hình sang JDK 8+ mà không kiểm tra.

## 11. CMS bị deprecated và bị loại bỏ như thế nào?

Lịch sử hỗ trợ CMS là điều cần nhớ khi đọc tài liệu cũ:

- **JDK 8:** CMS vẫn có thể được sử dụng trên HotSpot, thường cùng ParNew trong cấu hình generational.
- **JDK 9:** CMS bị deprecated thông qua JEP 291. Người dùng được khuyến nghị xem xét các collector thay thế.
- **JDK 14:** CMS bị loại bỏ khỏi HotSpot thông qua JEP 363. Các tùy chọn CMS tương ứng không còn dùng được.

### JEP 291 — Deprecate the Concurrent Mark Sweep (CMS) Garbage Collector

JEP 291 đánh dấu CMS là deprecated trong JDK 9. Lý do chính gồm chi phí duy trì một collector phức tạp, hạn chế về khả năng mở rộng và sự xuất hiện của các lựa chọn hiện đại hơn.

### JEP 363 — Remove the Concurrent Mark Sweep (CMS) Garbage Collector

JEP 363 loại bỏ CMS khỏi HotSpot trong JDK 14. Sau thay đổi này, ứng dụng khởi chạy với các CMS flags cũ có thể thất bại do JVM không nhận diện tùy chọn.

### Tác động tới tài liệu vận hành

Nếu một runbook ghi:

~~~bash
java -XX:+UseConcMarkSweepGC -XX:+UseParNewGC -jar app.jar
~~~

thì không thể giả định lệnh này chạy được trên JDK 14 trở lên. Cần kiểm tra JDK thực tế, loại JVM distribution và flags đang truyền.

Không nên chỉ xóa hai flag rồi kết luận hệ thống đã được chuyển đổi an toàn. Collector mặc định, heap sizing, pause behavior và throughput có thể khác.

## 12. Nhận diện lỗi khi chạy CMS flags trên JDK mới

Một số dấu hiệu khi khởi chạy:

- JVM báo unrecognized VM option.
- JVM dừng trước khi ứng dụng khởi động.
- Startup script có warning về deprecated options trên JDK cũ hơn.
- Container image đổi JDK nhưng runbook vẫn giữ CMS flags.
- Một số flags bị loại bỏ, alias hoặc thay đổi hành vi.

Ví dụ thông báo có thể có dạng:

~~~text
Unrecognized VM option 'UseConcMarkSweepGC'
Error: Could not create the Java Virtual Machine.
Error: A fatal exception has occurred. Program will exit.
~~~

Output chính xác phụ thuộc bản JVM và cách launch. Khi gặp lỗi, hãy xác minh:

1. Java executable thực tế.
2. Phiên bản JVM và vendor.
3. Toàn bộ command line/ENV truyền flags.
4. Startup script hoặc wrapper.
5. JDK target trong container/VM.
6. Tài liệu release note tương ứng.

### Dùng lệnh kiểm tra runtime

~~~bash
java -version
java -XX:+PrintFlagsFinal -version
~~~

Trong một process đang chạy, có thể dùng:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Một số lệnh và flag output có thể phụ thuộc JDK. Mục tiêu là quan sát runtime thực tế, không chỉ đọc file cấu hình.

## 13. Đọc GC log CMS cũ

GC log của HotSpot cũ thường chứa các event đặc trưng như:

- ParNew collection.
- CMS initial mark.
- CMS concurrent mark.
- CMS remark.
- CMS concurrent sweep.
- CMS-concurrent-abortable-preclean.
- Concurrent mode failure.
- Promotion failed.
- Full GC.

Tên và format log thay đổi theo JDK, đặc biệt giữa logging cũ của JDK 8 và unified logging từ JDK 9.

### Ví dụ log mang tính minh họa

~~~text
[GC (CMS Initial Mark) ...]
[CMS-concurrent-mark-start]
[CMS-concurrent-mark: ...]
[GC (CMS Final Remark) ...]
[CMS-concurrent-sweep-start]
[CMS-concurrent-sweep: ...]
~~~

Đây là ví dụ giản lược để nhận diện tên pha; format thật có thể khác.

### Cách diễn giải

- **Initial Mark:** CMS bắt đầu chu kỳ và thực hiện pha mark dừng ứng dụng.
- **Concurrent Mark:** GC thread duyệt object graph trong lúc ứng dụng chạy.
- **Final Remark:** hoàn tất marking, thường có pause.
- **Concurrent Sweep:** quét object không còn sống.
- **Concurrent Mode Failure:** CMS không kịp trước nhu cầu allocation/promotion.
- **Promotion Failed:** object sống sót không thể promote vào old generation theo cách cần thiết.
- **Full GC:** cần xem cause, thời lượng và có compact hay không.

Không đọc một dòng CMS event tách rời. Hãy xem event trước/sau, occupancy, promotion rate, concurrent cycle duration và CPU availability.

## 14. Unified logging và giới hạn khi so sánh log giữa JDK

JDK 8 thường dùng các flag logging như:

~~~bash
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:gc.log
~~~

Từ JDK 9, HotSpot chuyển sang unified logging. Cú pháp thường dùng:

~~~bash
-Xlog:gc*
~~~

Một cấu hình lưu file có thể là:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

Đây là ví dụ cho JDK hỗ trợ unified logging. Không dùng cú pháp Xlog trên JDK 8.

### Vì sao log không thể so sánh trực tiếp?

- Event name khác nhau.
- Timestamp format khác nhau.
- Cách ghi heap region/generation khác nhau.
- Cause và phase được mô tả chi tiết khác nhau.
- Collector có mô hình heap khác nhau.
- Một số metric không có tương đương một-một.

Khi so sánh CMS log cũ với G1/ZGC/Shenandoah, hãy so sánh câu hỏi vận hành như pause distribution, allocation rate, live-set size, CPU overhead và throughput, không cố ánh xạ từng phase theo tên.

## 15. CMS có thể gây Full GC trong trường hợp nào?

CMS không loại bỏ Full GC. Một số tình huống có thể dẫn tới đường Full GC hoặc fallback:

- Concurrent mode failure.
- Promotion failure.
- Fragmentation khiến allocation không có vùng phù hợp.
- Explicit GC được yêu cầu và xử lý theo cấu hình.
- Một số tình huống class unloading/metadata hoặc heap exhaustion theo runtime cũ.
- Collector cần fallback để khôi phục khả năng cấp phát.

### Full GC có thể compact

CMS sweep thông thường không compact old generation. Tuy nhiên, Full GC fallback có thể dùng đường thu gom/compact khác tùy HotSpot version và flags.

Vì vậy, khi đọc tài liệu cũ, không nên hiểu CMS không compact thành JVM không bao giờ compact. Hãy phân biệt chu kỳ CMS concurrent thông thường với Full GC fallback.

### Dấu hiệu vận hành

- Pause Full GC dài hơn nhiều so với pause CMS remark.
- Old-gen occupancy sát ngưỡng.
- Promotion failure hoặc concurrent mode failure trước Full GC.
- Heap sau Full GC giảm nhưng cycle CMS vẫn tiếp tục thường xuyên.
- Throughput và tail latency bị ảnh hưởng.

## 16. CMS và các collector thay thế

Sau khi CMS bị loại bỏ, các collector khác đảm nhiệm những mục tiêu vận hành khác nhau.

| Collector | Đặc điểm khái quát | Cần xem xét |
|---|---|---|
| Serial GC | Đơn giản, thường phù hợp heap nhỏ hoặc workload nhỏ | Pause và throughput với một GC thread |
| Parallel GC | Ưu tiên throughput với collection song song và pause STW | Tổng thời gian GC và pause |
| G1 GC | Region-based, cân bằng throughput và pause target | Mixed collection, evacuation, humongous allocation |
| ZGC | Collector latency thấp, concurrent nhiều pha; khả năng và đặc tính phụ thuộc JDK | CPU overhead, heap headroom, version |
| Shenandoah | Collector concurrent compacting, hướng tới pause thấp | CPU, memory headroom và hỗ trợ của vendor/JDK |

Không có collector tốt nhất cho mọi ứng dụng. Việc thay CMS cần dựa trên workload, heap size, allocation rate, live set, SLA latency, CPU quota và phiên bản JDK.

### G1 thường là lựa chọn được cân nhắc đầu tiên

Trong nhiều ứng dụng HotSpot hiện đại, G1 là lựa chọn mặc định ở nhiều cấu hình server-class. Nó là điểm bắt đầu hợp lý để đánh giá khi chuyển từ CMS, nhưng không có nghĩa chuyển đổi tự động sẽ giữ nguyên latency/throughput.

Cần đo lại với workload đại diện và tuning theo collector mới, thay vì dịch các CMS flags sang một bộ flag G1 có tên gần giống.

### ZGC và Shenandoah

Nếu mục tiêu chính là giảm tail latency với heap lớn, có thể đánh giá ZGC hoặc Shenandoah khi JDK/vendor hỗ trợ. Chúng có thiết kế khác CMS và có thể cần thêm CPU hoặc memory headroom để duy trì concurrent work.

Hãy xác định JDK cụ thể vì khả năng, generational mode, platform support và flags của các collector này thay đổi theo release.

## 17. Chuyển đổi từ CMS: cách tiếp cận an toàn

Khi một ứng dụng vẫn dùng CMS flags, chuyển đổi nên là một thay đổi có kiểm soát.

### Bước 1: ghi nhận baseline

Thu thập:

- JDK vendor/version.
- Collector và flags hiện tại.
- Heap initial/max.
- Allocation rate.
- Live-set sau GC.
- Young/old collection frequency.
- Pause p50/p95/p99/max.
- GC CPU time.
- Throughput và request latency.
- Concurrent mode failure/promotion failure nếu có.

### Bước 2: loại bỏ giả định phụ thuộc CMS

Tìm trong:

- Startup script.
- Dockerfile và container environment.
- Kubernetes manifest.
- Service manager.
- Deployment pipeline.
- Runbook và tài liệu vận hành.
- Monitoring alert và log parser.

Không chỉ tìm UseConcMarkSweepGC; các CMS flags khác cũng có thể còn sót.

### Bước 3: chọn collector thay thế

Chọn candidate theo SLA và đặc tính workload. G1 thường là baseline cho HotSpot hiện đại; ZGC/Shenandoah có thể được đánh giá khi latency target đòi hỏi.

### Bước 4: xây dựng cấu hình mới

Xóa flags đã bị loại bỏ. Chỉ thêm flags của collector mới khi có mục tiêu rõ ràng và bằng chứng đo lường.

### Bước 5: kiểm thử workload đại diện

Bao gồm startup, warm-up, steady state, traffic burst, batch, cache cold/hot và peak allocation.

### Bước 6: so sánh kết quả

So sánh pause distribution, throughput, CPU, memory headroom, allocation failure và tail latency. Đừng chỉ nhìn average pause.

### Bước 7: rollout và rollback

Triển khai theo canary hoặc nhóm nhỏ. Giữ khả năng quay lại bản runtime/configuration trước đó trong thời gian xác nhận. Nếu JDK mới không hỗ trợ CMS, rollback có thể cần cả JDK và image cũ, không chỉ đổi một flag.

## 18. Các lỗi diễn giải tài liệu CMS cũ

| Câu ghi trong tài liệu cũ | Cách hiểu đúng |
|---|---|
| CMS là concurrent nên không pause. | Initial mark và remark là các pha STW; young GC cũng có pause. |
| CMS chỉ dùng một GC thread. | CMS có thể dùng nhiều thread cho một số pha; số lượng phụ thuộc flags/runtime. |
| CMS không bao giờ Full GC. | Concurrent mode failure, promotion failure hoặc tình huống khác có thể dẫn tới Full GC. |
| CMS compact old generation mỗi chu kỳ. | Concurrent sweep thông thường không compact toàn bộ old gen; fragmentation có thể tích lũy. |
| CMSInitiatingOccupancyFraction luôn là ngưỡng duy nhất. | Adaptive policy và flag đi kèm có thể ảnh hưởng thời điểm bắt đầu. |
| UseParNewGC là flag chung cho mọi collector. | Đây là tùy chọn lịch sử gắn với cấu hình young-gen CMS/HotSpot cũ. |
| CMS flags chạy được trên mọi JDK. | CMS deprecated từ JDK 9 và bị loại khỏi HotSpot JDK 14. |
| Bỏ CMS flags là xong migration. | Cần chọn collector, kiểm thử heap sizing, pause, throughput và flags mới. |
| CMS và G1 có thể so log theo từng phase. | Mô hình heap và phase khác nhau; so sánh theo metric vận hành. |
| CMS failure luôn do heap quá nhỏ. | Có thể do allocation rate, CPU contention, initiation muộn hoặc fragmentation. |
| Full GC sau CMS luôn là lỗi ứng dụng. | Cần xem cause và tần suất; đôi khi là fallback của collector, nhưng pause dài vẫn cần điều tra. |
| CMSClassUnloadingEnabled chỉ là flag class loader. | Nó ảnh hưởng khả năng class unloading trong chu kỳ CMS theo cấu hình; cần hiểu class loader lifecycle. |

## 19. Quy trình đọc một runbook hoặc startup script cũ

Khi tiếp nhận một dịch vụ Java lâu năm, hãy xử lý các dấu hiệu CMS theo thứ tự:

1. **Xác định JDK:** kiểm tra java -version và executable thực tế của process.
2. **Thu thập command line:** dùng jcmd VM.command_line hoặc kiểm tra wrapper/container config.
3. **Nhận diện flags:** tìm UseConcMarkSweepGC, UseParNewGC và các CMS-related options.
4. **Xác định collector đang hoạt động:** dùng VM.flags, VM.info và GC log.
5. **Đọc log lịch sử:** phân biệt ParNew, CMS phases, Full GC và failure events.
6. **Kiểm tra mục tiêu cũ:** tài liệu muốn tối ưu pause, throughput hay giới hạn heap?
7. **Đối chiếu workload hiện tại:** heap, allocation, promotion và CPU có còn giống lúc cấu hình được tạo không?
8. **Đánh giá tính tương thích:** flag còn được hỗ trợ trên JDK mục tiêu không?
9. **Xây dựng cấu hình thay thế:** chọn collector hiện đại và flags phù hợp với bằng chứng.
10. **Đo và rollout:** so sánh metric trước/sau trong workload đại diện.

Đừng chỉnh nhiều flags cùng lúc khi chưa có baseline. Nếu thay đổi collector và heap sizing đồng thời, sẽ khó biết yếu tố nào tạo ra khác biệt.

## 20. Bài tập tự kiểm tra

### Bài 1: Nhận diện cấu hình CMS

Một startup script có:

~~~bash
-XX:+UseConcMarkSweepGC
-XX:+UseParNewGC
-XX:CMSInitiatingOccupancyFraction=70
~~~

**Câu hỏi:** Collector nào xử lý young generation và collector nào xử lý old generation? Vì sao không nên sao chép cấu hình này sang JDK hiện đại?

**Gợi ý:** Đây là cấu hình HotSpot generational lịch sử; CMS đã bị loại khỏi HotSpot từ JDK 14.

### Bài 2: Phân biệt các pha CMS

Một log có Initial Mark, Concurrent Mark, Final Remark và Concurrent Sweep.

**Câu hỏi:** Pha nào thường stop-the-world? Vì sao remark cần hoàn tất việc đánh dấu?

**Gợi ý:** Application thread thay đổi reference trong concurrent mark.

### Bài 3: Concurrent mode failure

Old generation gần đầy trong khi CMS vẫn đang concurrent mark. Sau đó log xuất hiện concurrent mode failure và Full GC.

**Câu hỏi:** Vì sao CMS không kịp? Hãy xem allocation rate, promotion rate, CPU headroom và cycle initiation.

**Gợi ý:** Concurrent cycle cần thời gian và khoảng trống để hoàn tất.

### Bài 4: Fragmentation và promotion failure

Heap còn tổng free space đáng kể nhưng object lớn không thể cấp phát hoặc object sống sót không thể promote.

**Câu hỏi:** Fragmentation có thể giải thích tình huống này thế nào? Vì sao Full GC compact có thể xuất hiện?

**Gợi ý:** Tổng free bytes không đồng nghĩa có vùng liên tục đủ lớn.

### Bài 5: Đọc flag lịch sử

Tài liệu cũ có CMSInitiatingOccupancyFraction và UseCMSInitiatingOccupancyOnly.

**Câu hỏi:** Hai flag liên quan nhau thế nào? Rủi ro khi đặt ngưỡng quá cao hoặc quá thấp là gì?

**Gợi ý:** Một flag đặt occupancy fraction, flag kia yêu cầu dùng ngưỡng thay cho adaptive policy.

### Bài 6: JDK 8 lên JDK 17

Một service nâng từ JDK 8 lên JDK 17 nhưng giữ UseConcMarkSweepGC.

**Câu hỏi:** Điều gì có thể xảy ra lúc startup? Cần kiểm tra những nơi nào ngoài command line trong script?

**Gợi ý:** CMS bị loại khỏi HotSpot JDK 14; flags có thể nằm trong ENV, container hoặc service manager.

### Bài 7: So sánh CMS và G1

Một nhóm muốn thay CMS bằng G1 nhưng giữ nguyên mọi tuning flags cũ.

**Câu hỏi:** Vì sao cách làm này không an toàn? Hãy lập baseline và kế hoạch benchmark/rollout.

**Gợi ý:** G1 region-based và có chính sách evacuation khác CMS mark-sweep.

## 21. Ghi nhớ khi nhận diện CMS trong tài liệu cũ

Khi thấy CMS trong một runbook, hãy trả lời bốn câu hỏi:

1. **Tài liệu nhắm tới JDK nào?** CMS là collector HotSpot lịch sử; deprecated từ JDK 9 và bị loại khỏi HotSpot JDK 14.
2. **Cấu hình đang mô tả phần nào của heap?** Trong cấu hình generational thường gặp, ParNew xử lý young generation còn CMS xử lý old generation.
3. **Rủi ro vận hành là gì?** CMS có pause ở initial mark/remark, concurrent CPU overhead, floating garbage, fragmentation và nguy cơ concurrent mode failure/promotion failure.
4. **Cần xác minh điều gì trước khi chuyển đổi?** Collector thực tế, flags, GC log, allocation/promotion rate, pause distribution, CPU headroom và workload hiện tại.

Các CMS flags trong tài liệu cũ là dấu vết của một thiết kế runtime cụ thể, không phải tuning recipe dùng chung. Hãy dùng chúng để hiểu lịch sử cấu hình, nhận diện nguyên nhân trong GC log và xác định JDK tương thích. Khi chuyển sang G1, ZGC hoặc Shenandoah, hãy xây baseline và benchmark theo workload thực tế; không dịch máy móc các flag CMS sang collector mới.

