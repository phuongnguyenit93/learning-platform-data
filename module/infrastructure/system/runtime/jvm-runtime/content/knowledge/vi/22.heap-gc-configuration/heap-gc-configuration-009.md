# Đánh giá Full GC theo bộ thu gom và nguyên nhân cụ thể

Full GC thường là sự kiện GC có phạm vi thu gom rộng và gây dừng ứng dụng đáng kể, nhưng ý nghĩa chính xác phụ thuộc vào garbage collector và phiên bản JDK. Một Full GC của Serial hoặc Parallel thường là pha stop-the-world mark-compact trên toàn heap. Với G1, Full GC là đường xử lý khẩn cấp khi các pha evacuation/concurrent không đáp ứng được nhu cầu cấp phát hoặc khi có yêu cầu GC tường minh. ZGC và Shenandoah được thiết kế để làm phần lớn công việc đồng thời, vì vậy cần phân biệt chu kỳ concurrent, pha pause ngắn, degenerated collection và một Full GC fallback.

Không thể chẩn đoán chỉ từ một dòng có chữ Full GC. Cần xác định collector đang chạy, cause được ghi trong log, heap occupancy trước và sau sự kiện, tần suất, thời lượng pause, trạng thái concurrent cycle và mức CPU. Cùng một triệu chứng có thể xuất phát từ heap quá nhỏ, live set tăng, allocation burst, promotion/evacuation failure, humongous allocation, explicit GC hoặc collector không đủ CPU để theo kịp ứng dụng.

Bài học này hướng dẫn đọc Full GC theo từng collector HotSpot, phân loại nguyên nhân, đối chiếu GC log với safepoint/JFR và chọn biện pháp khắc phục theo bằng chứng.

## 1. Full GC là gì?

Trong vận hành HotSpot, Full GC thường chỉ một lần thu gom có phạm vi toàn heap hoặc một đường xử lý fallback phải xem xét cả young và old generations. Nhiều collector thực hiện nó bằng cách dừng application threads, xác định object sống, thu hồi object chết và có thể compact vùng nhớ.

Tuy nhiên, từ Full GC không phải một thuật ngữ có semantics giống hệt nhau trên mọi collector. Log có thể hiển thị các tên khác nhau như Full GC, Pause Full, Degenerated GC, Concurrent Mark Cycle, Young Collection hoặc Mixed Collection. Một chu kỳ GC có thể gồm nhiều pha và chỉ một số pha là stop-the-world.

### 1.1. Full GC khác Young GC và Mixed GC

| Loại sự kiện | Phạm vi thường gặp | Ý nghĩa |
|---|---|---|
| Young GC / Young Collection | Young generation | Thu gom object mới; thường xuyên hơn và thường ngắn hơn |
| Mixed GC (G1) | Young regions cùng một số old regions | Thu gom young và một phần old sau concurrent marking |
| Concurrent marking/cycle | Phần lớn heap hoặc generation liên quan | Collector đánh dấu đồng thời với application threads |
| Full GC | Thường là toàn heap hoặc fallback toàn cục | Có thể là STW mark-compact dài; semantics tùy collector |
| Degenerated GC (Shenandoah) | Phần công việc concurrent chưa hoàn tất | Chuyển một số bước sang STW để hoàn tất chu kỳ |
| Explicit GC | Theo yêu cầu của ứng dụng hoặc công cụ | System.gc(), jcmd GC.run hoặc API tương đương; cách xử lý tùy collector |

Một G1 Mixed GC không phải Full GC. Một ZGC concurrent cycle không phải một Full GC STW chỉ vì nó thu gom cả heap. Một Shenandoah degenerated cycle cũng không đồng nghĩa với Full GC fallback.

### 1.2. Vì sao Full GC thường đáng chú ý?

Full GC STW có thể:
- Dừng tất cả application threads trong thời gian dài.
- Làm request latency tăng mạnh hoặc vượt deadline.
- Tạo khoảng trống heap lớn nhưng không giải quyết nguyên nhân giữ object.
- Làm throughput giảm do ứng dụng mất thời gian chờ GC.
- Kéo theo timeout, retry và tải tăng ở downstream.

Một Full GC không nhất thiết là lỗi. Trong ứng dụng batch hoặc khi có explicit GC theo chủ đích, nó có thể là hành vi dự kiến. Điều cần đánh giá là cause, tần suất, pause time, hiệu quả thu hồi và tác động tới SLA.

## 2. Cách đọc cause của GC

GC log thường ghi cause hoặc tên thao tác dẫn tới collection. Cause mô tả điều kiện kích hoạt, không nhất thiết là root cause cuối cùng.

Các cause thường gặp trong HotSpot có thể gồm:

| Cause/log label | Diễn giải |
|---|---|
| Allocation Failure | JVM cần cấp phát nhưng vùng phù hợp không còn đủ chỗ theo trạng thái hiện tại |
| System.gc() | Ứng dụng hoặc thư viện gọi explicit GC |
| G1 Evacuation Pause | G1 thực hiện evacuation pause; đây thường là young hoặc mixed pause, không tự động là Full GC |
| Metadata GC Threshold | Metadata/class loading chạm ngưỡng kích hoạt GC/class unloading; không tự động có nghĩa Full GC |
| Promotion Failure | Object sống ở young không thể được promote theo kế hoạch của collector; thường gắn với collector/phiên bản cũ hoặc một số đường fallback |
| Evacuation Failure / To-space Exhausted | Collector không có đủ vùng đích để copy object sống trong evacuation |
| Concurrent Mode Failure (CMS) | CMS không hoàn thành concurrent work trước khi old generation cần chỗ; dẫn tới fallback STW |
| Allocation Stall / Allocation Failure trong collector concurrent | Ứng dụng phải chờ vì collector không giải phóng đủ memory kịp thời; cách ghi phụ thuộc collector |
| Heap Inspection / Diagnostic operation | Công cụ hoặc thao tác chẩn đoán có thể yêu cầu GC hay heap walk |

