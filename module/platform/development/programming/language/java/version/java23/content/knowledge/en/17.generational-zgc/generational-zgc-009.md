# So sánh ZGC với G1 trên cùng tải

Không có garbage collector nào nhanh nhất cho mọi ứng dụng. G1 thường hướng đến sự cân bằng giữa throughput và pause tương đối đều; Generational ZGC ưu tiên pause rất ngắn bằng cách thực hiện phần lớn công việc thu gom đồng thời với application threads. Để biết collector nào phù hợp, cần chạy **cùng một workload trên cùng JDK, cùng heap và cùng tài nguyên máy**, sau đó đo cả latency, throughput, CPU và memory.

Một phép so sánh công bằng phải giữ nguyên dữ liệu, tốc độ gửi request, allocation rate, live set, cấu hình JVM chung, warmup và thời gian đo. Chỉ thay collector trong lượt baseline. Sau khi có baseline, có thể thực hiện một lượt tuning riêng cho từng collector theo cùng mục tiêu SLA và cùng ngân sách tài nguyên.

## 1. Trạng thái G1 và Generational ZGC trên JDK hiện hành

G1 và ZGC đều là collector production trong HotSpot. G1 là collector mặc định; ZGC được bật tường minh khi ứng dụng cần ưu tiên latency rất thấp.

| Collector | Cách bật trên JDK 27 | Đặc điểm chính |
| --- | --- | --- |
| G1 | Mặc định hoặc `-XX:+UseG1GC` | Generational, incremental, parallel, mostly concurrent; vẫn có các stop-the-world pause để evacuate và thu hồi vùng nhớ |
| Generational ZGC | `-XX:+UseZGC` | Thu gom generational; phần lớn công việc nặng chạy concurrent, hướng đến pause rất ngắn và có thể cần thêm CPU/heap headroom |

Generational ZGC được giới thiệu ở JDK 21 theo JEP 439. JDK 23 đặt chế độ generational làm mặc định theo JEP 474. JDK 24 loại bỏ chế độ non-generational theo JEP 490. Vì vậy, trong JDK 27 chỉ nên benchmark ZGC hiện hành bằng `-XX:+UseZGC`; không đưa cấu hình non-generational cũ vào ma trận so sánh và không dùng các tùy chọn `ZGenerational` đã bị loại bỏ.

G1 cũng là collector generational. Điểm khác biệt cần đo là chiến lược thu gom và cách phân bổ công việc giữa pause với concurrent phase, không phải so sánh một collector generational với một collector non-generational.

## 2. Khác biệt trong cách thu gom

### G1

G1 chia heap thành các region, được phân cho young hoặc old generation. Các lần young collection và mixed collection chọn một collection set rồi evacuate các object còn sống sang region khác. Công việc evacuate diễn ra trong stop-the-world pause, thường dùng nhiều GC worker song song. G1 thực hiện marking và một số công việc khác đồng thời với ứng dụng, sau đó thu hồi old regions theo từng đợt.

G1 dùng lịch sử ứng dụng và thời gian pause trước đó để dự đoán lượng công việc phù hợp cho pause tiếp theo. Mục tiêu mặc định là pause tương đối đều với throughput cao; G1 không phải real-time collector và không bảo đảm mọi pause đều nằm dưới một ngưỡng nhất định. Pause-time goal mặc định `-XX:MaxGCPauseMillis=200` là một gợi ý mềm, không phải giới hạn cứng.

### Generational ZGC

ZGC chia object theo young và old generation, tập trung thu gom object trẻ thường xuyên hơn vì nhiều object ngắn hạn sẽ chết sớm. Phần lớn công việc tốn kém được thực hiện concurrent với application threads. Các pause ngắn vẫn tồn tại, nhưng thiết kế của ZGC nhằm giữ chúng rất nhỏ và ít phụ thuộc vào dung lượng heap đang sử dụng.

Đổi lại, công việc concurrent sử dụng CPU trong khi ứng dụng đang chạy. ZGC cũng cần đủ heap headroom để phục vụ allocation trong lúc GC làm việc. Nếu live set lớn hoặc allocation rate tăng nhanh mà heap còn ít chỗ trống, ứng dụng có thể phải chờ GC hoặc gặp vấn đề về allocation. Tăng `-Xmx` thường là nút điều chỉnh quan trọng nhất của ZGC, nhưng trong bài so sánh cùng heap phải giữ nguyên giới hạn đó ở cả hai collector.

