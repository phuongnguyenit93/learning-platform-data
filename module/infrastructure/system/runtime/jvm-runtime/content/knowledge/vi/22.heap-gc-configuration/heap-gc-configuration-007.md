# Phân biệt các pha GC, nguyên nhân kích hoạt và phần bộ nhớ sau thu gom

Garbage Collection (GC) không phải một thao tác đơn lẻ luôn chạy theo cùng một trình tự. Một lần thu gom có thể gồm nhiều pha như xác định object còn reachable, xử lý reference, di chuyển object sống, cập nhật reference, thu hồi vùng nhớ và hoàn tất metadata. Một số pha dừng các Java threads tại safepoint; một số pha chạy đồng thời với ứng dụng. Tên pha, cách ghép pha và mức độ concurrent phụ thuộc collector và phiên bản JDK.

Để chẩn đoán GC đúng, cần tách ba câu hỏi:

1. **Pha nào đang diễn ra?** Ví dụ marking, evacuation, compaction, sweeping hoặc reference processing.
2. **Điều gì kích hoạt collection?** Ví dụ Eden đầy, allocation không có vùng phù hợp, ngưỡng occupancy, metadata pressure, yêu cầu explicit GC hoặc periodic policy.
3. **Sau collection còn bao nhiêu bộ nhớ?** Cần phân biệt heap used, live objects, committed, reserved, vùng trống và memory đã trả lại hệ điều hành.

Một dòng log như 512M->180M(1024M) cho biết heap usage được báo cáo giảm sau collection trong một capacity nhất định. Nó không có nghĩa JVM chỉ còn 180 MB RAM, cũng không chứng minh toàn bộ 180 MB là live set chính xác trong mọi collector/phase. Cần đọc cùng collection cause, loại pause, phase details, heap region summary và metrics của ứng dụng.

Bài học thuộc chương **Heap và cấu hình GC** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi, mô hình bộ nhớ và GC đến cơ chế luồng và quản lý tài nguyên; bài này tập trung vào cách hiểu pha GC, trigger và số liệu bộ nhớ sau thu gom để giải thích pause, allocation pressure và xu hướng heap.

Sau bài học, bạn có thể:

- Phân biệt marking, reference processing, evacuation/copying, compaction, sweeping và cleanup.
- Nhận biết pha stop-the-world (STW) và pha concurrent.
- Giải thích các trigger phổ biến như Eden exhaustion, allocation failure, occupancy threshold, metadata pressure, humongous allocation và explicit GC.
- Phân biệt trigger/cause với loại collection và các pha thực thi.
- Đọc các collection labels thường gặp trong GC logs của Serial, Parallel và G1.
- Hiểu ở mức khái niệm các pha concurrent của ZGC và Shenandoah.
- Diễn giải heap before/after, live set, used, committed, reserved và reclaimed memory.
- Giải thích vì sao heap usage sau GC không về 0 và vì sao committed memory có thể không giảm.
- Ghép GC log, safepoint log, JFR và application metrics để điều tra.
- Xây dựng giả thuyết có thể kiểm chứng thay vì kết luận từ một dòng log.

## 1. GC làm gì với object?

GC xác định vùng nhớ của object không còn cần thiết theo reachability rules của Java, rồi thu hồi hoặc tái sử dụng vùng nhớ đó. Một object được xem là reachable nếu có đường tham chiếu từ một GC root thông qua các reference mà collector xem là giữ sống.

Các GC roots thường gồm:

- Reference trong Java thread stacks và registers.
- Static references và class-related roots.
- JNI global references và một số native handles.
- Các VM-internal roots khác.

Collector không cần giữ object chỉ vì object từng được tạo. Nếu không còn đường tham chiếu hợp lệ từ roots, object có thể được thu hồi trong collection phù hợp. Ngược lại, object vẫn được giữ nếu còn reachable qua cache, static field, queue, listener, ThreadLocal, session hoặc object graph khác.

### 1.1. Ba việc khác nhau

- **Xác định object sống:** tìm object reachable và xác định object nào có thể thu hồi.
- **Thu hồi vùng nhớ:** đánh dấu vùng trống, sweep hoặc tái sử dụng region.
- **Di chuyển object:** copy object sống sang vị trí mới để thu hồi vùng nguồn, giảm fragmentation hoặc compact heap.

Không phải mọi collector đều di chuyển object trong mọi collection. Mark-sweep có thể thu hồi vùng chết mà không di chuyển object sống; copying/evacuation collector di chuyển object sống; compacting collector di chuyển object để gom vùng trống.

## 2. Các pha GC thường gặp

Tên và ranh giới pha thay đổi theo collector. Các khái niệm sau là mô hình chung để đọc log, không phải checklist bắt buộc xuất hiện nguyên vẹn trong mọi GC event.

| Pha | Mục đích | Hoạt động có thể gặp |
|---|---|---|
| Root scanning | Tìm các điểm bắt đầu reachable. | Quét thread stacks, registers, static/JNI roots. |
| Marking | Đánh dấu object còn sống. | Duyệt object graph, ghi nhận reference edges. |
| Reference processing | Xử lý Soft/Weak/Final/Phantom references. | Phát hiện reference đặc biệt và enqueue/clear theo semantics. |
| Evacuation/copying | Di chuyển object sống khỏi vùng nguồn. | Copy object sang Survivor/region đích và cập nhật reference. |
| Compaction | Gom object sống để tạo vùng trống liên tục hơn. | Di chuyển object và cập nhật địa chỉ/reference. |
| Sweeping | Thu hồi vùng của object chết. | Duyệt marking metadata và đưa vùng trống vào free lists/structures. |
| Cleanup/rebuild metadata | Hoàn tất bookkeeping. | Cập nhật region state, remembered sets, free lists hoặc counters. |