Tên cause và cách hiển thị có thể thay đổi theo JDK/vendor. Dùng log thực tế và tài liệu đúng phiên bản thay vì hard-code một danh sách cho mọi runtime.

### 2.1. Cause không phải lúc nào cũng là nguyên nhân gốc

Ví dụ log ghi Allocation Failure. Điều đó chỉ nói rằng một allocation không thể hoàn tất trong vùng/pha hiện tại. Nguyên nhân sâu hơn có thể là:
- Heap max quá nhỏ so với live set.
- Allocation rate tăng đột biến.
- Object sống lâu làm old generation đầy.
- G1 không có đủ to-space để evacuation.
- Concurrent GC bị thiếu CPU.
- Native memory hoặc container pressure khiến heap sizing bị giới hạn.

Tương tự, System.gc() cho biết yêu cầu tường minh đã kích hoạt collection, nhưng cần tìm caller hoặc thư viện phát sinh yêu cầu đó.

## 3. Full GC theo từng collector

Trước khi diễn giải log, xác định collector thực tế. Không dựa vào cấu hình dự kiến vì launcher, container hoặc framework có thể ghi đè flags.

Kiểm tra:

~~~shell
java -version
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

Trong log khởi động, tìm thông tin collector hoặc dùng JMX/diagnostic output phù hợp. Các cờ lựa chọn collector phổ biến gồm:

~~~shell
-XX:+UseSerialGC
-XX:+UseParallelGC
-XX:+UseG1GC
-XX:+UseZGC
-XX:+UseShenandoahGC
~~~

Không phải mọi vendor/build đều cung cấp mọi collector. Một số collector có thể không khả dụng trên nền tảng hoặc bản phân phối cụ thể.

### 3.1. Serial GC

Serial GC dùng một GC thread và dừng application threads trong các pha thu gom. Khi cần Full GC, collector thường thực hiện mark-compact trên toàn heap: xác định object sống, thu hồi object chết và compact vùng nhớ.

Các nguyên nhân có thể gặp:
- Old generation không còn đủ chỗ.
- Allocation hoặc promotion không thể tiếp tục.
- Heap quá nhỏ so với live set và allocation rate.
- Explicit GC từ System.gc() hoặc công cụ.
- Metadata/class unloading cần một chu kỳ GC phù hợp.

Dấu hiệu vận hành:
- Full GC thường là pause STW rõ rệt.
- Pause có thể dài khi live set lớn hoặc heap cần compact nhiều.
- Nếu Full GC thu hồi rất ít memory, nghi ngờ live set cao, retention hoặc heap sizing không phù hợp.

Serial GC thường được dùng cho heap nhỏ, ứng dụng đơn giản hoặc môi trường có ít CPU. Nó không phải lựa chọn mặc định cho dịch vụ server cần throughput cao trên nhiều core.

### 3.2. Parallel GC

Parallel GC tối ưu throughput và dùng nhiều GC worker cho các pha thu gom. Full GC thường là STW mark-compact trên heap, nhưng công việc được song song hóa.

Nguyên nhân có thể gồm:
- Old generation đầy hoặc không còn đủ chỗ.
- Allocation failure sau khi các vùng có thể cấp phát không còn đáp ứng.
- Promotion pressure từ young generation.
- Explicit GC.
- Heap không đủ headroom so với live set.

Khi đọc log, phân biệt:
- Young GC: thu gom young generation.
- Full GC: thu gom phạm vi rộng hơn, thường bao gồm old generation.
- Cause: allocation failure hay System.gc().
- Số worker và thời gian từng pha nếu log cung cấp.

Parallel GC có thể cho throughput tốt nhưng Full GC STW vẫn có thể kéo dài. Tăng số GC worker không nhất thiết giảm pause nếu CPU quota đã bão hòa hoặc phần lớn thời gian nằm ở xử lý live object và compaction.

### 3.3. G1 GC

G1 chia heap thành region, thực hiện young/mixed evacuation pauses và concurrent marking. Một chu kỳ G1 thường gồm các young pauses, concurrent marking, remark/cleanup và các mixed collections.

**G1 Mixed GC không phải Full GC.** Mixed collection thu gom young regions cùng một tập old regions được chọn dựa trên hiệu quả thu hồi. Đây là một phần bình thường của chu kỳ G1 sau concurrent marking.

G1 Full GC là đường fallback STW khi collector không thể tiếp tục đáp ứng nhu cầu heap bằng các pha thông thường. Trên HotSpot hiện đại, Full GC của G1 dùng parallel compaction; JEP 307 đưa Parallel Full GC cho G1 vào JDK 10.

Các tình huống thường dẫn tới Full GC:
- Evacuation failure hoặc to-space exhausted.
- Allocation pressure quá cao trong khi collector chưa tạo đủ vùng trống.
- Concurrent marking bắt đầu quá muộn hoặc không hoàn thành kịp.
- Old generation gần đầy và mixed collections không thu hồi đủ.
- Humongous allocation không tìm được region liên tiếp phù hợp.
- Explicit GC theo yêu cầu ứng dụng, nếu không được cấu hình xử lý concurrent.

Một số log G1 có thông điệp To-space exhausted hoặc Evacuation Failure. Đây là dấu hiệu collector không có đủ vùng đích để copy object sống. Sau đó JVM có thể phải chuyển sang Full GC để compact heap và khôi phục khả năng cấp phát.

G1 Full GC thường có pause lớn hơn nhiều so với young/mixed pause. Nếu xảy ra thường xuyên, hãy điều tra live set, allocation rate, humongous objects, heap headroom, thời điểm concurrent marking và CPU dành cho GC.

#### 3.3.1. Humongous objects