| Khía cạnh | G1 | Generational ZGC |
| --- | --- | --- |
| Ưu tiên thiết kế | Cân bằng pause và throughput | Pause rất ngắn |
| Công việc thu gom | Một phần concurrent; evacuation và thu hồi region trong STW pause | Phần lớn công việc nặng concurrent; vẫn có các pause ngắn |
| Pause | Thường dài hơn ZGC và có thể biến động theo lượng object sống cần evacuate | Thường rất ngắn; không nên coi con số tài liệu mô tả là SLA được bảo đảm |
| CPU | Dùng CPU cho concurrent work và worker trong pause | Dùng CPU cho concurrent GC trong lúc ứng dụng chạy; có thể giảm CPU còn lại cho application |
| Heap | Region-based; có thể gặp evacuation failure hoặc humongous fragmentation trong một số workload | Cần đủ chỗ cho live set và allocation trong khi GC chạy; heap headroom có ảnh hưởng lớn |
| Mục tiêu điển hình | Throughput tốt với pause tương đối đều | Ứng dụng nhạy với tail latency và pause |

Các điểm trên là đặc tính thiết kế, không phải kết quả benchmark thay cho ứng dụng cụ thể. Một workload allocation thấp, heap dư dả và ít nhạy pause có thể chạy tốt hơn với G1; một workload có yêu cầu p99/p99.9 chặt có thể hưởng lợi từ ZGC dù throughput tổng thấp hơn.

## 3. Xác định câu hỏi benchmark trước khi chạy

Trước khi chọn flags, hãy xác định hệ thống đang cần trả lời câu hỏi nào:

- Với cùng heap và cùng tải, collector nào đạt throughput cao hơn?
- Collector nào giữ p99 hoặc p99.9 latency thấp hơn?
- CPU cần thêm bao nhiêu để đạt cùng throughput?
- Heap used, heap committed và process RSS khác nhau thế nào?
- Khi tăng allocation rate hoặc live set, collector nào bắt đầu mất ổn định trước?
- Collector nào đạt SLA với chi phí tài nguyên thấp hơn?

Không nên chỉ hỏi collector nào có pause trung bình thấp hơn. Pause của GC là một thành phần trong latency end-to-end; request vẫn có thể chậm vì CPU saturation, lock contention, queueing, I/O hoặc scheduling.

## 4. Giữ nguyên các biến trong lượt baseline

Ma trận baseline chỉ thay đổi lựa chọn collector. Các biến sau phải giống nhau:

| Biến | Cách kiểm soát |
| --- | --- |
| JDK | Cùng bản JDK 27, cùng vendor, build và patch level |
| Application | Cùng artifact, cấu hình, dependency, dữ liệu và business logic |
| Workload | Cùng request mix, payload, dataset, concurrency hoặc arrival rate và thời lượng |
| Allocation | Cùng đường chạy tạo object, allocation rate, tỷ lệ sống sót và live set mục tiêu |
| Heap | Cùng `-Xms` và `-Xmx` trong lượt fixed-heap; không tăng heap riêng cho ZGC |
| CPU | Cùng máy, CPU model, core quota, affinity, NUMA và giới hạn container |
| Memory | Cùng memory limit, swap policy và giới hạn container |
| JVM | Cùng các flags chung, JIT compiler, heap options và logging |
| OS | Cùng kernel, filesystem, page size và cấu hình Transparent Huge Pages/large pages |
| Warmup | Cùng quy tắc warmup và tiêu chí đạt steady state |
| Measurement | Cùng thời gian đo, load generator, histogram, logging và công cụ giám sát |

Đừng ép cùng một giá trị `ParallelGCThreads` hoặc `ConcGCThreads` trong baseline chỉ để hai collector có số thread bằng nhau. Hai collector phân chia công việc khác nhau và ergonomics của chúng khác nhau. Trước tiên hãy để JDK tự chọn số thread theo cùng giới hạn CPU; nếu cần kiểm soát số thread, thực hiện lượt tuning riêng và ghi rõ mọi thay đổi.

