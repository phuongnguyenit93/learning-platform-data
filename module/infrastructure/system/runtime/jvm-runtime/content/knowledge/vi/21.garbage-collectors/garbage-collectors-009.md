# Shenandoah và phạm vi khả dụng theo bản phân phối, nền tảng

## Mục tiêu bài học

Shenandoah là bộ thu gom rác (garbage collector, GC) concurrent, hướng đến thời gian dừng ứng dụng ngắn. Phần lớn công việc đánh dấu, di chuyển và cập nhật tham chiếu được thực hiện song song với application thread. Nhờ vậy, thời gian pause ít phụ thuộc hơn vào tổng dung lượng heap so với cách compact chủ yếu trong một pause stop-the-world dài.

Tuy nhiên, không thể kết luận một JVM có Shenandoah chỉ bằng số phiên bản Java. Shenandoah được tích hợp vào upstream OpenJDK từ JDK 12, được backport vào các nhánh cập nhật JDK 11 và một số bản JDK 8, nhưng nhà cung cấp có thể bật hoặc loại bỏ collector khi build. Kiến trúc CPU, hệ điều hành, package và chính sách hỗ trợ của nhà cung cấp cũng ảnh hưởng đến việc sử dụng thực tế.

Bài học này trình bày cơ chế Shenandoah, trade-off khi chạy, các chế độ và cách cấu hình, sau đó hướng dẫn xác minh khả năng có mặt theo JDK distribution và platform.

Sau bài học, bạn có thể:

- Giải thích vì sao Shenandoah thực hiện phần lớn GC work concurrent.
- Mô tả các pha chính của một chu kỳ Shenandoah và những pause vẫn còn tồn tại.
- Hiểu vai trò khái quát của region, marking, evacuation, forwarding và barrier.
- Phân tích lợi ích và chi phí về CPU, memory headroom, allocation và throughput.
- Phân biệt SATB, IU, passive và generational mode theo phiên bản.
- Xác định lịch sử tích hợp Shenandoah trong OpenJDK 8u, 11u và 12+.
- Đánh giá khác biệt giữa upstream OpenJDK, Red Hat build, Oracle JDK và các binary của nhà cung cấp khác.
- Kiểm tra khả năng sử dụng theo OS, CPU architecture và package cụ thể.
- Bật Shenandoah, đọc GC log và thiết kế benchmark so sánh với collector hiện tại.

## 1. Shenandoah là gì?

Shenandoah là collector của HotSpot được thiết kế để giảm thời gian application thread phải dừng vì GC. Collector thực hiện concurrent marking và concurrent evacuation/compaction: trong khi ứng dụng tiếp tục chạy, Shenandoah đánh dấu object còn sống, chọn region cần thu hồi, di chuyển object sống và cập nhật các tham chiếu.

Với collector phải dừng ứng dụng trong suốt một pha compact lớn, thời gian pause thường bị ảnh hưởng bởi lượng dữ liệu cần xử lý. Shenandoah chuyển phần lớn công việc đó sang các pha concurrent, nhờ vậy pause có xu hướng ít phụ thuộc hơn vào tổng heap size.

Điều này không có nghĩa pause bằng 0 hoặc mọi workload đều đạt latency thấp. Các pha khởi tạo/finalize, quét root, đồng bộ thread và một số thao tác cập nhật vẫn cần pause. CPU contention, allocation pressure, số lượng thread và native interaction cũng ảnh hưởng đến độ trễ.

### 1.1. Mục tiêu thiết kế

Shenandoah phù hợp để thử nghiệm khi ứng dụng có yêu cầu tail latency nghiêm ngặt và heap lớn, nơi một pause compact kéo dài là vấn đề đáng kể.

Các mục tiêu chính:

- Thực hiện marking concurrent với ứng dụng.
- Evacuate và compact object concurrent.
- Giữ các pause bắt buộc ở mức ngắn bằng cách giảm công việc cần làm trong STW.
- Cho phép collector xử lý heap lớn mà pause không tăng tỷ lệ thuận với toàn bộ heap.
- Duy trì tính đúng đắn khi application thread tiếp tục đọc/ghi tham chiếu trong lúc object được di chuyển.

### 1.2. Shenandoah không phải collector không dừng

Shenandoah vẫn có các pause ngắn. Chúng thường bao gồm việc chuẩn bị marking, hoàn tất marking, khởi tạo cập nhật tham chiếu và hoàn tất cập nhật tham chiếu.

Ngoài các pause GC, ứng dụng vẫn có thể bị chậm do:

- Concurrent GC workers tranh CPU với application threads.
- Allocation pacing khi GC cần thêm thời gian để bắt kịp allocation rate.
- Safepoint khác không liên quan GC.
- Lock contention, I/O, OS scheduling hoặc container CPU throttling.

Vì vậy, khi đánh giá Shenandoah, cần đo cả pause time, application latency, throughput và CPU consumption.

## 2. Mô hình heap theo region

Shenandoah chia heap thành các region có kích thước tương đương nhau. Region là đơn vị để collector quản lý marking, lựa chọn vùng có nhiều garbage và evacuation.

Một chu kỳ có thể chọn một số region chứa tỷ lệ object chết cao. Collector di chuyển object còn sống sang region khác để giải phóng region nguồn. Sau khi cập nhật tham chiếu, region cũ có thể được tái sử dụng.