Trong G1, object có kích thước từ khoảng một nửa region trở lên được xử lý như humongous object và sử dụng một hoặc nhiều humongous regions. Các object này có thể gây áp lực region layout và làm giảm khả năng cấp phát liên tục.

Kiểm tra:
- Tần suất allocation object lớn.
- Kích thước region.
- Humongous regions đang dùng và được thu hồi.
- Mức occupancy của old generation.
- Log có humongous allocation hoặc region pressure không.

Không kết luận mọi humongous allocation đều gây Full GC. Chỉ điều tra khi log và metrics cho thấy chúng liên quan tới allocation failure hoặc region pressure.

#### 3.3.2. Explicit GC với G1

Mặc định, explicit GC request có thể dẫn tới một Full GC STW. Tùy JDK và cấu hình, có thể dùng:

~~~shell
-XX:+ExplicitGCInvokesConcurrent
~~~

để yêu cầu G1 xử lý explicit GC theo hướng concurrent. Hãy xác minh semantics trên đúng JDK và đo tác động trước khi bật. Cờ này không sửa được Full GC do allocation failure, evacuation failure hoặc heap pressure.

Có thể dùng:

~~~shell
-XX:+DisableExplicitGC
~~~

để bỏ qua một số explicit GC requests, nhưng chỉ nên làm sau khi tìm caller và xác nhận ứng dụng không phụ thuộc hành vi đó. Nó không ngăn các GC do JVM tự kích hoạt.

### 3.4. CMS — collector lịch sử

Concurrent Mark Sweep (CMS) đã bị deprecated từ JDK 9 và bị loại bỏ trong JDK 14. CMS đáng nhắc tới khi phân tích ứng dụng cũ hoặc log lịch sử.

CMS thực hiện phần lớn marking/sweeping old generation đồng thời với ứng dụng, nhưng vẫn có các pha STW như initial mark và remark. CMS không compact old generation trong chu kỳ bình thường, nên fragmentation có thể tích lũy.

Các nguyên nhân fallback nổi bật:
- **Concurrent Mode Failure:** CMS không hoàn tất concurrent collection trước khi old generation cần thêm chỗ.
- **Promotion Failure:** object từ young generation không thể được promote vào old generation.
- Old generation fragmentation hoặc thiếu contiguous free space.
- Explicit GC hoặc các điều kiện collection khác.

Khi gặp Concurrent Mode Failure, JVM có thể phải chạy Full GC STW để thu hồi và compact heap. Đây là sự kiện nghiêm trọng vì concurrent collector đã không theo kịp allocation/old-generation pressure.

Không áp dụng lời khuyên tuning CMS cho G1, ZGC hoặc Shenandoah. Nếu hệ thống còn dùng CMS, ưu tiên lập kế hoạch nâng cấp JDK và chuyển sang collector còn được hỗ trợ.

### 3.5. ZGC

ZGC được thiết kế để thực hiện phần lớn marking và relocation đồng thời với ứng dụng. Các pha STW của ZGC được giữ ngắn; một chu kỳ ZGC không nên được diễn giải như Full GC mark-compact STW truyền thống của Serial/Parallel.

Trong Generational ZGC, cần phân biệt:
- Young collection.
- Old collection/old-generation cycle.
- Concurrent marking và relocation phases.
- Pause phases ngắn.
- Explicit GC cycle nếu ứng dụng yêu cầu.

Khi đọc log, tập trung vào loại generation, cycle duration, pause duration, heap occupancy, allocation rate và CPU headroom. Một chu kỳ concurrent dài không có nghĩa ứng dụng bị dừng trong toàn bộ chu kỳ.

Nếu ZGC không theo kịp allocation hoặc không còn đủ heap headroom, ứng dụng vẫn có thể bị allocation stall hoặc OutOfMemoryError. ZGC không loại bỏ giới hạn heap, native memory hoặc CPU. Đừng tìm một Full GC STW truyền thống trong mọi ZGC log; hãy dùng phase names và semantics của đúng JDK.

Explicit GC behavior của ZGC cũng cần được xác minh theo phiên bản. Không suy ra rằng cờ explicit-GC của G1 có cùng tác dụng với ZGC.

### 3.6. Shenandoah

Shenandoah thực hiện phần lớn marking và evacuation/compaction đồng thời. Khi concurrent cycle không hoàn tất kịp hoặc allocation pressure quá cao, collector có thể chuyển sang **degenerated GC**: một số công việc vốn concurrent được hoàn tất trong STW.

Nếu degenerated collection không đủ hoặc collector không thể tiếp tục theo cách đó, có thể xảy ra **Full GC fallback** với công việc compacting STW.

Phân biệt:
- Concurrent cycle: phần lớn công việc diễn ra khi ứng dụng chạy.
- Degenerated GC: fallback STW để hoàn tất một phần công việc còn lại.
- Full GC: đường fallback toàn cục, thường nặng hơn và cần được điều tra.

Nguyên nhân cần xem:
- Allocation rate cao hơn khả năng concurrent collection.
- Heap headroom thấp.
- CPU quota không đủ cho concurrent GC.
- Live set lớn hoặc tăng.
- Evacuation/relocation không hoàn tất kịp.

Tên phase, thông điệp và mức độ fallback phụ thuộc JDK/vendor/build. Đọc log cụ thể thay vì coi mọi degenerated event là Full GC.

### 3.7. Bảng so sánh

| Collector | Collection thường gặp | Full GC/fallback có ý nghĩa gì? | Nguyên nhân cần kiểm tra |
|---|---|---|---|
| Serial | Young GC, Full GC | STW mark-compact toàn heap | Old gen đầy, allocation/promotion failure, explicit GC |
| Parallel | Young GC, Full GC | STW parallel mark-compact | Old gen pressure, allocation failure, promotion pressure, explicit GC |
| G1 | Young, Mixed, concurrent mark | STW parallel Full GC fallback | Evacuation failure, to-space exhausted, allocation pressure, humongous regions, explicit GC |
| CMS (đã bỏ) | Young, concurrent CMS cycle | STW Full GC fallback | Concurrent Mode Failure, Promotion Failure, fragmentation |
| ZGC | Young/old collection, concurrent cycle | Không diễn giải như Full GC STW truyền thống; đọc cycle/phase cụ thể | Allocation stall, heap headroom, CPU, live set, explicit request |
| Shenandoah | Concurrent cycle, degenerated cycle | Degenerated STW hoặc Full GC fallback | Concurrent cycle không theo kịp, allocation pressure, CPU/headroom |