### 2.1. Root scanning

Collector cần biết những reference nào có thể giữ object sống. Một số root scanning cần phối hợp tại safepoint; một số collector dùng concurrent stack processing hoặc kỹ thuật khác để giảm thời gian dừng. Chi tiết phụ thuộc collector và JDK.

Root scanning dài có thể xuất hiện khi có nhiều thread stacks, nhiều roots hoặc nhiều cấu trúc VM cần duyệt. Số thread lớn có thể ảnh hưởng chi phí root processing nhưng không phải nguyên nhân duy nhất.

### 2.2. Marking

Marking duyệt object graph từ roots để đánh dấu object reachable. Với tracing collectors, collector thường duyệt reference từ object sống sang object khác và ghi nhận trạng thái sống trong bitmap/metadata.

Marking có thể:

- Chạy trong STW pause, như một phần của một số young/full collections.
- Chạy concurrent trong khi ứng dụng tiếp tục thực thi.
- Có các pha STW ngắn để khởi tạo hoặc hoàn tất concurrent marking.

Concurrent marking cần xử lý việc ứng dụng tiếp tục thay đổi object graph trong lúc GC chạy. Write barriers, remembered sets, snapshot-at-the-beginning hoặc các cơ chế tương tự giúp collector giữ tính đúng đắn. Không phải mọi collector dùng cùng thuật toán.

### 2.3. Reference processing

Java có các loại reference đặc biệt như SoftReference, WeakReference, FinalReference và PhantomReference. Collector có thể cần xử lý chúng sau hoặc trong quá trình xác định object sống.

Reference processing có thể làm tăng thời gian collection nếu ứng dụng tạo nhiều reference objects, có nhiều referents cần kiểm tra hoặc có finalization/cleanup work. Việc xử lý reference không đồng nghĩa tất cả object được refer đến sẽ bị thu hồi ngay; semantics phụ thuộc loại reference và trạng thái reachability.

### 2.4. Evacuation và copying

Evacuation copy các object còn sống khỏi vùng được thu gom sang vùng đích. Ví dụ, young collector có thể copy object sống từ Eden và Survivor From sang Survivor To hoặc promote sang Old.

Evacuation cost phụ thuộc:

- Số lượng và tổng kích thước object sống cần copy.
- Số reference cần quét/cập nhật.
- Memory bandwidth và locality.
- Số worker GC và mức song song.
- Khả năng có đủ vùng đích.

Nếu tỷ lệ object sống cao, collector phải copy nhiều dữ liệu hơn và lợi ích của young collection giảm. Nếu không đủ vùng đích, một số collector có thể gặp evacuation failure hoặc phải dùng đường xử lý chậm hơn.

### 2.5. Compaction

Compaction di chuyển object sống để gom vùng trống, giảm fragmentation và tạo khả năng cấp phát object lớn hơn. Compaction có thể tốn chi phí vì phải di chuyển dữ liệu và cập nhật reference.

Full GC của một số collectors có thể mark-compact. Các collectors khác dùng evacuation/region relocation hoặc concurrent relocation. Không nên suy ra “Full GC luôn là một pha compact duy nhất”; hãy đọc collector-specific phases.

### 2.6. Sweeping

Sweeping duyệt metadata đã đánh dấu để xác định vùng object chết và đưa các vùng đó vào cấu trúc quản lý free memory. Mark-sweep có thể giữ vị trí object sống ổn định nhưng dễ tạo fragmentation hơn nếu không có compaction.

### 2.7. Cleanup và cập nhật metadata

Sau khi xử lý object, collector có thể cập nhật free lists, region states, remembered sets, mark bitmaps, occupancy counters và các cấu trúc nội bộ. Một số cleanup diễn ra trong STW; một số diễn ra concurrent hoặc lazy.

## 3. Stop-the-world và concurrent phases

**Stop-the-world (STW)** là khoảng thời gian các Java application threads bị dừng tại safepoint để VM thực hiện một operation cần trạng thái nhất quán. Một số GC phases diễn ra trong STW; các collector concurrent cố gắng chuyển nhiều công việc ra ngoài pause nhưng vẫn có thể cần những pause ngắn.

**Concurrent phase** chạy song song với application threads. Nó giảm lượng công việc phải thực hiện trong một pause, nhưng vẫn tiêu thụ CPU, memory bandwidth và có thể ảnh hưởng throughput/latency.

| Thuộc tính | STW phase | Concurrent phase |
|---|---|---|
| Application threads | Dừng tại safepoint trong khoảng phase/pause. | Có thể tiếp tục chạy. |
| CPU usage | GC workers sử dụng CPU trong lúc ứng dụng dừng. | GC và ứng dụng tranh CPU. |
| Latency | Trực tiếp tạo pause cho request đang chạy trên các threads bị dừng. | Có thể ảnh hưởng gián tiếp qua CPU contention và memory bandwidth. |
| Đồng bộ object graph | Dễ có snapshot nhất quán hơn trong pause. | Cần barriers/handshakes/metadata để theo dõi thay đổi đồng thời. |
| Log | Có thể có nhãn Pause/At Safepoint. | Có thể có nhãn Concurrent hoặc phase start/end. |

### 3.1. Pause time không bằng toàn bộ thời gian GC

Một concurrent cycle có thể kéo dài hàng giây nhưng chỉ có vài STW pauses ngắn. Tổng thời gian cycle và tổng pause time là hai đại lượng khác nhau.