~~~mermaid
flowchart TD
    H["Shenandoah heap"] --> R1["Region A: nhiều object sống"]
    H --> R2["Region B: nhiều garbage"]
    H --> R3["Region C: object sống và chết"]
    R2 --> E["Chọn region để evacuation"]
    R3 --> E
    E --> D["Di chuyển object còn sống"]
    D --> U["Cập nhật tham chiếu"]
    U --> F["Region cũ được thu hồi"]
~~~

Region hóa giúp collector chọn vùng cần xử lý mà không phải compact toàn heap trong một pause dài. Việc lựa chọn region và số lượng region xử lý phụ thuộc heuristics, lượng garbage, free space và tốc độ allocation.

### 2.1. Concurrent marking

Marking xác định object còn reachable từ GC roots. Shenandoah có thể chạy phần lớn quá trình đánh dấu trong khi ứng dụng tiếp tục thực thi.

Ứng dụng vẫn có thể thay đổi object graph trong lúc marking. Vì thế collector cần barrier để ghi nhận những thay đổi có thể ảnh hưởng đến tập object sống. Trong chế độ SATB, cơ chế marking bảo toàn góc nhìn object graph tại thời điểm bắt đầu chu kỳ bằng cách theo dõi các tham chiếu bị ghi đè.

### 2.2. Concurrent evacuation và compaction

Evacuation di chuyển object sống ra khỏi các region được chọn. Khi object di chuyển, các thread ứng dụng vẫn có thể đang giữ hoặc đọc tham chiếu đến object đó.

Shenandoah dùng forwarding information và barrier để xử lý các tham chiếu trong lúc object được di chuyển. Ở mức khái niệm, barrier giúp runtime nhận ra object đã được chuyển đến vị trí mới và bảo đảm thao tác đọc/ghi tiếp tục tuân theo ngữ nghĩa Java.

Đây là một phần quan trọng tạo nên chi phí runtime của Shenandoah. Barrier có thể tăng chi phí cho một số thao tác đọc/ghi reference và làm thay đổi hiệu năng so với collector không cần cùng kiểu xử lý concurrent relocation.

### 2.3. Cập nhật tham chiếu

Sau evacuation, collector cần cập nhật tham chiếu để các object trỏ đến vị trí mới. Một phần công việc diễn ra concurrent; các pha khởi tạo và hoàn tất cần đồng bộ thread.

Khi chu kỳ hoàn tất, các region nguồn đã được giải phóng có thể quay lại allocation hoặc được dùng trong chu kỳ sau.

## 3. Các pha chính của một chu kỳ Shenandoah

Tên và chi tiết pha có thể thay đổi theo phiên bản và chế độ. Một chu kỳ SATB điển hình có các bước sau:

~~~mermaid
flowchart TD
    A["Pause Init Mark"] --> B["Concurrent Marking"]
    B --> C["Pause Final Mark"]
    C --> D["Concurrent Cleanup"]
    D --> E["Concurrent Evacuation"]
    E --> F["Pause Init Update References"]
    F --> G["Concurrent Update References"]
    G --> H["Pause Final Update References"]
    H --> I["Concurrent Cleanup"]
    I --> J["Region sẵn sàng tái sử dụng"]
~~~

### 3.1. Pause Init Mark

JVM phối hợp các application thread và khởi tạo chu kỳ marking. Pause này thường liên quan đến thiết lập trạng thái marking và xử lý root set ban đầu.

Thời lượng có thể phụ thuộc số lượng thread, root set, thread stack và trạng thái runtime.

### 3.2. Concurrent Marking

Collector đi qua object graph để xác định object sống trong khi ứng dụng tiếp tục chạy. Barrier ghi nhận các thay đổi tham chiếu theo marking mode.

Thời lượng phụ thuộc live set, cấu trúc object graph, memory bandwidth, CPU được cấp cho GC workers và tốc độ ứng dụng tạo/ghi tham chiếu.

### 3.3. Pause Final Mark

Collector hoàn tất marking, xử lý các buffer/thay đổi còn lại và chọn region để evacuation. Đây là điểm cần phối hợp ứng dụng để chốt thông tin marking.

### 3.4. Concurrent Cleanup

Collector xác định và thu hồi các region không còn object sống hoặc có thể tái sử dụng theo trạng thái hiện tại.

### 3.5. Concurrent Evacuation

Object sống trong region được chọn được di chuyển sang vùng đích. Phần lớn evacuation chạy concurrent. Trong thời gian này, application thread có thể tiếp tục truy cập object nên barrier/forwarding logic phải bảo đảm reference hợp lệ.

### 3.6. Pause Init Update References

JVM chuẩn bị giai đoạn cập nhật tham chiếu sau evacuation. Đây là pause ngắn để thiết lập trạng thái cho công việc tiếp theo.

### 3.7. Concurrent Update References

Collector tìm và cập nhật các reference còn trỏ đến vị trí cũ. Phần lớn công việc được thực hiện trong khi ứng dụng tiếp tục chạy.

### 3.8. Pause Final Update References

Collector hoàn tất việc cập nhật tham chiếu, đồng bộ trạng thái cuối và kết thúc chu kỳ relocation.

### 3.9. Concurrent Cleanup

Các region cũ sau khi không còn được tham chiếu có thể được giải phóng để sử dụng lại.