## 4. Những nguyên nhân phổ biến dẫn tới Full GC

### 4.1. Heap tối đa quá nhỏ so với live set

Nếu phần lớn object vẫn reachable sau GC, collector chỉ thu hồi được ít memory. Heap nhanh chóng đầy trở lại và Full GC có thể lặp lại.

Dấu hiệu:
- Used heap sau Full GC vẫn cao.
- Khoảng cách giữa used trước và sau GC nhỏ.
- Full GC xảy ra ngày càng thường xuyên.
- Live set hoặc retained heap tăng theo thời gian.

Hướng điều tra:
- Xem heap dump và dominator tree.
- Xác định cache, queue, session, static collection hoặc object graph giữ dữ liệu.
- So sánh live set với -Xmx và container memory budget.

Tăng -Xmx có thể giúp nếu live set hợp lệ nhưng heap sizing quá thấp. Nếu có leak, tăng heap chỉ kéo dài thời gian tới sự cố.

### 4.2. Allocation rate tăng đột biến

Ứng dụng có thể tạo object nhanh hơn tốc độ collector thu hồi. Điều này thường xảy ra khi:
- Traffic tăng đột ngột.
- Request tạo nhiều object tạm.
- Serialization/deserialization tạo bản sao lớn.
- Retry hoặc buffering làm tăng object churn.
- Batch size tăng.

Dấu hiệu:
- Young GC dày hơn.
- Heap occupancy tăng nhanh giữa các chu kỳ.
- Full GC xuất hiện trong giờ tải cao.
- Allocation rate trong JFR tăng cùng thời điểm.

Hướng xử lý:
- Giảm allocation không cần thiết.
- Streaming thay cho buffering toàn bộ payload.
- Điều chỉnh batch/concurrency.
- Bảo đảm CPU headroom cho collector.
- Chỉ tăng heap sau khi tính lại memory budget.

### 4.3. Object sống lâu và promotion pressure

Object sống sót qua nhiều young collections có thể đi vào old generation. Nếu cache, session hoặc queue tăng, old generation có thể đầy.

Dấu hiệu:
- Old occupancy tăng sau mỗi mixed/old collection.
- Tỷ lệ object sống sót hoặc promotion tăng.
- Full GC thu hồi ít old memory.
- Heap dump cho thấy retained object graph lớn.

Hướng điều tra:
- Kiểm tra cache eviction và TTL.
- Kiểm tra session lifecycle.
- Kiểm tra queue backlog.
- Phân tích dominator tree và GC roots.

### 4.4. Evacuation failure và thiếu to-space

Evacuation collector cần vùng đích để copy object sống. Nếu không có đủ vùng trống, collector có thể thất bại trong việc evacuation.

Trong G1, dấu hiệu có thể là To-space exhausted hoặc Evacuation Failure. Trong các collector concurrent khác, cách ghi nhận và fallback khác nhau.

Nguyên nhân:
- Heap occupancy quá cao.
- Live set lớn.
- Allocation burst làm vùng trống bị tiêu thụ.
- Concurrent marking bắt đầu quá muộn.
- GC không đủ CPU để hoàn thành công việc.

Biện pháp:
- Tạo thêm heap headroom nếu container cho phép.
- Điều tra live set và retention.
- Xem thời điểm concurrent cycle bắt đầu.
- Kiểm tra CPU throttling.
- Đánh giá G1 reserve/region behavior theo dữ liệu, không điều chỉnh cờ một cách mù quáng.

### 4.5. Humongous allocation trong G1

Object lớn có thể chiếm nhiều region và tạo áp lực cho region allocation. Nếu không có vùng liên tiếp phù hợp hoặc heap bị phân mảnh theo layout region, G1 có thể gặp khó khăn.

Kiểm tra:
- Object lớn nhất và tần suất cấp phát.
- Buffer hoặc payload có kích thước bất thường.
- Humongous regions trước/sau GC.
- Allocation failure và Full GC cause.

Có thể giảm kích thước object, dùng chunked/streaming I/O hoặc điều chỉnh region size sau benchmark. Không chia object chỉ vì nó lớn nếu điều đó làm tăng tổng allocation và copy.

### 4.6. Explicit GC

Một thư viện hoặc ứng dụng có thể gọi System.gc() hoặc Runtime.getRuntime().gc(). Công cụ chẩn đoán cũng có thể gửi lệnh GC.run.

Dấu hiệu:
- Cause ghi System.gc() hoặc explicit request.
- Sự kiện xuất hiện sau một thao tác cụ thể, chẳng hạn export, cache cleanup hoặc library call.
- Full GC xuất hiện dù heap chưa chịu áp lực allocation rõ rệt.

Tìm caller bằng:
- JFR nếu có event liên quan explicit GC.
- Code search trong ứng dụng/thư viện.
- Log quanh thời điểm event.
- Profiling hoặc stack trace trong recording phù hợp.

Không vô hiệu hóa explicit GC trước khi biết ai gọi và vì sao. Một số môi trường hoặc thư viện có thể dựa vào yêu cầu này, dù phụ thuộc vào explicit GC thường không phải thiết kế tốt.

### 4.7. Metaspace và class unloading

Class metadata tăng có thể kích hoạt GC để thử class unloading. Cause như Metadata GC Threshold không tự động đồng nghĩa Full GC. Nó chỉ cho biết metadata đạt ngưỡng kích hoạt xử lý.