## 5. Chọn heap giống nhau

### Lượt A: fixed heap để so sánh latency và throughput

Chọn một `-Xmx` đủ lớn để workload hoàn thành ổn định với cả hai collector. Dùng cùng `-Xms` và `-Xmx`; nếu muốn loại bớt nhiễu do commit memory và page fault, có thể đặt `-Xms` bằng `-Xmx` và bật `-XX:+AlwaysPreTouch` cho **cả hai** lần chạy.

Ví dụ heap 8 GB chỉ mang tính minh họa; hãy chọn kích thước phù hợp với live set và memory budget của môi trường thật:

```text
-Xms8g -Xmx8g
```

Khi `-Xms` bằng `-Xmx`, ZGC không thể uncommit heap xuống dưới mức minimum heap. Vì vậy lượt fixed-heap phù hợp để cô lập so sánh GC behavior ở cùng capacity, nhưng không dùng nó để kết luận collector nào trả memory về hệ điều hành tốt hơn.

Nếu ZGC gặp allocation stall hoặc không thể giữ workload trong giới hạn heap, hãy ghi nhận đó là kết quả của bài toán cùng heap. Không âm thầm tăng riêng `-Xmx` của ZGC rồi so trực tiếp với G1. Có thể thực hiện thêm một lượt thực dụng với cấu hình đã tuning, nhưng phải ghi rõ đây là một phép so sánh khác.

### Lượt B: memory footprint với cùng giới hạn heap

Để đánh giá memory footprint và khả năng trả bộ nhớ cho hệ điều hành, giữ cùng `-Xms` ban đầu và `-Xmx` tối đa nhưng cho phép heap co giãn. Không đặt `-Xms` bằng `-Xmx` và không dùng `AlwaysPreTouch` trong lượt này nếu mục tiêu là đo hành vi co giãn và uncommit.

ZGC mặc định uncommit vùng heap không dùng và trả memory cho hệ điều hành. Điều này giảm footprint nhưng việc commit/uncommit khi ứng dụng chạy có thể ảnh hưởng latency. G1 cũng có cơ chế điều chỉnh heap theo hành vi ứng dụng. Vì thế cần đo theo thời gian, không chỉ lấy một ảnh chụp heap tại một thời điểm.

## 6. Dùng cùng workload có ý nghĩa

Một workload benchmark tốt phải đại diện cho cách ứng dụng thật sử dụng heap. Cần tái hiện:

- **Allocation rate:** số byte hoặc object được tạo trong mỗi giây.
- **Object lifetime:** tỷ lệ object chết sớm, sống qua nhiều GC cycle và trở thành long-lived.
- **Live set:** lượng dữ liệu còn được giữ sau khi GC thu hồi garbage.
- **Object graph:** số lượng reference, cấu trúc collection, graph traversal và mức độ liên kết giữa object.
- **Object size:** tỷ lệ object nhỏ, object lớn và humongous object đối với G1.
- **Burstiness:** các đợt tăng allocation hoặc traffic đột ngột.
- **Concurrency:** số request đồng thời, số thread và cách tạo tải.
- **Idle period:** các khoảng ít tải nếu production có thời gian nghỉ.

Chạy cùng một bộ dữ liệu hoặc replay cùng trace request. Nếu chỉ chạy vòng lặp tạo object ngẫu nhiên, kết quả có thể không đại diện cho ứng dụng có cache, session, queue hoặc object graph thực tế.

### Dùng open-loop hoặc closed-loop nhất quán

Với dịch vụ request/response, open-loop load generator gửi request theo arrival rate đã định trước. Cách này giúp thấy latency tăng khi hệ thống bị nghẽn. Closed-loop generator chờ response rồi mới gửi request tiếp theo; khi server chậm, generator tự giảm tốc độ và có thể che khuất tail latency (*coordinated omission*).

Chọn mô hình giống production và dùng cùng mô hình cho G1/ZGC. Nếu cần đánh giá SLO dưới một tốc độ đến cố định, open-loop thường phù hợp hơn. Dùng histogram có khả năng ghi nhận latency theo expected interval khi công cụ hỗ trợ.

## 7. Warmup, thời gian đo và số lần lặp