Không phải mọi phiên bản hoặc mọi GC mode đều hiển thị chính xác cùng danh sách pha. Khi đọc log, dùng phase names từ chính JDK đang chạy.

## 4. Pause time và chi phí concurrent

Shenandoah hướng đến pause ngắn, nhưng giảm pause không miễn phí. Collector chuyển một phần chi phí từ STW sang concurrent work và barrier.

### 4.1. Các pause vẫn còn

Các pause chủ yếu liên quan:

- Đồng bộ application threads.
- Quét và xử lý root set.
- Chốt marking state.
- Chuẩn bị hoặc hoàn tất update references.
- Safepoint/VM operation liên quan đến collector.

Một ứng dụng có rất nhiều thread hoặc root reference có thể vẫn thấy pause đáng kể dù heap không quá lớn.

### 4.2. Concurrent CPU cost

GC workers cần CPU trong lúc application threads chạy. Nếu container có CPU quota nhỏ, concurrent GC có thể chiếm phần đáng kể tài nguyên dành cho ứng dụng.

Kết quả có thể là:

- Pause ngắn hơn.
- CPU usage tổng cao hơn.
- Throughput giảm nếu CPU bị chia sẻ quá nhiều.
- Request latency tăng do application threads có ít CPU hơn.
- Cần điều chỉnh số GC worker hoặc concurrency.

### 4.3. Barrier overhead

Read/write barrier hỗ trợ concurrent relocation và marking. Chúng có thể tăng chi phí trên các đường code thao tác nhiều object reference.

Các workload pointer-intensive, object graph thay đổi liên tục hoặc truy cập bộ nhớ với tần suất cao cần được benchmark cẩn thận.

### 4.4. Memory headroom

Concurrent evacuation cần vùng trống để chứa object được di chuyển trong khi ứng dụng vẫn cấp phát object mới. Heap quá sát giới hạn có thể làm collector khó duy trì tiến độ.

Hãy theo dõi:

- Allocation rate.
- Live set.
- Free heap.
- Evacuation reserve.
- Concurrent GC duration.
- Pacing/stall events.
- Degenerated hoặc Full GC.

Không đặt heap chỉ dựa vào mức used trung bình. Cần headroom cho allocation burst và concurrent evacuation.

## 5. Failure mode và allocation pacing

Shenandoah phải hoàn thành công việc GC đủ nhanh so với tốc độ ứng dụng tạo object. Nếu allocation diễn ra nhanh hơn tốc độ thu hồi, vùng trống có thể cạn trước khi chu kỳ GC hoàn tất.

### 5.1. Pacing

Shenandoah có cơ chế pacing để điều tiết allocation thread khi GC cần thời gian bắt kịp. Pacing có thể tạo ra độ trễ cục bộ trên các thread cấp phát.

Điều này quan trọng khi điều tra latency: một số allocation thread có thể bị stall dù log không cho thấy một STW pause dài tương ứng.

### 5.2. Degenerated GC

Nếu concurrent cycle không thể hoàn tất trong điều kiện hiện tại, Shenandoah có thể chuyển sang một bước recovery với mức độ dừng ứng dụng cao hơn. Degenerated GC thực hiện phần công việc còn lại trong trạng thái dừng ứng dụng hoặc theo cơ chế recovery của phiên bản.

Sự xuất hiện lặp lại của degenerated GC thường là dấu hiệu cần điều tra allocation pressure, heap headroom, CPU starvation hoặc GC worker configuration.

### 5.3. Full GC

Nếu recovery không đủ, JVM có thể phải chạy Full GC stop-the-world. Đây là trường hợp cần tránh trong workload yêu cầu latency thấp.

Một chu kỳ Shenandoah thường xuyên rơi vào Full GC cho thấy cấu hình hoặc workload không phù hợp với khả năng thu gom hiện tại.

### 5.4. Dấu hiệu cần điều tra

- Pacing/stall xuất hiện thường xuyên.
- Concurrent cycle kéo dài gần bằng hoặc vượt tốc độ allocation burst.
- Free heap giảm nhanh trong khi GC đang chạy.
- Degenerated GC hoặc Full GC xuất hiện lặp lại.
- CPU quota hoặc host contention khiến GC workers không có đủ CPU.
- Heap live set gần sát Xmx, không còn reserve cho evacuation.

## 6. Các mode và heuristics

Shenandoah có thể cung cấp nhiều mode marking/collection. Tên và trạng thái product, experimental hoặc diagnostic phụ thuộc JDK distribution và version.

### 6.1. SATB mode

SATB (Snapshot At The Beginning) là mode phổ biến và là default trong nhiều bản Shenandoah. Collector duy trì góc nhìn marking từ đầu chu kỳ bằng cách theo dõi các reference bị thay đổi.

SATB là single-generation mode trong các bản mô tả hiện hành của HotSpot. Đây là điểm phân biệt với generational mode ở các JDK mới.

### 6.2. Incremental Update mode

IU (Incremental Update) là một mode marking khác đã được cung cấp ở dạng experimental trong một số bản Shenandoah, chẳng hạn tài liệu Red Hat OpenJDK 21.

Không giả định IU có mặt hoặc được hỗ trợ production trong mọi distribution. Kiểm tra flags của runtime cụ thể trước khi sử dụng.

### 6.3. Passive mode

Passive mode dùng các chu kỳ Stop-the-World để chẩn đoán hoặc kiểm thử. Nó không đại diện cho mục tiêu low-pause concurrent operation của Shenandoah.