Ngược lại, một pause có thể bao gồm nhiều sub-phases. Để hiểu pause dài, xem phase breakdown và safepoint synchronization. Đừng chỉ đo thời gian từ dòng bắt đầu cycle đến dòng kết thúc cycle rồi gọi toàn bộ là application pause.

### 3.2. Safepoint synchronization và GC work

Một pause dài có thể gồm:

- Thời gian chờ các Java threads đến safepoint.
- Thời gian VM operation/GC thực hiện công việc.
- Các pha cleanup hoặc bookkeeping liên quan.

Nếu safepoint synchronization dài nhưng GC work ngắn, cần tìm thread đến safepoint chậm. Nếu synchronization ngắn nhưng GC phase dài, tập trung vào marking/evacuation/reference processing/compaction hoặc memory pressure.

## 4. Các loại collection thường gặp

Các tên collection không hoàn toàn thống nhất giữa collectors. Dưới đây là cách hiểu khái quát:

| Loại | Phạm vi điển hình | Mục tiêu |
|---|---|---|
| Young collection | Eden/Survivor hoặc young regions | Thu hồi object chết trẻ và giữ/promote object sống. |
| Old collection | Old generation/old regions | Thu hồi object chết sống lâu hoặc vùng old được chọn. |
| Mixed collection | Young cùng một tập old regions | Thu gom young và một phần old regions theo policy. |
| Full GC | Heap rộng/toàn heap theo collector | Xử lý áp lực heap sâu hơn; có thể mark, sweep, compact hoặc relocation. |
| Concurrent cycle | Các pha concurrent của collector | Xác định live set và/hoặc di chuyển vùng nhớ với ít STW hơn. |

### 4.1. Young collection

Trong generational collectors, young collection thường xảy ra khi Eden hoặc young allocation regions không còn đủ chỗ cho allocation tiếp theo. Collector xác định object sống, thu hồi vùng chết và copy object sống sang Survivor/Old.

Young collection thường có pause ngắn hơn full collection, nhưng không bảo đảm luôn nhanh. Nếu survivor rate cao, object graph lớn hoặc root scanning tốn kém, young pause vẫn có thể dài.

### 4.2. Mixed collection trong G1

G1 chia heap thành regions. Sau concurrent marking cycle, G1 có thể thực hiện mixed collections: thu gom các young regions và một tập old regions được chọn theo chính sách. Mixed collection không có nghĩa thu gom toàn bộ Old generation.

G1 có thể thực hiện nhiều mixed pauses để thu hồi các old regions có lợi ích phù hợp với pause target. Cách chọn region phụ thuộc live data, remembered sets, collection set và các heuristics.

### 4.3. Full GC

Full GC thường là sự kiện cần điều tra kỹ vì có thể gây pause lớn và xử lý phạm vi heap rộng. Nhưng không phải mọi Full GC đều có cùng trigger hoặc thuật toán. Một số có thể được yêu cầu explicit; một số do allocation/evacuation pressure; một số do collector fallback hoặc metadata pressure.

Không kết luận “memory leak” chỉ vì có Full GC. Hãy xem cause, heap before/after, old occupancy, allocation rate và live set qua nhiều chu kỳ.

## 5. Nguyên nhân kích hoạt GC (trigger/cause)

Trigger là điều kiện khiến collector bắt đầu một collection hoặc một cycle. Cause là nhãn/giải thích mà JVM ghi cho sự kiện đó. Trigger và loại collection liên quan nhưng không đồng nghĩa: cùng một loại young pause có thể xuất hiện vì allocation pressure khác nhau, và một trigger có thể khởi động concurrent cycle trước khi có pause.

### 5.1. Eden/young generation đầy

Đường allocation thường cấp phát object mới ở Eden/young region. Khi không còn đủ không gian phù hợp, JVM có thể kích hoạt young collection để thu hồi object chết và tạo chỗ cho allocation tiếp theo.

Đây là trigger bình thường trong generational GC. Tần suất young GC cao có thể phản ánh allocation rate cao, young generation nhỏ hoặc workload tạo nhiều object ngắn hạn; tự nó không chứng minh GC có vấn đề.

### 5.2. Allocation failure hoặc không tìm được vùng phù hợp

Allocation failure có thể xảy ra khi JVM không tìm được vùng phù hợp cho object mới hoặc không thể hoàn tất allocation theo đường nhanh. Collector có thể thử collection, evacuation, expand committed heap nếu còn headroom hoặc chuyển sang một đường xử lý khác.

Allocation failure không nhất thiết đồng nghĩa Java heap đã chạm -Xmx; fragmentation, contiguous-region requirements hoặc collector-specific constraints cũng có thể quan trọng.

### 5.3. Heap occupancy threshold và concurrent cycle trigger

Một số collectors bắt đầu concurrent marking khi heap/old occupancy hoặc dự báo allocation đạt ngưỡng. Mục tiêu là bắt đầu thu gom đủ sớm để reclaim memory trước khi allocation pressure trở nên nghiêm trọng.

G1 dùng Initiating Heap Occupancy Percent (IHOP) như một phần heuristic để quyết định khi nào bắt đầu marking cycle. Adaptive IHOP có thể điều chỉnh ngưỡng dựa trên observed behavior. Các collectors khác dùng trigger/heuristics riêng.

Ngưỡng bắt đầu cycle không phải ngưỡng bảo đảm heap đã đầy. Nó là tín hiệu dự báo/điều khiển để GC có thời gian xử lý concurrent work.

### 5.4. Humongous allocation và thiếu region phù hợp

Với G1, object có kích thước từ khoảng một nửa region trở lên được xử lý như humongous object và chiếm một hoặc nhiều humongous regions theo quy tắc của G1. Allocation có thể cần vùng liên tiếp phù hợp; nếu không có đủ regions thích hợp, G1 có thể kích hoạt collection sớm.