Mỗi lần chạy nên khởi động một JVM mới để không mang trạng thái heap, JIT hoặc GC từ lượt trước sang lượt sau. Thực hiện warmup riêng cho từng collector trước khi bắt đầu đo.

Không chọn warmup chỉ vì đã chạy được một vài giây. Cần chờ:

1. JIT compilation và profile của application tiến gần trạng thái ổn định.
2. Cache ứng dụng và connection pool đã đạt trạng thái giống production.
3. Collector đã thực hiện đủ chu kỳ để quan sát young collection và hoạt động ở old generation.
4. Allocation rate, throughput, CPU và latency không còn xu hướng thay đổi lớn chỉ vì khởi động.

Thời gian warmup cụ thể phụ thuộc workload. Với ứng dụng có old generation lớn hoặc chu kỳ thu gom dài, warmup quá ngắn có thể chỉ đo young GC mà chưa thấy mixed collection của G1 hoặc hoạt động old generation của ZGC.

Sau warmup, đo đủ lâu để quan sát nhiều GC cycle và cả các đợt traffic cao. Chạy nhiều trial độc lập, thường tối thiểu 5 lần nếu chi phí cho phép. Đổi thứ tự chạy G1/ZGC giữa các trial (ví dụ G1–ZGC rồi ZGC–G1) để giảm ảnh hưởng do nhiệt độ CPU, background process và drift của môi trường.

Không gộp warmup vào kết quả đo. Lưu kết quả từng trial để xem độ phân tán; không chỉ báo một con số trung bình.

## 8. Cấu hình chạy baseline trên JDK 27

Dùng cùng ứng dụng, cùng heap, cùng logging và cùng JVM options chung. Chỉ thay flag chọn collector và tên file log.

G1:

```bash
java \
  -Xms8g -Xmx8g \
  -XX:+UseG1GC \
  -Xlog:gc*=info,safepoint=info:file=gc-g1.log:time,uptime,level,tags \
  -jar application.jar
```

Generational ZGC:

```bash
java \
  -Xms8g -Xmx8g \
  -XX:+UseZGC \
  -Xlog:gc*=info,safepoint=info:file=gc-zgc.log:time,uptime,level,tags \
  -jar application.jar
```

Thay `8g` bằng heap capacity được chọn cho workload. `-XX:+UseZGC` trên JDK 27 dùng Generational ZGC; không cần và không nên thêm cờ chuyển sang non-generational mode.

Trong baseline, không thêm `-XX:MaxGCPauseMillis` hoặc `-XX:SoftMaxHeapSize` riêng lẻ. Hãy để cấu hình mặc định thể hiện hành vi ban đầu của từng collector. G1 có pause-time goal mặc định 200 ms; đây là hint mềm của G1, không phải mục tiêu tương đương với pause behavior của ZGC.

## 9. Thu thập GC log và JFR

JDK 27 dùng Unified JVM Logging. Dùng cùng một cấu hình `-Xlog` cho hai collector để thu thập thời điểm GC, loại collection, heap occupancy, phase duration, CPU time và safepoint:

```bash
-Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags
```

Trong lượt chẩn đoán sâu hơn, có thể tăng mức log của các tag liên quan như `gc+heap`, `gc+phases`, `gc+cpu` hoặc `gc+ergo`. Log chi tiết hơn có thể tạo nhiều I/O và ảnh hưởng kết quả, vì vậy hãy dùng cùng mức log cho hai collector và cân nhắc một lượt benchmark riêng không bật log chi tiết để xác nhận overhead.

Có thể ghi JFR để xem CPU, allocation, memory và GC events:

```bash
-XX:StartFlightRecording=filename=run-g1.jfr,settings=default,dumponexit=true
```

Dùng cấu hình JFR tương đương cho ZGC và giữ cùng recording template. `default.jfc` thường có overhead thấp hơn cấu hình profile chi tiết. Nếu cần so sánh throughput chính xác, nên có lượt đo chính với logging tối thiểu, sau đó dùng JFR/GC log ở lượt chẩn đoán để tìm nguyên nhân khác biệt.

Không dùng các tùy chọn GC logging cũ như `-Xloggc`, `-XX:+PrintGCDetails` hoặc `-XX:+PrintGC` cho bài benchmark mới. Dùng `-Xlog` theo Unified Logging.