Có thể hữu ích khi so sánh hành vi heap hoặc cô lập ảnh hưởng của barrier trong một bài test, nhưng không dùng như cấu hình production low-latency thông thường.

### 6.4. Generational Shenandoah

Generational Shenandoah bổ sung young/old generation để tận dụng đặc điểm phần lớn object có vòng đời ngắn.

- JDK 24 giới thiệu generational Shenandoah dưới dạng experimental theo JEP 404.
- JDK 25 hoàn thiện tính năng theo JEP 521.
- Trong các build JDK 25 có hỗ trợ, có thể chọn bằng `-XX:ShenandoahGCMode=generational`.
- Các heuristics và tùy chọn hỗ trợ phụ thuộc phiên bản; generational mode không nhất thiết chấp nhận mọi heuristic của mode SATB cũ.

Generational mode có thể cải thiện throughput, khả năng xử lý load spike và memory utilization trong workload phù hợp. Tuy nhiên, phải benchmark trên đúng distribution và workload thay vì mặc định generational luôn nhanh hơn.

### 6.5. Heuristics

Heuristics quyết định thời điểm bắt đầu chu kỳ và lượng công việc collector thực hiện.

Một số tên có thể gặp trong HotSpot:

| Heuristic | Mục tiêu khái quát |
|---|---|
| adaptive | Điều chỉnh chu kỳ để duy trì lượng free heap mục tiêu |
| static | Kích hoạt dựa trên ngưỡng free heap |
| compact | Thu gom tích cực hơn để reclaim space nhanh hơn |
| aggressive | Chế độ chẩn đoán/kiểm thử, có thể gây overhead lớn |

Tên, trạng thái và hỗ trợ phụ thuộc JDK. Generational mode trong tài liệu JDK 25 chỉ hỗ trợ adaptive heuristic ở cấu hình được mô tả. Không copy một flag từ tài liệu JDK 21 sang JDK 25 hoặc ngược lại mà không kiểm tra.

## 7. Shenandoah và các collector khác

Shenandoah thường được cân nhắc cùng G1 và ZGC khi ứng dụng cần cân bằng latency, throughput và footprint.

| Đặc điểm | G1 | Shenandoah | ZGC |
|---|---|---|---|
| Mục tiêu | Cân bằng throughput và pause target | Pause thấp nhờ concurrent relocation/compaction | Pause thấp nhờ concurrent GC work |
| Heap model | Region-based, generational | Region-based; có SATB single-gen và generational mode ở JDK mới | Region/page-based theo implementation của ZGC |
| Concurrent work | Có marking concurrent, evacuation chính thường trong pause | Marking và evacuation/compaction phần lớn concurrent | Phần lớn công việc concurrent |
| Pause | Có thể tăng theo lượng công việc cần xử lý | Thường ít phụ thuộc tổng heap size hơn collector STW compact | Thiết kế pause rất ngắn |
| Chi phí | Có thể có pause evacuation đáng kể | Barrier và concurrent CPU overhead | Barrier, metadata và concurrent CPU overhead |
| Cần kiểm tra | Pause target, mixed GC, humongous allocation | Pacing, evacuation reserve, barrier, degenerated GC | Version, mode, memory footprint và allocation headroom |

Không có collector tốt nhất cho mọi ứng dụng. G1 có thể cho throughput tốt với chi phí vận hành đơn giản. Shenandoah có thể phù hợp nếu pause dài là vấn đề và distribution có build được hỗ trợ. ZGC là lựa chọn low-latency khác, với đặc điểm implementation và footprint riêng.

## 8. Lịch sử tích hợp trong OpenJDK

Khả năng sử dụng Shenandoah phụ thuộc vào cả JDK version và cách nhà cung cấp build JDK.

Các mốc chính:

| Mốc | Ý nghĩa |
|---|---|
| JDK 12 | Shenandoah được tích hợp vào upstream OpenJDK dưới dạng experimental feature (JEP 189) |
| JDK 15 | Shenandoah trở thành product feature trong OpenJDK (JEP 379) |
| OpenJDK 11u | Có backport vào nhánh 11u từ 11.0.9; build cần opt-in trong cấu hình build |
| OpenJDK 8u | Có downstream backport; không phải mọi vendor build đều chứa |
| JDK 24 | Generational Shenandoah được đưa vào dưới dạng experimental (JEP 404) |
| JDK 25 | Generational Shenandoah trở thành tính năng hoàn thiện theo JEP 521 |

Điều cần nhớ là một JDK version có hỗ trợ upstream không có nghĩa mọi binary do vendor đóng gói đều bật collector. Các build có thể khác nhau về cấu hình, OS, architecture và mức hỗ trợ thương mại.

## 9. Khả dụng theo distribution và vendor

Không có một bảng đơn giản áp dụng mãi mãi cho mọi vendor. Nhà cung cấp có thể thay đổi cấu hình build, platform matrix, support lifecycle và cách phân phối giữa các bản cập nhật.

### 9.1. Upstream OpenJDK

- OpenJDK 12 trở lên tích hợp Shenandoah trong source tree.
- OpenJDK 11u có backport nhưng cần build-time opt-in; binary vendor có thể bật hoặc bỏ.
- OpenJDK 8u có downstream backport; cần hỏi nhà cung cấp hoặc kiểm tra binary.
- Một build custom có thể loại bỏ collector hoặc không hỗ trợ trên architecture cụ thể.