Nếu Metaspace tiếp tục tăng:
- Kiểm tra class loading/unloading count.
- Xem class loader statistics.
- Tìm class loader leak.
- Phân biệt Metaspace OOME với Java heap OOME.

Không nhầm Full GC với mọi lần GC được kích hoạt bởi metadata threshold.

### 4.8. Collector thiếu CPU

Concurrent collector cần CPU để marking, relocation và refinement. Nếu container bị CPU throttling hoặc application threads chiếm hết CPU, collector có thể không hoàn tất kịp.

Dấu hiệu:
- Concurrent cycle duration kéo dài.
- Allocation pressure tăng trong lúc GC đang chạy.
- G1 evacuation failure hoặc Shenandoah degenerated/fallback.
- CPU throttling tăng cùng thời điểm.
- Pause không phải toàn bộ vấn đề; concurrent work bị chậm.

Biện pháp:
- Xem CPU quota/cpuset và throttling.
- Giảm concurrency hoặc allocation burst.
- Bảo đảm GC có CPU headroom.
- Điều chỉnh số worker chỉ sau khi đo và xác nhận CPU còn khả dụng.

## 5. Đọc GC log để xác định Full GC

Trên JDK 9 trở lên, dùng unified logging:

~~~shell
java -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Nếu cần thêm chi tiết, có thể dùng mức debug trong một khoảng điều tra có kiểm soát:

~~~shell
java -Xlog:gc*=debug,safepoint=debug:file=gc-debug.log:time,uptime,level,tags -jar service.jar
~~~

Tag và level hợp lệ phụ thuộc JDK. Kiểm tra:

~~~shell
java -Xlog:help
~~~

Không bật debug/trace lâu dài nếu chưa đánh giá log volume và overhead.

### 5.1. Ví dụ log minh họa

~~~text
[info][gc] GC(42) Pause Full (Allocation Failure) 7.8G->3.1G(8.0G) 2.450s
~~~

Đây là ví dụ rút gọn để minh họa cách đọc, không phải output cố định cho mọi collector/JDK.

Diễn giải:
- GC(42): định danh sự kiện trong log.
- Pause Full: event được ghi là Full GC pause.
- Allocation Failure: cause trực tiếp được báo.
- 7.8G: heap occupancy trước collection theo format ví dụ.
- 3.1G: occupancy sau collection.
- 8.0G: heap capacity/maximum được hiển thị trong ví dụ.
- 2.450s: thời lượng pause theo dòng log.

Heap giảm từ 7.8G xuống 3.1G cho thấy collector thu hồi được lượng đáng kể. Nhưng cần hỏi vì sao heap lại đạt 7.8G: allocation burst, live set lớn, heap sizing hay collector không theo kịp?

### 5.2. Full GC thu hồi rất ít memory

Ví dụ:

~~~text
[info][gc] GC(43) Pause Full (Allocation Failure) 7.9G->7.6G(8.0G) 3.100s
~~~

Nếu log thực tế có xu hướng tương tự qua nhiều lần, collector gần như không tìm thấy nhiều object chết. Các giả thuyết:
- Live set gần bằng heap capacity.
- Object graph bị giữ bởi cache/session/queue/static reference.
- Có memory leak.
- Heap max không đủ cho working set hợp lệ.
- Object promotion hoặc allocation pattern thay đổi.

Bước tiếp theo là heap dump và retained-object analysis, không phải chỉ tăng tần suất GC.

### 5.3. Full GC do explicit request

Ví dụ:

~~~text
[info][gc] GC(44) Pause Full (System.gc()) 4.2G->1.8G(8.0G) 1.900s
~~~

Cause chỉ ra explicit GC. Hãy tìm caller và xác định nó có cần thiết hay không. Nếu do thư viện, xem cấu hình hoặc phiên bản thư viện. Nếu do công cụ, kiểm tra thao tác chẩn đoán có chạy đúng thời điểm hay không.

### 5.4. G1 evacuation failure

Ví dụ minh họa:

~~~text
[info][gc] GC(45) To-space exhausted
[info][gc] GC(45) Pause Full (G1 Compaction Pause) 7.9G->4.0G(8.0G) 2.700s
~~~

Dòng To-space exhausted cho thấy G1 không có đủ vùng đích cho evacuation theo kế hoạch. Full GC compact heap có thể tạo lại vùng trống, nhưng nếu nguyên nhân là live set quá cao hoặc allocation vượt tốc độ thu gom, sự cố có thể lặp lại.

### 5.5. Không chỉ nhìn duration của Full GC

Cần đối chiếu:
- Pause time.
- Thời gian đạt safepoint.
- Concurrent phase duration.
- Heap occupancy trước/sau.
- Tần suất event.
- CPU và throttling.
- Request latency và timeout.

Một Full GC kéo dài 2 giây có thể là nguyên nhân trực tiếp của request pause. Nhưng một concurrent cycle kéo dài hàng chục giây có thể tạo allocation pressure dù pause ngắn. Cả hai đều cần được đánh giá theo workload.

## 6. Phân biệt GC pause với safepoint delay

GC pause và thời gian chờ đạt safepoint có liên quan nhưng không phải cùng một đại lượng.

Khi JVM cần stop-the-world:
1. JVM yêu cầu các Java threads đi tới safepoint.
2. Một số thread có thể mất thời gian để đạt safepoint.
3. Khi các thread đã dừng, VM thực hiện công việc GC.
4. JVM resume application threads.

Safepoint log có thể cho biết thời gian đồng bộ trước khi VM operation bắt đầu và thời gian operation chạy. Nếu tổng thời gian người dùng quan sát dài hơn phần GC work, cần xem cả safepoint synchronization và resume.

Bật log:

~~~shell
-Xlog:safepoint=info
~~~