## 10. Metrics cần đo

Không chỉ đo thời gian pause của collector. Hãy ghi nhận cả hành vi ứng dụng và tài nguyên mà GC tiêu thụ.

| Nhóm | Metric | Cách diễn giải |
| --- | --- | --- |
| Application latency | p50, p95, p99, p99.9, max | Cho thấy trải nghiệm điển hình và tail latency; dùng histogram từ phía client hoặc application |
| Application throughput | requests/second hoặc operations/second hoàn tất thành công | Đo lượng công việc thực sự hoàn tất, không chỉ số request đã gửi |
| SLO | Số request vượt deadline, timeout và error rate | Collector có pause ngắn nhưng throughput thấp vẫn có thể không đạt SLA |
| GC pause | Số pause, p50/p95/p99/max và tổng pause time | Phân biệt tần suất pause, pause dài nhất và tổng thời gian application bị dừng |
| GC CPU | CPU time của GC, process user/system CPU và CPU-seconds trên mỗi 1.000 request | Cho thấy phần CPU GC lấy khỏi application và chi phí để đạt throughput |
| Heap | Used, committed, peak occupancy và live set sau GC | Cho biết collector sử dụng capacity ra sao và còn bao nhiêu headroom |
| Process memory | RSS, cgroup memory, native memory nếu cần | `-Xmx` không phải tổng footprint của process; còn metaspace, code cache, thread stacks, direct memory và GC metadata |
| Allocation | Bytes/second, object count, tỷ lệ sống sót/promote | Giúp giải thích vì sao collector có kết quả khác nhau |
| Stability | Allocation stall, Full GC, evacuation failure, OOM và thời gian không tiến triển | Phát hiện collector không giữ được workload trong heap hoặc CPU budget hiện tại |

Đối với latency, báo percentile và tỷ lệ vi phạm SLO thay vì chỉ báo average. Đối với CPU, báo cả phần trăm CPU và CPU time trên một đơn vị công việc; throughput thấp hơn có thể làm phần trăm CPU trông thấp dù CPU cost cho mỗi request cao.

Đối với memory, phân biệt heap used, heap committed, heap max và process RSS. Một collector có heap used thấp không nhất thiết có RSS thấp hơn vì process còn các vùng nhớ ngoài heap.

## 11. Đọc kết quả và giải thích trade-off

### Khi ZGC giảm p99/p99.9 nhưng throughput thấp hơn

Đây là trade-off có thể xảy ra và phù hợp với mục tiêu thiết kế của ZGC. Phần công việc GC concurrent tiêu thụ CPU trong lúc ứng dụng chạy, nên application có thể nhận ít CPU hơn. Nếu yêu cầu chính là response time tail thấp, chi phí throughput có thể chấp nhận được; nếu cần throughput cực đại trên CPU giới hạn, G1 có thể phù hợp hơn.

Hãy kiểm tra CPU saturation và CPU-seconds/request trước khi kết luận. Nếu ZGC làm p99 thấp nhưng CPU tăng nhiều, có thể cần thêm core hoặc giảm allocation rate.

### Khi G1 có throughput cao hơn nhưng pause dài hơn

G1 thực hiện evacuation trong stop-the-world pause và dùng concurrent work ở các giai đoạn khác. Với workload có nhiều object chết trẻ, live set vừa phải và heap đủ lớn, G1 có thể đạt throughput tốt với pause tương đối đều. Nếu p99 của ứng dụng vẫn đạt SLA, không nhất thiết phải chuyển sang ZGC chỉ vì pause ZGC thấp hơn.

Kiểm tra `-XX:MaxGCPauseMillis` như một soft goal. G1 có thể không đạt mục tiêu khi cần evacuate nhiều object sống, có allocation burst hoặc CPU bị giới hạn.

### Khi ZGC có heap occupancy cao hoặc allocation stall

ZGC cần đủ headroom để vừa chứa live set vừa đáp ứng allocation trong lúc concurrent GC đang chạy. Nếu heap quá chật, tăng `-Xmx` có thể giúp, nhưng không được thay đổi nó trong lượt baseline cùng heap. Ghi nhận hiện tượng đó và chạy lượt capacity/tuning riêng nếu muốn xác định mức heap cần thiết.