Vì vậy, câu “JDK 17 có Shenandoah” chỉ đúng khi nói về một build có collector được compile và enable.

### 9.2. Red Hat build of OpenJDK

Tài liệu Red Hat hiện hành xác nhận Shenandoah được bao gồm trong các dòng Red Hat build of OpenJDK 8u, 11u, 17u, 21u và 25u.

Red Hat công bố hỗ trợ trên RHEL và Windows, nhưng cần đọc support table theo từng JDK version. Ví dụ, Red Hat không cung cấp bản Red Hat build of OpenJDK 25 cho Windows; hãng phân phối Eclipse Temurin 25 cho nền tảng đó.

Các kiến trúc RHEL được hỗ trợ cũng thay đổi theo phiên bản RHEL và JDK. Không suy luận rằng mọi architecture có trong một bản OpenJDK đều được hỗ trợ ở mọi bản khác.

### 9.3. Oracle JDK

Tài liệu lệnh `java` của Oracle JDK 27 liệt kê `-XX:+UseShenandoahGC` cùng các tùy chọn `ShenandoahGCMode` và `ShenandoahGCHeuristics`.

Điều này cho thấy cần dùng tài liệu đúng phiên bản hiện hành. Không lấy bảng vendor cũ làm kết luận cho mọi release Oracle JDK. Với binary cụ thể, vẫn cần xác minh platform package và thử khởi động collector.

### 9.4. Eclipse Temurin và các build cộng đồng

Các binary Temurin có thể chứa collector theo cấu hình upstream tương ứng, nhưng khả dụng phụ thuộc release và platform package.

Ví dụ, thông báo Temurin 27 nêu hai giới hạn nền tảng đáng chú ý:

- Trên RISC-V không có Zba extension, Adoptium không khuyến nghị dùng Shenandoah policy trong JDK 27 vì có thể gặp SIGILL.
- Temurin 27 không phát hành binary cho macOS x64 (Intel); người dùng cần dùng bản JDK phù hợp khác hoặc kiến trúc macOS aarch64.

Đây là giới hạn của release/platform package cụ thể. Không suy ra mọi JDK 27 trên mọi vendor đều có cùng giới hạn.

### 9.5. Các vendor khác

Amazon Corretto, Azul Zulu, SapMachine, Debian và các bản OpenJDK khác có lịch sử tích hợp/backport Shenandoah riêng. Tình trạng cũ có thể không còn đúng với release mới.

Khi chọn vendor, kiểm tra đồng thời:

- JDK feature release và update number.
- Nhà cung cấp và tên build.
- OS distribution và version.
- CPU architecture.
- Collector được compile/enable hay không.
- Mức support: experimental, product, community tested hay commercial support.
- Security update và lifecycle của chính package đó.

## 10. Khả dụng theo OS và CPU architecture

Shenandoah cần mã barrier và phần triển khai phụ thuộc kiến trúc CPU. Do đó, hỗ trợ collector không chỉ là một flag Java.

### 10.1. Hệ điều hành

Theo thông tin dự án Shenandoah:

- Linux là platform chính và được kiểm thử liên tục.
- Windows là platform phụ, có kiểm thử.
- macOS là platform bổ sung, chủ yếu dựa vào community testing trong ma trận được công bố.
- Các OS khác cần kiểm tra tình trạng port và binary cụ thể.

Tình trạng này là thông tin dự án, không thay thế support matrix của vendor. Một OS có port trong upstream không đảm bảo nhà cung cấp phát hành binary hoặc hỗ trợ thương mại cho OS đó.

### 10.2. CPU architecture

Các architecture được dự án theo dõi gồm x86_64 và AArch64; một số port như PPC64 và RISC-V có mức kiểm thử khác nhau theo thời điểm.

Các điểm cần thận trọng:

- Không suy ra support từ việc JDK chạy được trên architecture đó.
- Collector có thể cần assembly-level barrier implementation.
- Build có thể compile out Shenandoah trên một architecture.
- Một release có thể có bug hoặc giới hạn instruction-set cụ thể.
- Vendor có thể phát hành binary cho architecture nhưng không hỗ trợ Shenandoah trong binary đó.

### 10.3. Kiểm tra platform thực tế

Trước khi triển khai, xác định:

1. OS và phiên bản OS.
2. CPU architecture.
3. JDK vendor và full version string.
4. Binary là JDK/JRE, container image hay custom runtime.
5. Collector có xuất hiện trong VM flags hay không.
6. JVM có khởi động thành công với Shenandoah trên đúng platform không.
7. Vendor có hỗ trợ production cho tổ hợp này không.

## 11. Xác minh Shenandoah trong một JVM cụ thể

### 11.1. Xem thông tin runtime

~~~bash
java -version
java -XshowSettings:properties -version
~~~

Ghi lại vendor, version, runtime name, VM name và OS architecture. Những dữ liệu này giúp phân biệt hai binary cùng JDK feature release nhưng do vendor khác build.

### 11.2. Kiểm tra cờ JVM

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Tìm các flag có tên Shenandoah, ví dụ:

- `UseShenandoahGC`
- `ShenandoahGCMode`
- `ShenandoahGCHeuristics`
- `ShenandoahPacing`
- `ConcGCThreads`