Nếu Full GC pause dài, tách:
- Thời gian VM yêu cầu thread dừng.
- Thời gian thread thực sự đạt safepoint.
- Thời gian GC operation.
- Thời gian resume.

Thread chạy native code hoặc code có safepoint polling thưa có thể ảnh hưởng thời gian đạt safepoint. Không quy mọi độ trễ tới thuật toán GC.

## 7. Kết hợp JFR và metrics

JFR giúp ghép GC events với CPU, allocation, thread và latency timeline.

Bắt đầu recording:

~~~shell
jcmd <pid> JFR.start name=full-gc-analysis settings=profile duration=180s filename=full-gc-analysis.jfr
~~~

Đọc summary và metadata:

~~~shell
jfr summary full-gc-analysis.jfr
jfr metadata full-gc-analysis.jfr
~~~

In các event GC có sẵn trong recording:

~~~shell
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCPhaseConcurrent full-gc-analysis.jfr
~~~

Tên event và cấu hình mặc định phụ thuộc JDK/settings. Kiểm tra metadata trước khi lọc.

Metrics cần ghép:
- Heap used/committed/max.
- Old generation occupancy hoặc old regions.
- Allocation rate.
- Live set sau collection.
- GC pause và concurrent cycle duration.
- CPU usage, throttling và GC worker activity.
- Request p95/p99/p999.
- Timeout, retry và error rate.
- Metaspace và direct-buffer usage nếu process memory tăng.

JFR không tự chỉ ra root cause của mọi Full GC. Dùng nó để xây dựng timeline, sau đó chọn heap dump, class-loader stats hoặc native-memory diagnostics theo giả thuyết.

## 8. Khi nào cần heap dump?

Heap dump hữu ích khi Full GC thu hồi ít memory hoặc post-GC live set tăng qua nhiều chu kỳ. Phân tích:
- Dominator tree.
- Retained heap.
- Path to GC Roots.
- Cache, queue, session và static collections.
- ThreadLocal và executor task.
- Object graph giữ dữ liệu lâu hơn dự kiến.

Tạo heap dump có thể gây pause, tốn dung lượng và chứa dữ liệu nhạy cảm. Thực hiện có kiểm soát, bảo vệ file và tránh tạo dump lặp lại không cần thiết trên production.

Nếu nghi ngờ class loader leak, cần xem class loader statistics và Metaspace/NMT vì heap dump không chứa toàn bộ native class metadata.

## 9. Chẩn đoán theo collector

### 9.1. Serial hoặc Parallel: Full GC lặp lại

Quy trình:
1. Xác nhận collector và JDK.
2. Đọc cause: Allocation Failure hay System.gc().
3. So sánh occupancy trước/sau.
4. Nếu post-GC occupancy cao, lấy heap dump và tìm retained objects.
5. Nếu post-GC occupancy thấp nhưng Full GC quay lại nhanh, đo allocation rate và promotion pressure.
6. Kiểm tra heap sizing, CPU và workload.
7. Benchmark một thay đổi mỗi lần.

### 9.2. G1: To-space exhausted hoặc evacuation failure

Quy trình:
1. Xác nhận event trước Full GC là young/mixed evacuation pause.
2. Tìm To-space exhausted/Evacuation Failure trong log.
3. Kiểm tra heap occupancy và old regions.
4. Kiểm tra concurrent marking có bắt đầu đủ sớm không.
5. Đo humongous allocation và region pressure.
6. Kiểm tra CPU throttling và GC worker utilization.
7. Đánh giá heap headroom, live set và allocation rate.
8. Chỉ sau đó mới thử thay đổi G1 reserve/marking thresholds hoặc heap size.

Không dùng G1ReservePercent như một cách sửa chung. Reserve cao hơn có thể giảm rủi ro evacuation failure nhưng làm giảm vùng heap khả dụng cho ứng dụng. Mọi tuning phải dựa trên log và benchmark.

### 9.3. CMS cũ: Concurrent Mode Failure

Quy trình:
1. Xác nhận runtime thực sự còn dùng CMS.
2. Tìm Concurrent Mode Failure hoặc Promotion Failure.
3. Kiểm tra old generation occupancy, fragmentation và promotion rate.
4. Xem CMS cycle bắt đầu khi old generation còn bao nhiêu headroom.
5. Kiểm tra allocation rate và CPU.
6. Lập kế hoạch nâng cấp khỏi CMS vì collector đã bị loại bỏ khỏi JDK 14 trở lên.

### 9.4. ZGC: concurrent cycle kéo dài hoặc allocation stall

Quy trình:
1. Xác định young/old cycle và generation.
2. Đọc pause phases riêng với concurrent phases.
3. Đo allocation rate và live set.
4. Kiểm tra CPU headroom/throttling.
5. Xem heap còn đủ chỗ cho relocation và allocation không.
6. Đối chiếu JFR với latency và error rate.
7. Không gắn nhãn mọi cycle là Full GC STW.

### 9.5. Shenandoah: degenerated hoặc Full GC fallback

Quy trình:
1. Phân biệt concurrent cycle, degenerated GC và Full GC.
2. Đọc cause và phase mà collector phải chuyển sang STW.
3. Đo allocation rate, heap headroom và CPU.
4. Kiểm tra live set, evacuation progress và pacing.
5. Nếu fallback lặp lại, xem lại heap sizing, workload và JDK/vendor build.
6. Benchmark thay đổi trước khi triển khai rộng.

## 10. Ma trận nguyên nhân và biện pháp