### Khi G1 xuất hiện Full GC hoặc evacuation failure

Kiểm tra log `Pause Full`, evacuation failure, concurrent marking có hoàn tất đúng lúc hay không, tỷ lệ object sống và số humongous region. Humongous allocation và fragmentation có thể làm G1 gặp áp lực ngay cả khi tổng free space nhìn qua còn nhiều. Đừng chỉ tăng pause goal để xử lý một vấn đề do heap pressure hoặc allocation pattern.

### Khi memory footprint khác nhau

So sánh theo thời gian và trong cùng trạng thái tải. ZGC mặc định có thể uncommit unused memory; việc đó có thể giảm RSS nhưng cũng có thể ảnh hưởng latency khi commit lại. G1 có cơ chế sizing riêng. Hãy kiểm tra cả heap committed, RSS và memory limit của container, đồng thời xác nhận hai lần chạy có cùng `-Xms`, `-Xmx` và chính sách pre-touch.

## 12. Baseline và lượt tuning là hai câu hỏi khác nhau

Sau khi chạy baseline, có thể tuning từng collector để đạt cùng mục tiêu ứng dụng. Đây là lượt so sánh cấu hình tốt nhất trong một ngân sách tài nguyên, không còn là phép thử chỉ thay một flag.

| Collector | Hướng tuning thường xem xét | Điều cần ghi lại |
| --- | --- | --- |
| G1 | Thay pause-time goal nếu SLA yêu cầu; xem GC log để xác định young/mixed pause, remembered set, humongous object và Full GC | Mọi thay đổi `MaxGCPauseMillis`, heap và flags G1; ghi rõ throughput/pause thay đổi thế nào |
| ZGC | Bảo đảm `-Xmx` đủ live set và headroom; đánh giá `SoftMaxHeapSize` nếu cần một soft ceiling; xem allocation rate và concurrent GC CPU | Heap headroom, soft limit, CPU, allocation stalls và RSS |

Oracle khuyến nghị bắt đầu với G1 mặc định, chỉ đặt pause goal hoặc heap size nếu cần. Tránh cố định young generation bằng `-Xmn` hoặc các tùy chọn tương tự vì điều đó can thiệp vào khả năng G1 tự điều chỉnh pause. Với ZGC, tăng heap có thể cải thiện khả năng đáp ứng allocation nhưng làm tăng memory budget. Không áp dụng flags tuning của một collector cho collector còn lại.

Khi cần so sánh ở cùng ngân sách máy, giữ nguyên CPU quota và memory limit của container. Có thể cho từng collector dùng heap size khác nhau trong một thí nghiệm riêng để tìm cấu hình tốt nhất nằm trong cùng memory budget; phải ghi rõ heap không còn bằng nhau và không trộn kết quả đó với baseline cùng heap.

## 13. Bảng ghi kết quả benchmark

Không điền số liệu giả định. Dùng bảng sau để ghi từng trial và tổng hợp sau khi chạy trên môi trường mục tiêu:

| Metric | G1 | Generational ZGC | Chênh lệch / nhận xét |
| --- | ---: | ---: | --- |
| Throughput (req/s) | — | — | — |
| Latency p50 | — | — | — |
| Latency p95 | — | — | — |
| Latency p99 | — | — | — |
| Latency p99.9 | — | — | — |
| SLO violations (%) | — | — | — |
| GC pause p99 | — | — | — |
| Max GC pause | — | — | — |
| Tổng STW pause / thời gian đo | — | — | — |
| GC CPU time | — | — | — |
| Process CPU time / 1.000 request | — | — | — |
| Peak heap used | — | — | — |
| Peak heap committed | — | — | — |
| Peak process RSS | — | — | — |
| Allocation rate | — | — | — |
| Full GC / allocation stall / OOM | — | — | — |

Ghi kèm JDK build, OS/kernel, CPU, container quota, `-Xms`, `-Xmx`, JVM flags, workload version, load profile, warmup duration, measurement duration và số trial. Nếu không ghi các thông tin này, kết quả khó tái lập và không đủ căn cứ để chọn collector.