Tên và trạng thái của flag thay đổi theo JDK. Flag không xuất hiện có thể cho biết collector/option không được build hoặc không có trong runtime đó.

Với một tiến trình đang chạy:

~~~bash
jcmd <pid> VM.flags -all
jcmd <pid> VM.version
~~~

### 11.3. Thử khởi động collector

Trong môi trường thử nghiệm:

~~~bash
java -XX:+UseShenandoahGC -Xlog:gc -version
~~~

Lệnh này giúp kiểm tra JVM có chấp nhận option và khởi tạo runtime tương ứng hay không. Sau đó cần chạy ứng dụng thử nghiệm thực sự để xác nhận collector hoạt động trong workload.

Với ứng dụng:

~~~bash
java -XX:+UseShenandoahGC -Xlog:gc*,gc+ergo=debug -jar app.jar
~~~

Nếu JVM báo unrecognized VM option hoặc collector unavailable, không tự thêm cờ experimental tùy tiện. Hãy kiểm tra vendor/build, platform và tài liệu version.

### 11.4. Xác minh GC đang dùng

GC log thường ghi tên collector hoặc các phase Shenandoah. Có thể kiểm tra thông tin collector qua MXBean:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

for (GarbageCollectorMXBean gc
        : ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println(
            gc.getName()
            + " count=" + gc.getCollectionCount()
            + " timeMs=" + gc.getCollectionTime());
}
~~~

Tên MXBean có thể khác giữa JDK. Dùng GC log làm bằng chứng bổ sung để xác nhận chu kỳ Shenandoah thực sự chạy.

## 12. Cấu hình cơ bản

### 12.1. Bật Shenandoah

~~~bash
java -XX:+UseShenandoahGC -jar app.jar
~~~

Chỉ dùng khi binary hỗ trợ collector. Không nên thêm flag vào mọi môi trường production mà chưa kiểm tra platform và benchmark.

### 12.2. Bật GC logging

Trên JDK 9 trở lên:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -Xlog:gc*,gc+ergo=debug,gc+stats=info:file=shenandoah.log:time,uptime,level,tags \
  -jar app.jar
~~~

Các tag và mức log được hỗ trợ tùy JDK. Dùng `java -Xlog:help` để xem khả năng logging của runtime.

Các log hữu ích:

- `gc`: các event và duration GC.
- `gc+ergo`: quyết định heuristics.
- `gc+stats`: summary timing nội bộ nếu build hỗ trợ tag.
- Các phase log để thấy marking, evacuation và update references.

### 12.3. Chọn mode

Trong các build hỗ trợ SATB:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -jar app.jar
~~~

Trong JDK 25 build hỗ trợ generational mode:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -jar app.jar
~~~

Trên JDK 24, generational Shenandoah là experimental và cần mở experimental VM options:

~~~bash
java \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

Cú pháp chính xác cần được kiểm tra trên vendor build. Không dùng `UnlockExperimentalVMOptions` như cách sửa một flag không tồn tại.

### 12.4. Heap sizing

Ví dụ:

~~~bash
java -XX:+UseShenandoahGC -Xms2g -Xmx8g -jar app.jar
~~~

`-Xms` xác định mức heap ban đầu/tối thiểu và ảnh hưởng đến khả năng uncommit. `-Xmx` đặt giới hạn heap. Shenandoah cần headroom để evacuation và hấp thụ allocation burst.

Đặt `-Xms = -Xmx` có thể làm heap ổn định và tránh commit/uncommit trong runtime, nhưng cũng giữ toàn bộ mức heap đó committed. Nếu ưu tiên footprint, cần chọn Xms thấp phù hợp với workload và đo overhead của resize/uncommit.

### 12.5. AlwaysPreTouch

~~~bash
java -XX:+UseShenandoahGC -XX:+AlwaysPreTouch -Xms4g -Xmx4g -jar app.jar
~~~

AlwaysPreTouch khiến JVM chạm vào heap pages trong startup để commit/touch memory sớm. Điều này có thể giảm latency hiccup do page fault khi vùng heap được dùng lần đầu, nhưng làm startup lâu hơn và yêu cầu memory sớm hơn.

Chỉ dùng khi footprint và startup behavior phù hợp với deployment.

### 12.6. Tuning concurrent GC threads

Có thể xem hoặc thử điều chỉnh `ConcGCThreads` trên build hỗ trợ. Giảm số GC workers có thể dành thêm CPU cho ứng dụng nhưng làm GC chậm hơn; tăng workers có thể giúp collector bắt kịp allocation nhưng tăng contention.

Không chọn số thread theo cảm tính. Dùng benchmark và theo dõi pacing, concurrent cycle duration, CPU utilization cùng p99 latency.

## 13. Đọc Shenandoah GC log

Ví dụ một chu kỳ có thể có các dòng dạng:

~~~text
GC(7) Pause Init Mark 0.8ms
GC(7) Concurrent marking 0.0ms->... 120.0ms
GC(7) Pause Final Mark 1.2ms
GC(7) Concurrent cleanup ... 2.0ms
GC(7) Concurrent evacuation ... 85.0ms
GC(7) Pause Init Update Refs 0.1ms
GC(7) Concurrent update references ... 60.0ms
GC(7) Pause Final Update Refs 0.4ms
GC(7) Concurrent cleanup ... 5.0ms
~~~

Đây là log minh họa; format, phase names và các trường thay đổi theo JDK.