| Bằng chứng | Giả thuyết ưu tiên | Hành động điều tra/khắc phục |
|---|---|---|
| Full GC do System.gc() | Explicit GC từ app/library/tool | Tìm caller; cân nhắc cấu hình explicit-GC sau khi hiểu semantics |
| Full GC do Allocation Failure, post-GC heap thấp | Allocation burst hoặc heap headroom thiếu | Đo allocation rate, batch size, concurrency và heap |
| Full GC do Allocation Failure, post-GC heap vẫn cao | Live set lớn hoặc leak | Heap dump, dominator tree, GC roots |
| G1 To-space exhausted | Không đủ evacuation destination | Kiểm tra live set, reserve, marking timing, CPU và heap headroom |
| G1 humongous pressure | Object lớn/region fragmentation | Đo object size, humongous regions và payload strategy |
| CMS Concurrent Mode Failure | Concurrent cycle không theo kịp | Kiểm tra old-gen headroom, allocation, CPU; lên kế hoạch migration |
| Shenandoah degenerated lặp lại | Concurrent work không hoàn tất | Kiểm tra CPU, allocation rate, headroom và live set |
| Metaspace tăng cùng class count | Dynamic class loading hoặc loader leak | ClassLoadingMXBean, classloader stats, NMT và heap dump |
| CPU throttling tăng trong concurrent cycle | GC thiếu CPU | Điều chỉnh quota/concurrency sau khi đo |
| Heap used thấp nhưng container OOM | Native/off-heap pressure | NMT, direct/mapped pools, RSS và cgroup metrics |

## 11. Những cách xử lý dễ gây tác dụng ngược

### 11.1. Chỉ tăng -Xmx

Tăng heap có thể giúp nếu working set hợp lệ lớn hơn cấu hình hiện tại và container còn đủ memory. Nhưng nó không sửa:
- Object retention leak.
- Allocation rate quá cao.
- Explicit GC liên tục.
- Native memory exhaustion.
- CPU starvation.
- Evacuation/fragmentation do workload.

Tăng -Xmx cũng có thể làm process vượt container limit khi cộng heap với metaspace, thread stacks, direct buffers và native libraries.

### 11.2. Tắt explicit GC mà không tìm caller

DisableExplicitGC có thể bỏ qua yêu cầu System.gc() nhưng không ngăn GC do allocation pressure. Nếu một thư viện gọi explicit GC để giải phóng resource theo giả định riêng, tắt nó có thể làm lộ vấn đề khác. Tìm caller trước.

### 11.3. Tăng số GC worker vô điều kiện

Nhiều worker hơn có thể tăng throughput GC khi CPU còn headroom. Nhưng nếu container đã bị throttling, tăng worker có thể làm application và GC cạnh tranh CPU nhiều hơn, khiến tail latency xấu đi.

### 11.4. Chuyển collector mà không giữ workload cố định

So sánh G1 và ZGC bằng các lần chạy có heap, CPU quota, traffic và downstream khác nhau không tạo ra kết luận đáng tin. Giữ cùng điều kiện, đo throughput, latency, allocation, pause và CPU.

## 12. Ví dụ điều tra thực tế

### 12.1. G1 Full GC sau giờ cao điểm

Tình huống:
- Young GC tăng tần suất khi traffic lên.
- Mixed collections thu hồi ít old regions.
- Log ghi To-space exhausted.
- Sau đó xuất hiện Full GC STW.
- Post-GC heap giảm đáng kể nhưng traffic vẫn cao.

Giả thuyết:
- Allocation burst và old live set khiến G1 thiếu evacuation headroom.
- Concurrent marking hoặc mixed collection không thu hồi đủ nhanh.
- CPU quota có thể làm concurrent work chậm.

Kiểm tra:
1. So sánh allocation rate và CPU throttling.
2. Xem humongous region occupancy.
3. Kiểm tra thời điểm concurrent mark bắt đầu.
4. So sánh live set sau Full GC với baseline.
5. Thử giảm concurrency/batch hoặc tăng heap trong ngân sách container.
6. Đo lại cùng tải.

### 12.2. Parallel Full GC sau mỗi vài phút

Tình huống:
- Cause là Allocation Failure.
- Full GC pause dài.
- Heap giảm từ gần max xuống thấp hơn đáng kể.
- Sau vài phút lại lặp lại.

Giả thuyết:
- Allocation rate cao, old-generation capacity hoặc heap sizing chưa phù hợp.
- Có thể workload tạo nhiều object tạm nhưng không nhất thiết leak.

Kiểm tra:
1. JFR allocation profile.
2. Young GC frequency và promotion.
3. Heap occupancy sau mỗi Full GC.
4. Throughput và CPU.
5. Giảm object churn hoặc điều chỉnh heap/collector sau benchmark.

### 12.3. Full GC thu hồi gần như không có gì

Tình huống:
- Heap gần max.
- Full GC pause vài giây.
- Post-GC occupancy chỉ giảm nhẹ.
- Loaded object count hoặc retained heap tiếp tục tăng.

Giả thuyết:
- Live set gần bằng heap max.
- Cache/session/queue giữ dữ liệu.
- Có memory leak hoặc workload hợp lệ cần heap lớn hơn.

Kiểm tra:
1. Heap dump.
2. Dominator tree và Path to GC Roots.
3. Cache eviction, session expiration và queue backlog.
4. So sánh dump ở hai thời điểm.
5. Sửa retention trước khi tăng heap.

### 12.4. Full GC xuất hiện khi heap còn thấp

Tình huống:
- Heap occupancy chưa cao.
- Cause là System.gc().
- Full GC gây pause lớn.

Giả thuyết:
- Explicit GC từ library, framework, tool hoặc code nghiệp vụ.

Kiểm tra:
1. JFR và log quanh thời điểm.
2. Tìm System.gc()/Runtime.gc() trong code/dependency.
3. Kiểm tra công cụ monitoring hoặc heap inspection.
4. Xác định có thể thay bằng lifecycle resource rõ ràng hay không.
5. Chỉ điều chỉnh explicit-GC policy sau khi xác minh.

## 13. Quy trình đánh giá Full GC từ đầu tới cuối