## 14. Những lỗi làm phép so sánh thiếu công bằng

- **Dùng JDK khác nhau:** khác biệt compiler, runtime và GC implementation có thể bị nhầm thành khác biệt giữa collector.
- **Heap không bằng nhau:** collector được cấp heap lớn hơn có thể có lợi thế rõ rệt về GC frequency và headroom.
- **Tuning một bên trước:** so G1 đã tune với ZGC mặc định (hoặc ngược lại) không phải baseline.
- **Warmup quá ngắn:** chưa quan sát JIT steady state, mixed collection hoặc old-generation activity.
- **Chỉ đo average latency:** tail latency và SLO violation có thể xấu dù average tốt.
- **Dùng closed-loop load cho SLA open-loop:** generator tự giảm tốc khi server chậm và che khuất tail latency.
- **Không đo CPU:** ZGC có thể giảm pause nhưng tiêu thụ thêm CPU concurrent.
- **Chỉ nhìn heap used:** bỏ qua committed memory, RSS, native memory và cgroup limit.
- **Chạy một trial duy nhất:** không thấy ảnh hưởng của JIT, OS scheduling, CPU frequency và background workload.
- **Dùng GC log khác nhau:** mức log và I/O không đồng đều có thể ảnh hưởng latency và throughput.
- **So ZGC non-generational cũ:** chế độ này đã bị loại bỏ từ JDK 24; không phải lựa chọn trên JDK 27.
- **Coi pause goal là giới hạn cứng:** G1 chỉ cố gắng đáp ứng pause-time hint; không bảo đảm mọi pause đều dưới giá trị đó.
- **Đưa số liệu microbenchmark thành kết luận production:** workload nhỏ không thể đại diện cho allocation, live set, burst và I/O của ứng dụng thật.

## 15. Quy trình thực hiện

1. Chọn đúng JDK 27 build và môi trường máy/container đại diện production.
2. Tạo một workload cố định, lưu dữ liệu và cấu hình load generator.
3. Chọn `-Xms` và `-Xmx` giống nhau; xác nhận heap đủ cho live set dự kiến.
4. Chạy G1 và Generational ZGC bằng cùng JVM options chung, chỉ đổi collector flag.
5. Warmup từng JVM đến steady state và quan sát nhiều GC cycle.
6. Đo cùng thời gian và cùng load profile; lặp nhiều trial và đổi thứ tự chạy.
7. Thu thập application latency/throughput, GC pause, CPU, heap, RSS và lỗi.
8. So sánh percentile, SLO, CPU cost và memory footprint; xác định trade-off phù hợp yêu cầu.
9. Chạy lượt tuning riêng nếu baseline chưa đạt SLA; giữ cùng CPU/memory budget và ghi mọi flags thay đổi.
10. Xác nhận kết quả trên workload production-like trước khi quyết định đổi collector.

G1 là điểm bắt đầu hợp lý cho nhiều ứng dụng vì nó mặc định cân bằng throughput và pause. Generational ZGC đáng thử khi tail latency là yêu cầu quan trọng và ứng dụng có đủ CPU cùng heap headroom. Kết luận đúng phải dựa trên cùng workload, cùng JDK, cùng heap và số liệu lặp lại; pause thấp nhất riêng lẻ chưa đủ để chứng minh một collector phù hợp hơn.

## Tài liệu tham khảo

- [Available Collectors — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html) — G1 mặc định, mục tiêu và hướng dẫn chọn collector.
- [G1 Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — region, young/mixed collections, pause và cơ chế evacuation.
- [G1 Garbage Collector Tuning — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — baseline, pause goal, throughput, Full GC và logging.
- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — Generational ZGC hiện hành, heap headroom, `SoftMaxHeapSize` và uncommit.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseG1GC`, `-XX:+UseZGC`, pause goal và Unified Logging.
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — JFR, JDK Mission Control, CPU, memory và GC diagnostics.
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — giới thiệu Generational ZGC trong JDK 21.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — đặt generational mode làm mặc định trong JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — loại bỏ non-generational mode trong JDK 24.
- [JMH — Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/) — framework benchmark cho JVM; phù hợp cho microbenchmark, còn benchmark GC ứng dụng cần workload đại diện và thời gian đủ dài.