### 13.1. Cách đọc

- Các dòng `Pause` thể hiện phần công việc cần dừng application thread.
- Các dòng `Concurrent` thể hiện công việc chạy cùng application.
- Marking time phản ánh việc duyệt object graph và chi phí liên quan.
- Evacuation time phản ánh di chuyển object sống.
- Update references time phản ánh việc sửa các tham chiếu sau relocation.
- Cleanup time cho biết quá trình thu hồi/tái sử dụng region.

Không cộng mọi concurrent duration vào STW pause. Nhưng concurrent work vẫn tiêu thụ CPU và có thể làm request chậm.

### 13.2. Heuristics log

`gc+ergo` giúp hiểu vì sao collector bắt đầu cycle, chọn region hoặc thay đổi quyết định. Khi GC outlier xuất hiện, hãy kiểm tra:

- Free heap tại thời điểm cycle bắt đầu.
- Allocation rate.
- Số region được chọn.
- Evacuation reserve.
- Thời gian concurrent cycle.
- Pacing và recovery events.

### 13.3. Summary statistics

Một số build hỗ trợ `gc+stats` để in bảng timing tổng hợp cuối quá trình chạy. Bảng này giúp phân biệt thời gian pause và thời gian concurrent cho từng pha.

Kiểm tra `-Xlog:help` hoặc `jfr metadata` của đúng runtime nếu tag/event không có.

## 14. Đo bằng JFR và metric ứng dụng

JFR có thể ghi các GC event và phase event tùy JDK/profile.

Bắt recording:

~~~bash
jcmd <pid> JFR.start name=shenandoah-study settings=profile duration=120s filename=shenandoah-study.jfr
~~~

Đọc summary:

~~~bash
jfr summary shenandoah-study.jfr
jfr metadata shenandoah-study.jfr
~~~

In event nếu recording có chúng:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause shenandoah-study.jfr
~~~

Tên event và mức chi tiết phụ thuộc JDK. GC log thường hữu ích để xem phase-specific information của Shenandoah.

Các metric cần theo dõi:

| Metric | Ý nghĩa |
|---|---|
| Pause duration p50/p95/p99 | Độ trễ do các pha STW |
| Concurrent cycle duration | Collector mất bao lâu để hoàn tất chu kỳ |
| Allocation rate | Tốc độ ứng dụng tạo object |
| Live set sau GC | Lượng dữ liệu cần giữ |
| Free heap / evacuation reserve | Khoảng trống để xử lý relocation và allocation |
| Pacing/stall time | Thread allocation bị điều tiết |
| Degenerated/Full GC count | Recovery bất thường |
| GC CPU time | Tài nguyên CPU dùng cho GC |
| Application throughput | Công việc hữu ích hoàn thành |
| Request p95/p99 | Tác động thực tế đến người dùng |
| RSS/committed heap | Footprint bộ nhớ |

Không chỉ xem GC pause. Một cấu hình có pause ngắn nhưng CPU cost cao và throughput thấp có thể không phù hợp với ứng dụng.

## 15. Chọn Shenandoah khi nào?

Shenandoah đáng để benchmark nếu:

- Ứng dụng có heap lớn và pause compact dài đang ảnh hưởng p99.
- Workload có yêu cầu latency quan trọng hơn mức throughput tối đa.
- Có đủ CPU headroom cho concurrent GC.
- Heap có thể dành đủ khoảng trống cho evacuation.
- JDK distribution và platform đã được vendor hỗ trợ.
- Đội vận hành có thể theo dõi GC phase, pacing và recovery.

Cần thận trọng nếu:

- CPU quota thấp hoặc host đã bão hòa.
- Allocation rate quá cao so với khả năng GC.
- Heap gần sát live set, ít evacuation reserve.
- Workload pointer-intensive khiến barrier overhead đáng kể.
- Platform chỉ có build community-tested hoặc không có support contract.
- Ứng dụng đang đạt yêu cầu tốt với G1 và không có pause problem thực tế.

Không đổi collector chỉ vì benchmark micro đơn lẻ. Hãy chạy workload production-like và so sánh tail latency, throughput, CPU, memory footprint và failure mode.

## 16. Quy trình xác minh distribution và platform trước production

1. Ghi full output của `java -version`.
2. Xác định vendor, JDK update, OS, OS version và CPU architecture.
3. Kiểm tra tài liệu support matrix của vendor cho đúng package.
4. Kiểm tra `UseShenandoahGC` và mode flags trong `PrintFlagsFinal`.
5. Chạy thử `-XX:+UseShenandoahGC` trong môi trường staging.
6. Bật GC logging và xác nhận log có phase Shenandoah.
7. Chạy workload đại diện, gồm allocation burst và peak concurrency.
8. Theo dõi pause, concurrent cycle, pacing, degenerated/full GC.
9. Đo throughput, p95/p99, CPU và memory footprint.
10. Kiểm tra support status và security update policy của vendor.
11. Chỉ triển khai sau khi binary, platform và workload đều đạt yêu cầu.

## 17. Bài thực hành

### Bài 1: Kiểm tra collector availability

Trên ít nhất hai JDK distribution khác nhau:

1. Ghi `java -version`.
2. Ghi OS và architecture.
3. Chạy `java -XX:+PrintFlagsFinal -version`.
4. Tìm `UseShenandoahGC` và `ShenandoahGCMode`.
5. Khởi động chương trình nhỏ với `-XX:+UseShenandoahGC`.
6. Ghi lại runtime có chấp nhận flag hay không và GC log xác nhận collector nào.
7. Đối chiếu với support matrix của vendor.