1. **Xác định runtime:** JDK vendor/version/build, collector, flags, heap max và container limits.
2. **Xác định event:** Full GC, young/mixed pause, concurrent cycle, degenerated GC hay explicit GC.
3. **Đọc cause:** Allocation Failure, System.gc(), evacuation failure hoặc cause khác.
4. **Đo pause:** duration, safepoint synchronization và VM operation time.
5. **So sánh heap:** occupancy trước/sau, live set và tốc độ tăng trở lại.
6. **Xem lịch sử:** tần suất Full GC và quan hệ với traffic/deploy/batch.
7. **Ghép JFR:** allocation, GC phases, CPU, thread, I/O và monitor contention.
8. **Kiểm tra CPU:** quota, throttling và GC worker activity.
9. **Chọn công cụ tiếp theo:** heap dump cho retention; classloader stats cho Metaspace; NMT/RSS cho native memory.
10. **Đặt giả thuyết theo collector:** G1 evacuation, CMS concurrent failure, Shenandoah degenerated, ZGC allocation pressure hoặc Serial/Parallel old-gen pressure.
11. **Thay đổi một yếu tố:** heap, workload, concurrency, resource lifecycle hoặc collector flag.
12. **Benchmark lại:** cùng workload và điều kiện, đo throughput, p95/p99/p999, CPU, heap và GC.
13. **Xác minh dài hạn:** Full GC frequency và post-GC live set có ổn định qua giờ cao điểm hay không.
14. **Lưu bằng chứng:** GC logs, JFR, heap dump/NMT khi cần và cấu hình runtime.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi collector có cùng định nghĩa Full GC | Tên event và semantics phụ thuộc collector/JDK |
| G1 Mixed GC là Full GC | Mixed GC thu young và một phần old regions; Full GC là fallback toàn cục |
| ZGC concurrent cycle là Full GC STW | ZGC làm phần lớn công việc concurrent; đọc phase và pause riêng |
| Shenandoah degenerated GC luôn là Full GC | Degenerated GC là một dạng fallback STW; Full GC là đường fallback khác |
| Cause Allocation Failure chứng minh heap quá nhỏ | Nó là trigger trực tiếp; cần phân tích live set, allocation, CPU và headroom |
| System.gc() là nguyên nhân duy nhất | Full GC có thể do allocation/evacuation/old-gen pressure |
| Metadata GC Threshold luôn gây Full GC | Nó kích hoạt xử lý metadata/class unloading, không tự động là Full GC |
| Full GC luôn giải quyết memory leak | GC không thu hồi object còn reachable |
| Post-GC heap giảm mạnh nghĩa là không có vấn đề | Allocation burst vẫn có thể làm Full GC lặp lại |
| Post-GC heap cao chắc chắn là leak | Có thể là working set hợp lệ hoặc heap max quá nhỏ; cần heap dump và nghiệp vụ |
| Pause duration bằng toàn bộ request latency | Safepoint, scheduling, I/O và downstream cũng ảnh hưởng latency |
| Tăng -Xmx luôn sửa Full GC | Không sửa retention, native pressure, CPU starvation hoặc explicit GC |
| Tăng GC worker luôn tốt | Worker nhiều hơn có thể làm CPU contention tăng |
| DisableExplicitGC ngăn mọi Full GC | Nó chỉ tác động explicit requests, không ngăn GC do JVM tự kích hoạt |
| CMS tuning áp dụng cho G1/ZGC | CMS đã bị loại bỏ; từng collector có cơ chế và flags riêng |

## 15. Ghi nhớ

- Full GC thường là collection phạm vi rộng hoặc fallback toàn cục, nhưng semantics phụ thuộc collector và JDK.
- Serial/Parallel thường có STW mark-compact Full GC; Parallel dùng nhiều GC worker.
- G1 Mixed GC là hoạt động bình thường sau concurrent marking; G1 Full GC là fallback STW parallel compaction.
- G1 To-space exhausted/Evacuation Failure gợi ý thiếu vùng đích để copy object sống.
- CMS đã bị loại bỏ từ JDK 14; Concurrent Mode Failure và Promotion Failure là dấu hiệu lịch sử của CMS fallback.
- ZGC thực hiện phần lớn công việc concurrent; phân tích generation, cycle và pause thay vì tìm một Full GC STW truyền thống.
- Shenandoah phân biệt concurrent cycle, degenerated GC và Full GC fallback.
- Cause như Allocation Failure hoặc System.gc() là trigger trực tiếp, chưa phải root cause.
- Đọc occupancy trước/sau để phân biệt live set cao với allocation burst.
- Dùng GC unified logging và safepoint logging để tách GC work khỏi thời gian đạt safepoint.
- Ghép JFR với CPU, allocation, thread và latency; dùng heap dump khi cần tìm object retention.
- Không tăng -Xmx, tắt explicit GC hoặc tăng worker khi chưa xác định cause và memory/CPU budget.
- Đánh giá bằng cùng workload, đo pause, throughput, tail latency, live set, CPU và tần suất Full GC.

Khi thấy Full GC, hãy xác định collector trước, sau đó đọc cause và hiệu quả thu hồi. Một Full GC do explicit request cần tìm caller; một G1 Full GC sau To-space exhausted cần xem evacuation headroom; một CMS Concurrent Mode Failure cần xem old-generation pressure; còn ZGC và Shenandoah cần được phân tích theo concurrent/degenerated phases của chúng. Chỉ khi nối được event với heap, CPU và workload mới có thể chọn biện pháp sửa đúng.

## Tài liệu tham khảo

- Java Garbage Collection Tuning Guide: https://docs.oracle.com/en/java/javase/24/gctuning/
- HotSpot Unified Logging: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- JEP 307 — Parallel Full GC for G1: https://openjdk.org/jeps/307
- JEP 291 — Deprecate the Concurrent Mark Sweep (CMS) Garbage Collector: https://openjdk.org/jeps/291
- JEP 363 — Remove the Concurrent Mark Sweep (CMS) Garbage Collector: https://openjdk.org/jeps/363
- JFR API documentation: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html