Humongous allocation pressure là đặc điểm cần xem theo region size, object size và JDK. Không áp dụng thuật ngữ này cho mọi collector.

### 5.5. Metadata/metaspace pressure

Class loading tiêu thụ metaspace. Khi metaspace gặp ngưỡng/áp lực cấp phát, JVM có thể kích hoạt GC để thử unload class loaders/classes không còn reachable và thu hồi metadata.

Một log cause có thể chứa Metadata GC Threshold hoặc tên tương tự tùy JDK. Nếu collection không thu hồi đủ metadata, ứng dụng có thể gặp metaspace exhaustion/OutOfMemoryError.

Kiểm tra class loading/unloading, class loader lifecycle, metaspace usage và các references giữ class loader sống.

### 5.6. Explicit GC request

Ứng dụng hoặc công cụ có thể yêu cầu GC qua System.gc(), Runtime.gc() hoặc diagnostic operation. JVM có thể xử lý yêu cầu theo collector policy; flag -XX:+DisableExplicitGC có thể bỏ qua một số explicit requests trên HotSpot.

Không nên dùng System.gc() như cách quản lý memory thường xuyên. Explicit GC có thể tạo pause hoặc cycle không mong muốn, nhưng hiệu ứng phụ thuộc collector và cấu hình.

### 5.7. Periodic GC

Một số collectors có periodic GC policy, ví dụ G1 có cơ chế periodic collection khi ứng dụng ít hoạt động trong điều kiện phù hợp và được cấu hình. Mục đích có thể là trả memory hoặc xử lý housekeeping khi idle.

Periodic GC không nhất thiết được kích hoạt bởi allocation failure. Cần phân biệt cause trong log với GC do allocation pressure.

### 5.8. Ergonomics và collector policy

JVM có thể tự điều chỉnh young/old sizing, worker count, concurrent cycle threshold và các tham số khác dựa trên pause target, throughput goal, heap headroom và observed workload. Các quyết định này được gọi chung là ergonomics.

Một GC event xuất hiện không nhất thiết do ứng dụng gọi trực tiếp; nó có thể là kết quả của policy/heuristics runtime.

## 6. Đọc cause và loại collection riêng biệt

Một nhãn log có thể kết hợp loại pause và cause. Ví dụ minh họa:

~~~text
Pause Young (Normal) (G1 Evacuation Pause)
Pause Young (Concurrent Start) (G1 Humongous Allocation)
Pause Full (System.gc())
Pause Full (Metadata GC Threshold)
~~~

Đây là các dạng nhãn minh họa; wording và format có thể khác theo JDK. Hãy đọc cả record và collection context.

| Nhãn/cause minh họa | Điều cần hiểu |
|---|---|
| Allocation Failure | Allocation không thể tiếp tục theo đường hiện tại; collector cần reclaim/expand/fallback. |
| G1 Evacuation Pause | Một pause G1 thực hiện evacuation; không tự nói đầy đủ nguyên nhân ban đầu của cycle. |
| G1 Humongous Allocation | Allocation humongous là yếu tố khiến G1 cần collection/space recovery. |
| System.gc() | Có explicit GC request; cần xác định caller hoặc tool phát yêu cầu. |
| Metadata GC Threshold | Metaspace/class metadata pressure dẫn đến GC attempt. |
| G1 Periodic Collection | Periodic policy kích hoạt collection, thường liên quan idle/periodic behavior. |

Cause label là bằng chứng quan trọng nhưng không phải toàn bộ giải thích. Cần xem heap state trước collection, phase timing và kết quả sau collection.

## 7. Collector khác nhau có phase model khác nhau

### 7.1. Serial GC

Serial GC dùng một GC worker chính và thường thực hiện các collection theo STW. Young collection thường dùng copying; old/full collection có thể mark-compact.

Log có thể ghi pause đơn giản và heap before/after. Phase breakdown chi tiết phụ thuộc log tags/level và JDK.

### 7.2. Parallel GC

Parallel GC dùng nhiều worker để tăng throughput trong các pha GC. Nhiều collection vẫn STW; số worker và phase costs phụ thuộc CPU availability, heap size và workload.

Một pause dài có thể do marking/compaction, object graph lớn, promotion pressure hoặc CPU throttling. Tăng worker count không nhất thiết cải thiện nếu CPU quota đã bị giới hạn hoặc memory bandwidth là bottleneck.

### 7.3. G1

G1 là region-based generational collector. Các event thường gặp:

- Young-only evacuation pauses.
- Concurrent marking cycle với các pha STW ngắn và pha concurrent.
- Mixed collections thu gom young cùng một tập old regions.
- Full GC/fallback trong một số tình huống áp lực.

G1 có thể phát log về Concurrent Mark, Pause Remark, Pause Cleanup, Evacuation, Humongous Allocation và region counts. Cần ghép các record cùng cycle/GC id.

### 7.4. ZGC và Shenandoah

ZGC và Shenandoah hướng tới pause ngắn bằng cách chuyển nhiều công việc marking/relocation ra concurrent phases và dùng barriers/metadata để quản lý object references khi ứng dụng tiếp tục chạy.

Chúng vẫn có các pha đồng bộ ngắn và có thể chịu allocation stalls hoặc memory pressure nếu tốc độ allocation vượt khả năng reclaim/relocation. Không diễn giải các phase labels của chúng bằng mô hình Eden/Survivor/Old của G1 hoặc Parallel.

Generational ZGC và các khả năng khác phụ thuộc JDK version. Hãy xác nhận collector flags, runtime version và log tags thực tế.