Không dùng kết quả của một laptop để kết luận toàn bộ platform của vendor đều được hỗ trợ.

### Bài 2: Quan sát chu kỳ Shenandoah

Chạy ứng dụng tạo object graph có allocation rate ổn định:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -Xms1g -Xmx4g \
  -Xlog:gc*,gc+ergo=debug,gc+stats=info \
  -jar allocation-workload.jar
~~~

Thực hiện:

1. Ghi GC log trong một khoảng thời gian đủ dài.
2. Xác định Init Mark, Final Mark, Evacuation và Update References.
3. Tính tổng pause duration và concurrent duration.
4. Đo CPU và request p99 cùng thời điểm.
5. Xác định pha nào chiếm nhiều thời gian nhất.

### Bài 3: Quan sát pacing và recovery

1. Tạo workload có allocation burst trong môi trường test.
2. Giữ heap đủ nhỏ để dễ quan sát áp lực allocation nhưng không gây ảnh hưởng máy dùng chung.
3. Theo dõi pacing/stall và free heap.
4. Tìm degenerated hoặc Full GC trong log nếu xảy ra.
5. Tăng heap headroom hoặc thay đổi GC worker count trong một lần thử riêng.
6. So sánh cycle duration, throughput và p99.

### Bài 4: So sánh G1 và Shenandoah

Giữ nguyên:

- JDK vendor và version.
- Heap size và CPU quota.
- Dataset và request mix.
- Warmup, measurement duration và concurrency.
- Logging/profiling overhead.

So sánh:

- p50/p95/p99 latency.
- Throughput.
- GC pause distribution.
- Concurrent GC CPU.
- Allocation pacing.
- RSS và heap committed.
- Degenerated/full GC.

Viết kết luận theo workload cụ thể. Không khái quát kết quả một ứng dụng thành kết luận cho mọi ứng dụng Java.

## 18. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Shenandoah không có STW pause | Vẫn có các pha pause để khởi tạo và hoàn tất marking/update |
| Pause time luôn bằng nhau ở mọi heap size | Pause ít phụ thuộc tổng heap hơn nhưng vẫn phụ thuộc root set, thread count và runtime |
| Mọi OpenJDK 11 đều có Shenandoah | 11u cần build-time opt-in; vendor binary có thể không bật |
| Mọi JDK 8 đều có Shenandoah | Chỉ một số downstream backport chứa collector |
| JDK 17 nghĩa là mọi vendor đều hỗ trợ | Cần kiểm tra binary, platform và support matrix |
| Shenandoah chỉ chạy trên Linux | Có port cho platform khác, nhưng mức kiểm thử và vendor support khác nhau |
| Concurrent GC không dùng CPU của ứng dụng | GC workers tranh CPU và memory bandwidth với application |
| Pacing là một STW pause | Pacing có thể stall allocation thread cục bộ |
| Không có Full GC nghĩa collector luôn khỏe | Cần xem allocation pressure, pacing, cycle time và latency |
| Generational mode có mặt ở mọi JDK Shenandoah | Mode này phụ thuộc JDK version và build; JDK 24 experimental, JDK 25 hoàn thiện |
| Một flag được nhận nghĩa vendor support production | Cần kiểm tra support policy và platform matrix riêng |
| Low pause luôn đồng nghĩa throughput cao | Barrier và concurrent work có thể giảm throughput |

## Tài liệu tham khảo

- [JEP 189: Shenandoah: A Low-Pause-Time Garbage Collector (Experimental)](https://openjdk.org/jeps/189)
- [JEP 379: Shenandoah: A Low-Pause-Time Garbage Collector](https://openjdk.org/jeps/379)
- [JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404)
- [JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521)
- [OpenJDK Shenandoah GC project: support, implementation, modes and diagnostics](https://wiki.openjdk.org/display/shenandoah/Main)
- [Red Hat build of OpenJDK 25 overview and distribution availability](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/getting_started_with_red_hat_build_of_openjdk_25/openjdk-overview)
- [Using Shenandoah with Red Hat build of OpenJDK 21](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/21/html-single/using_shenandoah_garbage_collector_with_red_hat_build_of_openjdk_21/index)
- [Oracle JDK 27 java command: Shenandoah options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Eclipse Temurin 27 release announcement and platform notes](https://adoptium.net/news/2026/10/eclipse-temurin-27-available)

## Ghi nhớ

Shenandoah là collector region-based, concurrent marking và concurrent evacuation/compaction để giảm thời gian application thread phải dừng. Nó vẫn có các pause ở những pha khởi tạo và hoàn tất, đồng thời dùng CPU, memory headroom và barrier trong lúc ứng dụng chạy. Allocation pressure cao có thể gây pacing, degenerated GC hoặc Full GC. Khả dụng phụ thuộc JDK release, vendor build, OS và CPU architecture: upstream OpenJDK 12+ có Shenandoah, 11u cần opt-in khi build và 8u phụ thuộc backport; các vendor có thể thay đổi cấu hình và support matrix. Hãy xác minh đúng binary bằng version, VM flags và GC log, sau đó benchmark pause, throughput, CPU, memory và recovery behavior trên platform triển khai thật.