## 8. Phần bộ nhớ sau GC: hiểu các số liệu

Một trong những nhầm lẫn phổ biến là xem heap usage sau GC như toàn bộ memory của JVM hoặc như một con số live set chính xác.

| Khái niệm | Ý nghĩa |
|---|---|
| Heap used | Lượng heap đang được sử dụng theo metric/record tại thời điểm đo. |
| Live set | Object còn sống/reachable sau collection theo semantics của pha/collector. |
| Reclaimed memory | Phần memory được thu hồi hoặc đưa trở lại vùng có thể tái sử dụng. |
| Heap committed | Phần heap đã commit cho JVM sử dụng. |
| Heap reserved | Vùng địa chỉ ảo được reserve cho heap. |
| Free/available heap | Khoảng trống trong heap committed hoặc vùng có thể cấp phát theo metric cụ thể. |
| RSS | Các trang process đang resident trong RAM theo OS. |

### 8.1. Used

Heap used thường phản ánh lượng vùng heap được xem là đang sử dụng theo metric tại thời điểm ghi. Trước GC, used có thể cao vì chứa object chết chưa được thu hồi. Sau collection, used có thể giảm vì vùng chứa object chết được reclaim.

Không phải mọi record used đều được lấy tại cùng một phase boundary. Với concurrent collectors, số liệu giữa cycle có thể phản ánh trạng thái trước/sau một pha chứ không phải live set cuối cùng.

### 8.2. Live set

Live set là lượng object còn sống cần được giữ sau collection theo định nghĩa/phase tương ứng. Trong thực tế, con số live set có thể được ước lượng từ post-GC occupancy, heap dump/histogram hoặc collector-specific metrics.

Không phải mọi GC log đều ghi một trường tên live set. Heap used sau young GC có thể bao gồm object ở Old generation chưa được thu gom, object mới được promote và các vùng khác. Vì vậy, nó không phải toàn bộ live set của ứng dụng sau full heap tracing.

### 8.3. Reclaimed memory

Nếu một pause báo heap usage giảm từ 700 MB xuống 260 MB, chênh lệch 440 MB là mức giảm được báo trong record. Đây không nhất thiết là tổng bytes của tất cả object đã chết trong toàn JVM; phạm vi phụ thuộc collection và cách metric được ghi.

Vùng reclaimed có thể được tái sử dụng cho allocation mới mà không trả ngay về OS.

### 8.4. Committed và reserved

GC thường tái sử dụng memory bên trong heap committed. Vì vậy, heap used có thể giảm đáng kể trong khi committed vẫn giữ nguyên. JVM giữ committed memory làm headroom để phục vụ allocation tiếp theo.

Reserved là vùng địa chỉ ảo đã dành trước. Reserved không đồng nghĩa RAM resident.

### 8.5. RSS và container memory

RSS/cgroup memory phụ thuộc page residency, native allocations, direct buffers, thread stacks, metaspace, code cache, mapped files và các thành phần khác. GC reclaim Java heap không bảo đảm RSS giảm ngay.

Một số collectors có thể uncommit heap pages hoặc trả memory về OS theo policy; thời điểm và mức độ phụ thuộc collector, flags, idle behavior và JDK. Đừng suy ra memory đã trả OS chỉ từ heap used giảm.

## 9. Vì sao sau GC vẫn còn nhiều memory?

Heap usage sau collection không về 0 vì:

- Object còn reachable vẫn phải được giữ.
- Old generation có thể chưa được thu gom trong young collection.
- Young collection có thể promote object sống sang Old.
- Mixed collection chỉ thu gom một tập old regions được chọn.
- Concurrent marking chưa hoàn tất hoặc relocation chưa kết thúc.
- Humongous objects/regions có thể còn sống.
- Reference processing hoặc finalization/cleanup có thể trì hoãn reclaim một số object.
- Heap committed vẫn được giữ làm vùng tái sử dụng dù used đã giảm.

Ví dụ: một young GC reclaim 300 MB object chết trong Eden nhưng đồng thời promote 40 MB object sống sang Old. Heap used giảm khoảng 260 MB theo record; Old occupancy tăng 40 MB. Đây là hành vi bình thường nếu object sống sót và được promotion.

## 10. Đọc dòng heap before/after

Một dòng minh họa:

~~~text
[12.345s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 512M->180M(1024M) 18.0ms
~~~

Có thể đọc:

| Thành phần | Ý nghĩa |
|---|---|
| 12.345s | Uptime theo decorator. |
| info | Log level. |
| gc | Tag. |
| GC(42) | Identifier của collection event. |
| Pause Young | Loại pause/collection. |
| Normal | Subtype/cause context theo format của runtime. |
| G1 Evacuation Pause | Pause thực hiện evacuation theo G1. |
| 512M | Heap usage được báo trước collection. |
| 180M | Heap usage được báo sau collection. |
| (1024M) | Heap capacity được báo trong record. |
| 18.0ms | Pause duration. |

Đây là output giả lập để giải thích; format và các trường có thể thay đổi. Chênh lệch 332 MB là mức giảm heap usage được ghi trong event, không phải số bytes OS đã nhận lại và cũng không nhất thiết là live set toàn heap.

### 10.1. Ghép các dòng cùng GC id

Một collection có thể phát nhiều record mang cùng GC(42): pause summary, heap regions, phase breakdown, reference processing và worker timings. Gom các dòng theo id giúp hiểu một collection đầy đủ.

### 10.2. Không trộn các mốc đo

Khi so sánh before/after, cần xác định:

- Đo trước hay sau promotion?
- Đo sau young, mixed hay full collection?
- Concurrent cycle đã hoàn tất chưa?
- Heap usage có bao gồm regions chưa được reclaim không?
- Capacity là committed heap hay metric capacity khác theo record?

Không so sánh một dòng young GC với post-full-GC live set như thể chúng cùng phạm vi.

## 11. Phase breakdown: tìm phần tốn thời gian

Để xem chi tiết, có thể bật unified logging tags trên HotSpot JDK 9+:

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Xác nhận tags/levels trên JDK đang chạy:

~~~bash
java -Xlog:help
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

### 11.1. Ví dụ cách đọc phase costs

Giả sử log minh họa cho thấy:

| Phase | Thời gian |
|---|---:|
| Root scanning | 2 ms |
| Object copy/evacuation | 11 ms |
| Reference processing | 1 ms |
| Remembered-set update/scan | 3 ms |
| Other/cleanup | 1 ms |
| Tổng pause xấp xỉ | 18 ms |

Trong ví dụ này, evacuation là phần lớn nhất. Giả thuyết tiếp theo có thể là survivor rate cao, object graph lớn, memory bandwidth hạn chế hoặc collection set lớn. Cần xem live bytes, region counts và GC worker utilization trước khi thay đổi cấu hình.

Nếu root scanning chiếm phần lớn, kiểm tra số lượng roots, thread count, class/static references và stack activity. Nếu reference processing cao, xem số lượng reference objects và cleanup behavior.

### 11.2. Phase time không phải lúc nào cũng cộng tuyến tính

Các worker có thể chạy song song. Log có thể ghi wall-clock phase duration, worker time hoặc tổng CPU time; những metric này không thể cộng trực tiếp nếu semantics khác nhau. Đọc tên field và tài liệu của JDK trước khi tính tổng.

## 12. Phân biệt GC pause với concurrent cycle

Một G1 marking cycle minh họa có thể gồm:

~~~mermaid
flowchart TD
    A[Occupancy/heuristic trigger] --> B[Pause Young: Concurrent Start]
    B --> C[Concurrent Mark]
    C --> D[Pause Remark]
    D --> E[Concurrent Cleanup]
    E --> F[Pause Cleanup / bookkeeping]
    F --> G[Mixed evacuation pauses]
    G --> H[Cycle hoàn tất]
~~~

Sơ đồ là mô hình khái niệm; chi tiết pha và số lượng mixed pauses phụ thuộc G1 version/configuration.

Các điểm cần nhớ:

- Concurrent Mark chạy trong khi application threads có thể tiếp tục.
- Initial Mark/Remark/Cleanup có thể có STW pauses.
- Mixed pauses thực hiện evacuation cho young và selected old regions.
- Một cycle dài không đồng nghĩa ứng dụng bị pause suốt cycle.

## 13. Trigger nào phù hợp với dấu hiệu nào?

| Dấu hiệu trong log/metrics | Trigger/cause có thể liên quan | Bằng chứng cần xem |
|---|---|---|
| Young GC lặp lại nhanh | Eden/young allocation regions đầy | Allocation rate, Eden size, young GC interval. |
| G1 concurrent cycle bắt đầu khi old occupancy tăng | IHOP/occupancy heuristic | Old region occupancy, IHOP logs, allocation rate. |
| Humongous Allocation | Object lớn cần region phù hợp | Object size, region size, humongous region counts. |
| Metadata GC Threshold | Metaspace pressure | Metaspace usage, class load/unload, class loaders. |
| System.gc() | Explicit request từ app/tool | Callers, JFR/monitoring tools, DisableExplicitGC. |
| Periodic collection | Collector periodic policy | JDK/collector flags, idle period, periodic GC logs. |
| Full GC sau evacuation failure | Không đủ vùng đích hoặc heap pressure | Evacuation failure, free regions, fragmentation, live data. |
| Full GC do allocation failure | Không thể cấp phát sau các nỗ lực reclaim/expand | Heap headroom, allocation size, post-GC occupancy. |

Một trigger có thể tạo ra chuỗi nhiều pha. Ví dụ occupancy threshold khởi động concurrent marking; sau đó remark/cleanup; rồi mixed pauses reclaim regions. Không gọi tất cả những event đó là cùng một trigger hoặc cùng một pause.

## 14. Những tình huống dễ đọc sai

### 14.1. Heap used giảm nhưng RSS không giảm

GC có thể reclaim object và để vùng heap committed sẵn sàng tái sử dụng. OS pages vẫn resident; native allocations khác cũng có thể giữ RSS. Kiểm tra committed/reserved, NMT, direct buffers và cgroup metrics.

### 14.2. Heap used sau young GC vẫn cao

Young GC chỉ thu gom young generation. Old objects còn sống hoặc chưa được thu gom vẫn chiếm heap. Một số object sống ở young có thể được promotion, làm Old occupancy tăng.

### 14.3. Full GC giảm ít memory

Có thể phần lớn heap là live objects, hoặc references từ cache/static/queue/ThreadLocal giữ object sống. Cũng có thể collector đang xử lý fragmentation hoặc giới hạn vùng reclaim. Cần heap histogram/dump và retained paths để xác định.

### 14.4. Concurrent cycle kéo dài nhưng pause ngắn

Collector đang thực hiện nhiều công việc concurrent. Điều đó có thể tốt cho pause latency nhưng vẫn tiêu thụ CPU và memory bandwidth. Kiểm tra concurrent cycle duration, CPU saturation và allocation stalls.

### 14.5. Pause dài dù heap nhỏ

Pause duration không chỉ phụ thuộc heap size. Root scanning, object graph shape, reference processing, synchronization, CPU throttling, memory bandwidth và collector phases đều có thể ảnh hưởng.

## 15. Quy trình điều tra một GC event

1. **Xác nhận runtime:** JDK vendor/version, collector, heap flags và container CPU/memory limits.
2. **Xác định khoảng incident:** dùng wall-clock time và uptime để ghép log.
3. **Tìm collection id:** gom toàn bộ record cùng GC id.
4. **Đọc cause:** allocation failure, occupancy, humongous, metadata, explicit hay periodic.
5. **Đọc collection type:** young, mixed, full hoặc concurrent cycle.
6. **Tách STW và concurrent:** xác định application pause thực tế.
7. **Đọc phase breakdown:** root scan, mark, reference processing, evacuation, compaction, cleanup.
8. **Đọc heap before/after:** phân biệt used, committed, reserved và region occupancy.
9. **So sánh qua nhiều chu kỳ:** xem live set/old occupancy có tăng hay ổn định.
10. **Ghép application metrics:** throughput, p95/p99 latency, request rate và error rate.
11. **Ghép OS metrics:** CPU throttling, RSS, cgroup memory và I/O.
12. **Tạo giả thuyết:** ví dụ allocation rate cao, survivor rate cao, class metadata pressure hoặc object retention.
13. **Thu thêm evidence:** JFR, heap histogram/dump, NMT hoặc thread dump theo giả thuyết.
14. **Thay đổi một yếu tố và đo lại:** so cùng workload và cùng cửa sổ quan sát.

## 16. Thu thập bằng unified GC logging

Trên HotSpot JDK 9+, baseline có thể dùng:

~~~bash
java -Xlog:gc*=info,safepoint=info:file=logs/gc.log:time,uptime,pid,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

Khi cần phase detail:

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug,gc+ergo=debug:file=logs/gc-detail.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

Tag có thể khác theo build; kiểm tra:

~~~bash
java -Xlog:help
~~~

JDK 8 dùng GC logging flags legacy như -Xloggc, -XX:+PrintGCDetails và các tùy chọn liên quan; unified logging -Xlog là cú pháp JDK 9+.

### 16.1. Runtime diagnostics

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
~~~

Các command khả dụng phụ thuộc JDK và quyền attach. Dùng jcmd <pid> help để xác nhận. GC.heap_info cho snapshot heap theo runtime; thread dump giúp điều tra thread/safepoint issues nhưng không thay thế GC phase logs.

## 17. Kết hợp JFR và metrics

JFR có thể cung cấp các event về GC, heap summary, GC phases, allocation, CPU samples, thread activity và safepoints tùy JDK/profile. Xem metadata trước khi lọc:

~~~bash
jcmd <pid> JFR.start name=gc-analysis settings=profile duration=120s filename=gc-analysis.jfr
jfr summary gc-analysis.jfr
jfr metadata gc-analysis.jfr
~~~

Một số event có thể hữu ích nếu runtime hỗ trợ:

- jdk.GarbageCollection: collection event/cause theo metadata.
- jdk.GCHeapSummary: heap summary tại các mốc liên quan GC.
- jdk.GCPhasePause: thông tin phase pause.
- jdk.GCPhaseConcurrent: thông tin concurrent phase.
- jdk.SafepointBegin/jdk.SafepointStateSynchronization: safepoint events tùy phiên bản.

Không mặc định mọi event đều được bật hoặc có cùng tên trên mọi JDK. JFR event có thể được sampling/threshold; không coi recording là bằng chứng đầy đủ cho mọi allocation hoặc mọi phase.

Đối chiếu các nguồn:

| Nguồn | Câu hỏi |
|---|---|
| GC log | Collection nào, cause gì, phase nào và heap before/after ra sao? |
| Safepoint log | Thời gian chờ threads và thời gian VM operation bao lâu? |
| JFR | Allocation, CPU, thread và GC events nào trùng thời điểm? |
| Application metrics | Request latency/throughput có bị ảnh hưởng không? |
| OS/container metrics | CPU throttling hoặc memory pressure có xảy ra không? |
| Heap dump/histogram | Object/class nào còn giữ heap sau collection? |

## 18. Ví dụ phân tích một incident

Giả sử service có các quan sát:

- Young GC xảy ra thường xuyên hơn khi request rate tăng.
- G1 concurrent marking cycle bắt đầu khi Old occupancy tiến gần ngưỡng.
- Mixed pauses có phase evacuation tăng từ 8 ms lên 25 ms.
- Heap used sau mixed collection giảm từ 1.4 GB xuống 1.0 GB.
- Heap committed vẫn ở 2 GB và RSS gần như không đổi.

Một cách diễn giải có kiểm soát:

1. Request rate tăng có thể làm allocation rate tăng, khiến young regions đầy nhanh hơn.
2. Old occupancy tăng có thể kích hoạt concurrent marking theo IHOP heuristic.
3. Evacuation phase tăng gợi ý nhiều live bytes hoặc nhiều reference/region work hơn; cần xác nhận qua region counts và phase detail.
4. Heap used giảm 400 MB trong event, nhưng committed vẫn 2 GB vì JVM giữ heap capacity để tái sử dụng.
5. RSS ổn định không mâu thuẫn với heap reclaim vì committed pages có thể vẫn resident và process còn native memory.
6. Cần so post-GC old/live occupancy qua nhiều cycles; nếu tăng đều, tìm object retention. Nếu ổn định, có thể là workload peak bình thường.

Không đủ dữ liệu để kết luận memory leak hay cần tăng heap. Bước tiếp theo là ghép allocation profiling/JFR, heap histogram hoặc dump, request mix và downstream metrics.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| GC là một pha duy nhất. | Một collection/cycle có thể gồm nhiều phases với mức STW/concurrent khác nhau. |
| Concurrent cycle nghĩa là không có pause. | Concurrent collectors vẫn có thể cần STW pauses ngắn. |
| GC cycle duration bằng application pause time. | Concurrent phases có thể chạy khi ứng dụng tiếp tục hoạt động. |
| Mọi young GC đều nhanh. | Live object ratio, roots, reference processing và CPU/memory bandwidth có thể làm pause dài. |
| Full GC luôn do heap chạm Xmx. | Explicit request, metadata pressure, fallback và collector-specific conditions cũng có thể kích hoạt. |
| Cause label và collection type là một. | Cause giải thích trigger; type/phase mô tả hoạt động đang thực hiện. |
| 512M->180M nghĩa OS trả 332 MB RAM. | Đây là mức giảm heap usage được báo; committed/RSS có thể không giảm. |
| Heap used sau young GC là toàn bộ live set. | Old generation và vùng chưa được thu gom vẫn có thể chứa object sống/chết. |
| Heap committed phải giảm sau GC. | JVM có thể giữ committed memory làm headroom. |
| Pause dài luôn do heap quá nhỏ. | Có thể do root scanning, evacuation, reference processing, safepoint sync hoặc CPU throttling. |
| Không có Full GC nghĩa heap khỏe. | Concurrent cycles và allocation stalls vẫn có thể gây vấn đề. |
| Tăng GC worker luôn giảm pause. | CPU quota, memory bandwidth và contention có thể giới hạn lợi ích. |

## 20. Checklist đọc pha, trigger và memory sau GC

1. JDK version/vendor và collector nào đang chạy?
2. Event là young, mixed, full hay concurrent cycle?
3. Cause label cho biết trigger nào?
4. Có explicit GC hoặc periodic policy không?
5. Phase nào STW, phase nào concurrent?
6. Safepoint synchronization có chiếm thời gian đáng kể không?
7. Root scanning, marking, reference processing, evacuation hay compaction là phần tốn thời gian?
8. Heap before/after thuộc phase boundary nào?
9. Chênh lệch used có phải reclaim trong phạm vi collection đó không?
10. Heap committed/reserved có thay đổi không?
11. Old occupancy/live set có tăng qua nhiều chu kỳ không?
12. Có promotion pressure, humongous allocation hoặc metadata pressure không?
13. RSS/cgroup memory có diễn biến khác heap metrics không?
14. JFR và application metrics có xác nhận tác động tới request latency không?
15. Giả thuyết đã được kiểm chứng bằng heap/JFR/OS evidence chưa?

## 21. Tự kiểm tra

**Tình huống 1:** GC log ghi Pause Young (Normal). Điều gì có thể đã kích hoạt collection?

**Gợi ý:** Thường là young allocation regions/Eden thiếu chỗ cho allocation tiếp theo; xác nhận cause cụ thể và collector logs.

**Tình huống 2:** G1 concurrent marking cycle kéo dài 3 giây nhưng tổng STW pauses chỉ 40 ms. Ứng dụng có bị dừng 3 giây không?

**Gợi ý:** Không. Concurrent phases chạy khi application threads có thể tiếp tục; chỉ các pauses được tính vào STW pause time.

**Tình huống 3:** Một pause báo 700M->250M(2G). Có thể kết luận 450 MB đã được trả về OS không?

**Gợi ý:** Không. Heap used giảm theo record; heap committed có thể vẫn 2 GB và RSS có thể không đổi.

**Tình huống 4:** Sau young GC, Old occupancy tăng. Có nhất thiết là leak không?

**Gợi ý:** Không. Object sống sót có thể được promotion từ young sang Old. Theo dõi nhiều chu kỳ và live set.

**Tình huống 5:** GC pause dài nhưng phase GC ngắn, safepoint synchronization dài. Nên điều tra gì?

**Gợi ý:** Thread đến safepoint chậm, native/CPU-bound code hoặc thread state; dùng safepoint logs, thread dump và JFR.

**Tình huống 6:** Log ghi Metadata GC Threshold. Nên xem metrics nào?

**Gợi ý:** Metaspace, class loaded/unloaded, class loader lifecycle và references giữ class loader sống.

**Tình huống 7:** G1 báo humongous allocation. Nên kiểm tra điều gì?

**Gợi ý:** Kích thước object/array, region size, humongous region occupancy và allocation pattern.

**Tình huống 8:** Heap used sau full GC ổn định qua nhiều chu kỳ nhưng RSS tăng. Có thể nguyên nhân nằm ở đâu?

**Gợi ý:** Native libraries/JNI, direct buffers, thread stacks, metaspace, code cache, mappings hoặc OS/container accounting; đối chiếu NMT và OS tools.

## Kết luận

Muốn đọc GC chính xác, hãy phân biệt pha thực thi, nguyên nhân kích hoạt và trạng thái bộ nhớ sau thu gom. Marking xác định object sống; reference processing xử lý các reference đặc biệt; evacuation/copying di chuyển object; compaction gom vùng trống; sweeping thu hồi vùng chết; cleanup cập nhật metadata. Một collection có thể kết hợp STW và concurrent phases, nên cycle duration không đồng nghĩa application pause. Trigger có thể đến từ Eden/young exhaustion, allocation failure, occupancy heuristics, humongous allocation, metadata pressure, explicit request hoặc periodic policy. Sau GC, heap used có thể giảm trong khi committed và RSS không đổi; object sống, promotion và vùng chưa được thu gom vẫn chiếm heap. Hãy đọc đầy đủ các record cùng GC id, cause, phase timings, heap/region summary và safepoint timing, rồi đối chiếu JFR, application metrics và OS memory trước khi kết luận về leak hoặc thay đổi cấu hình.
