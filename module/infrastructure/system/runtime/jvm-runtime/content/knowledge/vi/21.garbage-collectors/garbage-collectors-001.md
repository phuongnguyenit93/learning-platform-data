# Lựa chọn collector theo độ trễ, thông lượng, bộ nhớ và CPU

Không có garbage collector nào tốt nhất cho mọi ứng dụng Java. Mỗi collector cân bằng khác nhau giữa thời gian dừng ứng dụng, thông lượng, lượng bộ nhớ phụ trợ và CPU dành cho công việc GC. Collector tối ưu tail latency có thể tiêu thụ thêm CPU hoặc heap headroom; collector tối ưu throughput có thể tạo pause dài hơn; collector footprint nhỏ có thể phù hợp với ứng dụng nhẹ nhưng không mở rộng tốt khi heap và live set tăng.

Lựa chọn collector cần bắt đầu từ mục tiêu dịch vụ và workload thực tế. Hãy đo p95/p99 latency, throughput, GC pause, allocation rate, live set sau GC, heap headroom, CPU và giới hạn container. Sau đó so sánh các collector trên cùng JDK, phần cứng, cấu hình heap và workload. Đừng chọn chỉ từ một con số pause trung bình hoặc một benchmark tổng hợp.

Bài học này so sánh Serial GC, Parallel GC, G1, ZGC và Shenandoah; giải thích trade-off giữa độ trễ, thông lượng, bộ nhớ và CPU; đồng thời đưa ra quy trình thử nghiệm, đọc GC log và ra quyết định có thể kiểm chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt latency, throughput, memory footprint và CPU cost trong bài toán GC.
2. Giải thích vì sao một collector có pause thấp vẫn có thể làm giảm throughput hoặc tăng tài nguyên.
3. So sánh đặc điểm chính của Serial GC, Parallel GC, G1, ZGC và Shenandoah.
4. Chọn collector ban đầu theo SLA, heap size, live set, allocation rate và CPU quota.
5. Đọc các metric GC cần thiết để đánh giá collector.
6. Phân biệt pause time với thời gian đi tới safepoint và các nguyên nhân latency khác.
7. Thiết kế benchmark công bằng giữa nhiều collector.
8. Điều chỉnh heap và GC flags theo bằng chứng thay vì tuning tùy tiện.
9. Nhận diện khi vấn đề nằm ở allocation churn, object retention, CPU starvation hoặc native memory.
10. Đưa ra quyết định collector dựa trên kết quả đo và yêu cầu vận hành.

## 1. Bốn chiều cần cân nhắc khi chọn collector

### 1.1. Độ trễ (latency)

Latency là thời gian một request hoặc tác vụ hoàn tất. Với ứng dụng tương tác, tail latency thường quan trọng hơn trung bình. Một pause GC dài có thể làm nhiều request đang chạy bị chậm cùng lúc, làm p99 tăng dù phần lớn thời gian JVM hoạt động bình thường.

Các số liệu nên theo dõi:

- p50: độ trễ trung vị.
- p95 và p99: độ trễ ở phần đuôi phân bố.
- Maximum hoặc các outlier có ý nghĩa vận hành.
- GC pause p50/p95/p99/max.
- Số lần pause và tổng thời gian pause trong cửa sổ quan sát.

Pause trung bình thấp không bảo đảm tail latency tốt. Một pause hiếm nhưng rất dài vẫn có thể vi phạm SLA.

### 1.2. Thông lượng (throughput)

Throughput là lượng công việc hoàn tất trong một đơn vị thời gian, ví dụ request/giây, message/giây hoặc batch records/giây.

GC tiêu tốn CPU và thời gian thực thi. Trong stop-the-world collector, ứng dụng không tiến triển Java code trong pause. Trong concurrent collector, ứng dụng vẫn chạy nhưng phải chia CPU và memory bandwidth với GC worker.

Vì vậy, collector có pause ngắn chưa chắc có throughput cao. Nếu GC concurrent tiêu thụ nhiều CPU trong lúc tải cao, ứng dụng có thể xử lý ít request hơn dù các pause ngắn.

### 1.3. Bộ nhớ (memory footprint và headroom)

Cần phân biệt:

- Heap max: giới hạn Java heap.
- Heap committed: dung lượng JVM đã commit để sử dụng.
- Live set: lượng dữ liệu còn reachable sau collection phù hợp.
- GC overhead: remembered sets, marking metadata, evacuation reserve, forwarding/relocation metadata hoặc cấu trúc riêng của collector.
- Native memory: thread stacks, metaspace, code cache, direct buffers và thư viện native.
- Container/process limit: ngân sách bộ nhớ tổng thể mà process phải tuân thủ.

Concurrent collector thường cần thêm headroom để vừa duy trì object đang sống, vừa cấp phát object mới, vừa xử lý collection đồng thời. Nếu heap sát giới hạn, collector có thể gặp allocation stall, evacuation failure hoặc phải kích hoạt pha fallback có pause dài hơn.

Không đánh giá memory cost chỉ bằng heap used. Hãy theo dõi process RSS/working set, container memory và native memory khi có thể.

### 1.4. CPU

GC sử dụng CPU để quét root, đánh dấu object, sao chép/di chuyển object, xử lý reference và duy trì metadata.

- Collector parallel có thể dùng nhiều core trong pause để rút ngắn thời gian collection.
- Collector concurrent dùng CPU trong khi application thread vẫn chạy.
- Collector serial giảm chi phí điều phối worker nhưng chỉ có một worker thực hiện công việc GC chính.
- CPU quota thấp có thể làm collector concurrent thiếu CPU và kéo dài chu kỳ collection.
- CPU saturation do ứng dụng có thể khiến GC không đủ tài nguyên để hoàn tất công việc đúng hạn.

Hãy đo CPU theo process/container và theo thời điểm GC. CPU trung bình thấp trong một cửa sổ dài không loại trừ throttling đúng lúc xảy ra pause.

## 2. Mô hình hoạt động của các nhóm collector

### 2.1. Stop-the-world

Stop-the-world (STW) là pha mà các application thread liên quan bị dừng để JVM thực hiện công việc cần trạng thái heap/thread ổn định.

Serial và Parallel có các collection chính theo mô hình STW. G1 cũng có các pha STW, đặc biệt là young/mixed evacuation pauses, dù nó đồng thời thực hiện marking và một số công việc khác theo cách concurrent.

STW không tự động có nghĩa collector kém. Một pha pause ngắn và ít xảy ra có thể là lựa chọn tốt nếu ứng dụng ưu tiên throughput.

### 2.2. Parallel collection

Parallel GC chia công việc collection cho nhiều GC worker. Trong các pha collection STW, nhiều core có thể cùng làm việc để hoàn tất nhanh hơn.

Parallel GC hướng tới throughput. Đổi lại, ứng dụng vẫn dừng trong collection; pause có thể dài nếu heap/live set lớn hoặc CPU không đủ.

### 2.3. Concurrent collection

Concurrent collector thực hiện một phần công việc GC trong lúc application thread tiếp tục chạy. Điều này có thể giảm thời gian pause, nhưng GC và ứng dụng cạnh tranh CPU, cache và memory bandwidth.

Concurrent không có nghĩa không có pause. Collector vẫn cần các pha đồng bộ ngắn, xử lý root hoặc hoàn tất công việc di chuyển object. Mục tiêu là kiểm soát pause và tail latency theo đặc điểm của collector.

### 2.4. Không thể so sánh collector bằng một metric duy nhất

Một collector có thể có:

- Pause thấp hơn nhưng CPU cao hơn.
- Throughput cao hơn nhưng p99 pause lớn hơn.
- Heap headroom yêu cầu lớn hơn.
- Memory overhead lớn hơn.
- Hành vi khác khi live set gần bằng heap max.
- Kết quả khác nhau theo allocation rate và kích thước object.

Phải xem toàn bộ mục tiêu của dịch vụ, không tối ưu một chỉ số trong khi làm hỏng chỉ số khác.

## 3. So sánh các collector phổ biến

### 3.1. Serial GC

Serial GC thực hiện công việc collection chính bằng một GC worker. Các pha collection là STW.

**Điểm mạnh**

- Mô hình đơn giản, ít chi phí phối hợp nhiều GC worker.
- Footprint và số lượng worker thấp.
- Có thể phù hợp với heap nhỏ, ứng dụng nhẹ hoặc môi trường chỉ được cấp ít CPU.
- Dễ dùng làm baseline cho một số workload nhỏ.

**Giới hạn**

- Không chia công việc GC qua nhiều core.
- Pause có thể tăng khi heap, live set hoặc số reference tăng.
- Không phải lựa chọn thường dùng cho dịch vụ server cần latency ổn định dưới tải lớn.

**Cân nhắc khi**

Ứng dụng nhỏ, heap nhỏ, allocation rate vừa phải, CPU giới hạn và kết quả đo cho thấy pause đáp ứng SLA.

### 3.2. Parallel GC

Parallel GC (trong HotSpot thường được chọn bằng `-XX:+UseParallelGC`) sử dụng nhiều GC worker cho các pha collection chính. Mục tiêu chủ yếu là throughput.

**Điểm mạnh**

- Tận dụng nhiều core để xử lý collection STW.
- Có thể đạt throughput cao khi GC work lớn và CPU có sẵn.
- Thường phù hợp với batch, job tính toán hoặc dịch vụ ưu tiên tổng lượng công việc hoàn tất.

**Giới hạn**

- Application thread vẫn dừng trong các pha collection.
- Pause có thể dài hơn mục tiêu của dịch vụ latency-sensitive.
- GC worker có thể cạnh tranh CPU với ứng dụng, đặc biệt trong container có quota thấp.

**Cân nhắc khi**

Thông lượng quan trọng hơn tail latency, máy có nhiều CPU thực sự được cấp và pause đo được vẫn nằm trong giới hạn chấp nhận.

### 3.3. G1 GC

G1 (Garbage-First) chia heap thành các region. Nó thu gom các vùng trẻ và chọn các vùng già có lợi ích thu hồi tốt để tạo collection set. G1 thực hiện marking concurrent và các pha evacuation STW.

**Điểm mạnh**

- Cân bằng giữa throughput và pause trên nhiều workload server.
- Có thể ưu tiên các vùng có nhiều garbage để thu hồi hiệu quả.
- Có cơ chế dự đoán pause và điều chỉnh collection set theo mục tiêu thời gian dừng.
- Phù hợp với nhiều ứng dụng có heap từ vừa tới lớn.

**Giới hạn**

- Vẫn có STW pauses; mục tiêu pause không phải cam kết cứng.
- Remembered sets, region metadata và evacuation reserve tạo overhead.
- Khi live set cao hoặc không đủ to-space, evacuation có thể gặp khó khăn.
- Cần CPU và headroom để thực hiện marking/cleanup concurrent.

**Cân nhắc khi**

Cần lựa chọn cân bằng, muốn quản lý pause có mục tiêu và workload server có allocation/heap tương đối đa dạng. G1 là lựa chọn baseline hợp lý trên nhiều cấu hình HotSpot hiện đại, nhưng vẫn phải benchmark.

### 3.4. ZGC

ZGC là collector tập trung vào latency thấp, thực hiện nhiều công việc quan trọng theo cách concurrent và có các pha pause ngắn. Các chi tiết implementation và chế độ generational thay đổi theo phiên bản JDK.

**Điểm mạnh**

- Thiết kế nhằm giữ pause ngắn ngay cả với heap lớn.
- Có thể phù hợp với dịch vụ có yêu cầu tail latency chặt.
- Di chuyển object và xử lý nhiều công việc GC concurrent trong lúc ứng dụng chạy.

**Giới hạn**

- Cần CPU để chạy concurrent GC work.
- Cần heap headroom đủ để ứng dụng tiếp tục cấp phát trong lúc GC làm việc.
- Memory/metadata overhead và throughput trade-off phụ thuộc workload, JDK và cấu hình.
- Khi CPU bị throttling hoặc allocation rate vượt khả năng thu gom, ứng dụng vẫn có thể bị chậm hoặc gặp allocation stall.

**Cân nhắc khi**

SLA yêu cầu pause rất thấp, heap/live set lớn hoặc pause của collector khác không đáp ứng mục tiêu, đồng thời môi trường có CPU và memory headroom đủ. Xác minh phiên bản JDK và nền tảng hỗ trợ.

### 3.5. Shenandoah

Shenandoah là collector latency-oriented, thực hiện marking và compaction concurrent ở mức lớn, với các pha pause ngắn để phối hợp trạng thái.

**Điểm mạnh**

- Hướng tới pause thấp và giảm phụ thuộc của pause vào kích thước heap.
- Có thể phù hợp với dịch vụ nhạy tail latency.
- Concurrent compaction giúp thu hồi và sắp xếp bộ nhớ trong lúc ứng dụng tiếp tục chạy.

**Giới hạn**

- Concurrent work sử dụng CPU và memory bandwidth.
- Có overhead riêng và cần headroom để collection tiến triển.
- Tính khả dụng, hỗ trợ platform và đặc điểm build phụ thuộc JDK/vendor.
- Kết quả phụ thuộc mạnh vào workload, allocation rate và CPU quota.

**Cân nhắc khi**

Cần latency thấp, Shenandoah được hỗ trợ trong JDK đang dùng và benchmark trên môi trường thật chứng minh lợi ích so với G1/ZGC.

### 3.6. Bảng so sánh định hướng

| Collector | Mục tiêu thường gặp | Pause | CPU | Memory/headroom | Workload thường cân nhắc |
|---|---|---|---|---|---|
| Serial | Đơn giản, footprint nhỏ | STW; có thể tăng khi heap/live set lớn | Một GC worker chính | Thường ít overhead worker | Ứng dụng nhỏ, ít CPU |
| Parallel | Throughput | STW; phụ thuộc khối lượng collection | Dùng nhiều worker trong pause | Cần heap phù hợp, worker stack/metadata | Batch, throughput-oriented |
| G1 | Cân bằng và kiểm soát pause | STW pauses cùng concurrent phases | Cần CPU cho cả app và concurrent GC | Region/remembered-set overhead, evacuation reserve | Server workload đa dạng |
| ZGC | Latency thấp | Thiết kế pause rất ngắn; vẫn có pause | Concurrent CPU đáng kể | Cần headroom và metadata | Tail latency chặt, heap lớn |
| Shenandoah | Latency thấp | Thiết kế pause ngắn; vẫn có pause | Concurrent CPU đáng kể | Cần headroom và metadata | Dịch vụ latency-sensitive |

Bảng này chỉ là định hướng. Không có thứ hạng cố định cho mọi phiên bản, CPU, heap và workload.

## 4. Ma trận lựa chọn theo ưu tiên

### 4.1. Ưu tiên throughput

Nếu mục tiêu chính là hoàn tất nhiều công việc nhất trong một khoảng thời gian:

1. Bắt đầu benchmark với Parallel GC.
2. So sánh với G1 nếu cần kiểm soát pause tốt hơn.
3. Đo GC CPU, application CPU và tổng throughput.
4. Xác minh pause không làm batch window hoặc timeout vượt giới hạn.
5. Kiểm tra CPU quota có đủ cho số GC worker được chọn hay không.

Parallel GC có thể là lựa chọn tốt cho batch, nhưng nếu pause quá dài làm downstream timeout hoặc queue dồn lại, lợi thế throughput tổng thể có thể biến mất.

### 4.2. Cân bằng latency và throughput

Nếu dịch vụ cần cả throughput tốt và tail latency có kiểm soát:

1. Bắt đầu với G1 trên JDK HotSpot phù hợp.
2. Đo p95/p99 request latency và GC pause distribution.
3. Kiểm tra live set, allocation rate và CPU.
4. Nếu pause vẫn vượt SLA sau khi loại trừ nguyên nhân khác, benchmark ZGC hoặc Shenandoah nếu được hỗ trợ.
5. Chọn cấu hình đáp ứng cả latency lẫn throughput.

Không nên chuyển sang concurrent collector chỉ vì một pause riêng lẻ. Trước hết phải xác định pause đó do GC work, TTSP, CPU starvation hay một nguyên nhân khác.

### 4.3. Ưu tiên latency rất thấp

Nếu request timeout chặt hoặc một pause dài gây thiệt hại lớn:

- Đánh giá ZGC và Shenandoah.
- Đo tail latency dưới tải peak, không chỉ khi idle.
- Cấp CPU và heap headroom đủ cho concurrent work.
- Theo dõi allocation stalls, GC cycles và memory overhead.
- Xác nhận pause thực tế trong môi trường production-like.

Collector latency-oriented giảm thời gian dừng theo thiết kế nhưng không thể loại bỏ mọi nguồn latency như lock contention, scheduling, I/O, safepoint coordination hoặc CPU saturation.

### 4.4. Ưu tiên footprint và môi trường ít CPU

Nếu ứng dụng nhỏ hoặc container chỉ được cấp một lượng CPU hạn chế:

- Đánh giá Serial GC.
- Tránh bật quá nhiều GC worker khi CPU quota thấp.
- Theo dõi pause khi heap và live set tăng.
- So sánh với G1/Parallel nếu workload lớn dần.

Một collector ít worker có thể tiết kiệm overhead, nhưng không nên mặc định Serial sẽ tốt hơn khi heap tăng.

### 4.5. Quyết định theo workload, không theo nhãn ứng dụng

"Web service", "batch" hoặc "microservice" không đủ để quyết định collector. Hai web service có thể có allocation rate, live set, CPU quota và SLA rất khác nhau.

Hãy mô tả workload bằng số liệu:

- Request/message rate.
- Concurrency.
- Allocation bytes/second.
- Live set sau GC.
- Heap max và memory limit.
- CPU quota và mức saturation.
- p95/p99 latency mục tiêu.
- Thời gian batch window hoặc throughput mục tiêu.

## 5. Các metric phải đo trước khi chọn

### 5.1. Application latency

Thu thập p50, p95, p99 và outlier theo endpoint hoặc loại tác vụ. Đánh dấu timestamp của GC pause để correlate với latency.

Nếu p99 tăng nhưng không trùng với GC pause, điều tra thêm lock, thread scheduling, network, storage, queueing và safepoint.

### 5.2. GC pause

Theo dõi:

- Pause count.
- Pause total.
- Pause average.
- p95/p99/max pause.
- Loại collection và phase.
- Thời điểm pause.
- Tỷ lệ thời gian dừng trong cửa sổ.

Đừng chỉ dùng average. Một collector có average thấp nhưng thỉnh thoảng full GC dài có thể không đạt SLA.

### 5.3. Allocation rate

Allocation rate là tốc độ tạo object, thường tính bằng bytes/second. Nó ảnh hưởng tốc độ lấp đầy heap và tần suất GC.

Allocation rate cao có thể là workload hợp lệ hoặc allocation churn. Nếu nhiều object ngắn hạn được tạo liên tục, giảm object churn có thể cải thiện throughput bất kể collector nào đang dùng.

### 5.4. Live set và retention

Live set là lượng object còn reachable sau collection phù hợp. Nó quyết định phần heap không thể thu hồi và ảnh hưởng khả năng cấp phát trong tương lai.

Nếu post-GC baseline tăng qua thời gian, điều tra cache, queue, session, static reference và object retention. Đổi collector không sửa memory leak.

### 5.5. Promotion và old-generation pressure

Với generational collector, theo dõi promotion rate và occupancy của old generation. Promotion cao có thể làm old collection diễn ra thường xuyên hơn.

Các collector không cùng hiển thị generation theo một cách. ZGC/Shenandoah và các chế độ generational của chúng có cấu trúc/metric riêng theo JDK. Dùng metric mà collector thực tế cung cấp, không áp dụng cứng tên pool của G1/Serial.

### 5.6. CPU và throttling

Đo:

- Process CPU và container CPU.
- CPU throttled time/throttled periods.
- GC worker activity nếu có.
- Run queue hoặc scheduling delay.
- CPU saturation trong các GC phase.

Concurrent collector cần CPU trong lúc ứng dụng chạy. Nếu quota không đủ, concurrent cycle có thể kéo dài, làm heap headroom giảm và tăng nguy cơ allocation stall.

### 5.7. Memory headroom

Theo dõi heap used/committed/max, live set, RSS và container memory limit. Concurrent collector cần không gian để tiếp tục cấp phát trong khi GC đang xử lý.

Nếu heap max gần bằng container memory limit mà không dành chỗ cho native memory, process có thể bị OOMKilled dù Java heap chưa đầy.

## 6. Đọc GC log để hiểu hành vi collector

### 6.1. Bật unified logging

Trên JDK 9 trở lên, có thể bật GC và safepoint log:

~~~bash
-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Có thể bật thêm thông tin heap khi điều tra:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Mức debug có thể tạo log lớn và overhead I/O. Chỉ bật trong thời gian phù hợp và cấu hình rotation/lưu trữ.

### 6.2. Đọc loại collection và pause

Log giúp trả lời:

- Collector nào đang chạy?
- Collection xảy ra vì allocation pressure, humongous allocation hay lý do khác?
- Young, mixed hay full collection?
- Pause kéo dài bao lâu?
- Heap trước/sau collection thay đổi thế nào?
- Có evacuation failure, allocation stall hoặc full GC không?
- Concurrent cycle bắt đầu và kết thúc khi nào?

Tên phase và cách hiển thị phụ thuộc collector/JDK. Không áp dụng cách đọc log G1 cho ZGC hoặc Shenandoah mà không hiểu event tương ứng.

### 6.3. Phân biệt thời gian đi tới safepoint với thời gian GC pause

Khi safepoint log cung cấp breakdown, tách:

- Time-to-safepoint: thời gian đưa các thread cần thiết tới trạng thái an toàn.
- Time-at-safepoint: thời gian VM operation thực hiện công việc khi các thread đã dừng.

Nếu TTSP chiếm phần lớn, thay collector có thể không giải quyết nguyên nhân. Điều tra scheduling, CPU throttling, thread chưa tới poll hoặc đường thực thi đặc biệt.

Nếu phần at-safepoint chiếm ưu thế và operation là GC, phân tích collector phase, live set và heap. Nếu operation không phải GC, điều tra subsystem tương ứng.

### 6.4. Ví dụ minh họa

Giả sử hai cấu hình có số liệu trong cùng workload:

| Metric | Cấu hình A | Cấu hình B |
|---|---:|---:|
| p99 request latency | 180 ms | 95 ms |
| Tổng GC pause / phút | 1.8 s | 0.35 s |
| Throughput | 8.000 req/s | 7.400 req/s |
| Process CPU | 68% | 82% |
| Peak RSS | 3.1 GiB | 3.8 GiB |

Diễn giải:

- B giảm tail latency và tổng pause rõ rệt.
- B cũng dùng CPU và memory cao hơn.
- Nếu SLA latency là ưu tiên tuyệt đối và container còn headroom, B có thể là lựa chọn tốt.
- Nếu CPU và memory limit chặt hoặc throughput là ưu tiên, cần đánh giá trade-off.
- Không thể kết luận chỉ từ bảng này nếu số lần chạy, warm-up và điều kiện tải không tương đương.

Đây là số liệu giả lập để minh họa phương pháp so sánh, không phải kết quả benchmark của một collector cụ thể.

## 7. Quy trình benchmark collector công bằng

### Bước 1 — Định nghĩa mục tiêu và giới hạn

Ghi rõ:

- SLA p95/p99.
- Throughput tối thiểu.
- CPU limit.
- Container memory limit.
- Heap max dự kiến.
- Batch completion window nếu có.
- Giới hạn pause tối đa có thể chấp nhận.

### Bước 2 — Ghi lại baseline

Trước khi đổi collector, thu thập:

- JDK vendor/version và OS/architecture.
- JVM flags thực tế.
- Heap max/committed/used.
- GC log và JFR.
- CPU, throttling, RSS/container memory.
- Application latency và throughput.
- Allocation rate và post-GC live set.

### Bước 3 — Chọn các ứng viên phù hợp

Không cần benchmark mọi collector. Chọn theo ràng buộc:

- Serial khi footprint và CPU rất hạn chế, workload nhỏ.
- Parallel khi throughput là ưu tiên và CPU có sẵn.
- G1 khi cần cân bằng.
- ZGC/Shenandoah khi tail latency rất thấp là yêu cầu quan trọng và platform hỗ trợ.

### Bước 4 — Giữ điều kiện thử nghiệm giống nhau

Giữ cố định:

- Cùng JDK build nếu so sánh collector trong một runtime.
- Cùng máy hoặc container resource limits.
- Cùng heap max và chính sách heap hợp lý.
- Cùng dataset, request mix và concurrency.
- Cùng thời gian warm-up.
- Cùng thời lượng chạy.
- Cùng cách thu metric.

Nếu thay heap size hoặc CPU quota cùng lúc với collector, sẽ khó xác định nguyên nhân cải thiện.

### Bước 5 — Warm-up và chạy nhiều lần

JIT compilation, class loading, cache và background activity ảnh hưởng kết quả. Chạy warm-up trước khi lấy số liệu; lặp lại các lần đo trong điều kiện tương đương.

Không chỉ lấy một lần chạy thuận lợi. So sánh median và phân bố giữa các lần chạy, đồng thời ghi nhận outlier.

### Bước 6 — Chạy tải đại diện và peak

Benchmark phải bao gồm:

- Tải bình thường.
- Tải peak.
- Burst allocation.
- Live set gần mức thực tế.
- Thời gian chạy đủ dài để quan sát nhiều GC cycle.
- Các tác vụ batch hoặc maintenance nếu chúng ảnh hưởng cùng JVM.

Một collector có thể tốt ở tải thấp nhưng mất headroom hoặc throughput khi peak.

### Bước 7 — So sánh nhiều chiều

| Nhóm | Chỉ số cần so sánh |
|---|---|
| Latency | p50/p95/p99/max của request và GC pause |
| Throughput | request/second hoặc records/second |
| CPU | process CPU, GC CPU, throttling |
| Memory | heap used/committed/max, RSS, container memory |
| GC behavior | cycle frequency, pause total, concurrent duration, allocation stall |
| Stability | full GC, OOM, evacuation failure, timeout, error rate |

### Bước 8 — Chọn cấu hình đáp ứng ràng buộc

Loại cấu hình vi phạm hard limit trước, ví dụ OOM, container kill hoặc p99 vượt SLA. Trong các cấu hình còn lại, chọn cấu hình cân bằng tốt nhất với mục tiêu của dịch vụ.

Ghi lại lý do lựa chọn và dữ liệu benchmark để lần nâng JDK hoặc thay workload có thể đánh giá lại.

## 8. Các ví dụ lựa chọn theo tình huống

### 8.1. Ứng dụng command-line nhỏ

Đặc điểm:

- Heap nhỏ.
- Ít request đồng thời.
- CPU giới hạn.
- Không có SLA tail latency phức tạp.

Hướng đánh giá:

1. Bắt đầu với collector mặc định của JDK.
2. Benchmark Serial GC nếu footprint và CPU là ưu tiên.
3. Theo dõi pause và startup time.
4. Giữ cấu hình đơn giản nếu kết quả đáp ứng yêu cầu.

### 8.2. Batch processing

Đặc điểm:

- Xử lý lượng dữ liệu lớn.
- Throughput quan trọng.
- Có thể chấp nhận pause nếu tổng thời gian hoàn tất đạt mục tiêu.
- Máy có nhiều core được cấp.

Hướng đánh giá:

1. Benchmark Parallel GC.
2. So sánh G1 nếu pause ảnh hưởng batch window hoặc downstream.
3. Đo GC CPU và application CPU.
4. Kiểm tra live set và heap headroom.
5. Đánh giá tổng records/second thay vì chỉ pause.

### 8.3. Web service cần cân bằng

Đặc điểm:

- Request liên tục.
- p99 quan trọng.
- Throughput vẫn phải đạt mục tiêu.
- Workload có allocation và live set thay đổi.

Hướng đánh giá:

1. Dùng G1 làm baseline hợp lý trên HotSpot hiện đại.
2. Đo p99 request latency và pause distribution.
3. Nếu GC pause là nguyên nhân chính và vẫn vi phạm SLA, benchmark ZGC/Shenandoah.
4. So sánh CPU và RSS cùng với latency.
5. Không thay collector nếu latency spike chủ yếu do lock, network hoặc TTSP.

### 8.4. Dịch vụ latency rất thấp với heap lớn

Đặc điểm:

- Một pause dài ảnh hưởng trực tiếp SLA.
- Heap/live set lớn.
- Có CPU và memory headroom.

Hướng đánh giá:

1. Benchmark ZGC và/hoặc Shenandoah nếu JDK hỗ trợ.
2. Dùng tải peak và live set gần production.
3. Theo dõi concurrent GC CPU và allocation stalls.
4. Đảm bảo container memory đủ cho heap cộng native/GC overhead.
5. Xác minh tail latency thực tế qua nhiều chu kỳ.

### 8.5. Container chỉ có ít CPU

Đặc điểm:

- CPU quota nhỏ.
- Concurrent GC có thể tranh CPU với ứng dụng.
- GC worker song song có thể bị throttling.

Hướng đánh giá:

1. Đo throttling trước khi đổi collector.
2. Benchmark Serial, G1 hoặc Parallel với worker count phù hợp.
3. Đánh giá concurrent collector chỉ khi CPU còn headroom.
4. Theo dõi application throughput trong lúc GC chạy.
5. Không đặt số GC worker theo số core của host nếu container chỉ được cấp một phần CPU.

## 9. Điều chỉnh heap và GC flags sau khi chọn collector

### 9.1. Bắt đầu từ heap sizing

Đặt `-Xms` và `-Xmx` dựa trên workload, live set, allocation rate và memory budget. Đừng đặt heap max bằng toàn bộ container memory vì process còn cần native memory và headroom.

Có thể dùng cấu hình minh họa:

~~~bash
java -Xms1g -Xmx3g -jar app.jar
~~~

Giá trị này không phải khuyến nghị chung. Phải đo peak RSS và container memory trước khi quyết định.

### 9.2. Chọn collector rõ ràng trong benchmark

Ví dụ:

~~~bash
# Serial
java -XX:+UseSerialGC -Xms512m -Xmx2g -jar app.jar

# Parallel
java -XX:+UseParallelGC -Xms1g -Xmx4g -jar app.jar

# G1
java -XX:+UseG1GC -Xms1g -Xmx4g -jar app.jar

# ZGC (chỉ khi JDK/platform hỗ trợ)
java -XX:+UseZGC -Xms2g -Xmx4g -jar app.jar

# Shenandoah (chỉ khi JDK/vendor/platform hỗ trợ)
java -XX:+UseShenandoahGC -Xms2g -Xmx4g -jar app.jar
~~~

Đây là ví dụ cú pháp. Không so sánh công bằng nếu các ứng viên có heap sizing khác nhau mà không có lý do rõ ràng.

### 9.3. Xác nhận collector thực sự được dùng

Đọc GC initialization log và JVM flags:

~~~bash
java -Xlog:gc+init=info -XX:+UseG1GC -version
jcmd PID VM.flags
~~~

Tên flag, khả năng hỗ trợ và output phụ thuộc JDK/vendor. Một số build không hỗ trợ mọi collector. Xác nhận trên đúng runtime triển khai, không chỉ trên máy phát triển.

### 9.4. G1 pause target

`-XX:MaxGCPauseMillis` là mục tiêu mềm để G1 cân nhắc khi lập kế hoạch collection. Nó không phải giới hạn cứng bảo đảm mọi pause luôn ngắn hơn giá trị đó.

Đặt target quá thấp có thể làm G1 thu gom thường xuyên hơn hoặc chọn collection set nhỏ hơn, ảnh hưởng throughput. Đặt target phải dựa trên đo đạc và SLA, không phải chọn số nhỏ nhất có thể.

### 9.5. Parallel worker count

Số worker ảnh hưởng tốc độ collection và CPU còn lại cho ứng dụng. Tăng worker có thể rút ngắn pause nhưng làm CPU contention/throttling tăng.

Hãy bắt đầu với ergonomics, đo CPU và pause, rồi chỉ điều chỉnh khi có bằng chứng. Trong container, xác nhận JVM nhận đúng CPU quota.

### 9.6. Concurrent GC threads

Concurrent collector cần worker chạy song song với application thread. Tăng số concurrent worker có thể giúp collection bắt kịp allocation nhưng cũng lấy thêm CPU từ ứng dụng.

Nếu giảm worker quá nhiều, concurrent cycle có thể kéo dài và heap headroom cạn. Cần benchmark theo allocation rate và CPU quota thực tế.

### 9.7. Đừng tuning quá nhiều flag cùng lúc

Thay collector, heap size, pause target, worker count và container quota cùng lúc làm mất khả năng quy kết nguyên nhân. Mỗi vòng thử nghiệm nên thay một nhóm nhỏ có giả thuyết rõ ràng, giữ log và so sánh với baseline.

## 10. Khi nào đổi collector không giải quyết được vấn đề?

### 10.1. Memory leak hoặc live set quá lớn

Nếu object còn reachable do cache không giới hạn, queue backlog, static reference hoặc listener, collector không thể thu hồi chúng.

Hãy xem post-GC baseline và heap dump. Sửa retention hoặc sizing dữ liệu trước khi đổi collector.

### 10.2. Allocation churn

Nếu ứng dụng tạo object ngắn hạn với tốc độ rất cao, mọi collector đều phải xử lý allocation pressure. Dùng JFR allocation profiling để tìm class/method tạo nhiều object; giảm boxing, temporary collection hoặc copy không cần thiết khi có bằng chứng.

### 10.3. TTSP cao

Nếu phần lớn thời gian safepoint nằm ở time-to-safepoint, nguyên nhân có thể là thread scheduling, CPU throttling hoặc đường thực thi chậm tới poll. Đổi collector không nhất thiết sửa được phần này.

Tách TTSP khỏi time-at-safepoint trước khi kết luận pause do collector.

### 10.4. CPU saturation

Nếu ứng dụng đã dùng gần hết CPU quota, concurrent GC có thể làm throughput giảm. Cần xem lại CPU budget, concurrency, allocation và lựa chọn collector.

Tăng worker trong môi trường thiếu CPU có thể làm throttling nặng hơn.

### 10.5. Native memory hoặc container limit

Nếu heap còn thấp nhưng RSS/container memory cao, vấn đề có thể nằm ở direct buffer, thread stack, metaspace, code cache hoặc native library. Đổi collector không giải phóng các tài nguyên đó.

## 11. Những dấu hiệu cần điều tra theo collector

| Dấu hiệu | Hướng điều tra |
|---|---|
| Young GC dày | Allocation rate, Eden sizing, object churn, workload burst |
| Full GC lặp lại | Live set, promotion, heap headroom, explicit GC, retention |
| G1 evacuation failure | To-space reserve, live set, heap pressure, allocation burst |
| Concurrent cycle kéo dài | CPU quota, concurrent worker, allocation rate, headroom |
| Allocation stall | Collector không thu hồi đủ nhanh, heap gần đầy, CPU thiếu |
| Pause dài nhưng GC work ngắn | TTSP, scheduling và safepoint coordination |
| Pause ngắn nhưng throughput giảm | Concurrent GC CPU, memory bandwidth, worker contention |
| Heap ổn định nhưng RSS tăng | Native memory, direct buffers, thread stacks, mappings |
| p99 cao không trùng GC | Lock, I/O, network, scheduling, queueing |

Tên event và cách thể hiện failure phụ thuộc collector/JDK. Dùng log cụ thể của runtime đang chạy để xác nhận.

## 12. Công cụ quan sát và tương quan

### 12.1. GC log

Dùng unified logging để ghi collection, phase, heap usage và pause. Giữ timestamp, uptime, level và tags để correlate với application logs.

### 12.2. JFR

JFR có thể cung cấp event về GC, allocation, CPU, thread scheduling và runtime. Một recording có thể giúp trả lời:

- Allocation tăng ở class/method nào?
- GC phase nào chiếm thời gian?
- CPU load thay đổi ra sao?
- Thread nào bị block hoặc chờ?
- GC event có trùng request latency spike không?

Event availability và chi tiết phụ thuộc JDK/recording settings.

### 12.3. jcmd và heap dump

Dùng `jcmd PID GC.heap_info` để xem heap state. Khi live set tăng, lấy heap dump trong điều kiện phù hợp và phân tích dominator/path to GC roots.

Heap dump giúp xác định object retention; nó không thay thế GC log để đo pause timeline.

### 12.4. OS và container metrics

Thu thập RSS/working set, CPU usage, CPU throttling, cgroup memory current/limit và process thread count. Đây là dữ liệu cần thiết để hiểu memory/CPU cost ngoài Java heap.

### 12.5. Request metrics

Đánh dấu p95/p99 latency và throughput cùng timestamp với GC/JFR. Nếu không có application metrics, rất khó biết một pause có tác động thực tế tới SLA hay không.

## 13. Checklist ra quyết định collector

Trước khi chọn hoặc thay collector, hãy xác nhận:

- [ ] SLA p95/p99 và throughput mục tiêu đã rõ.
- [ ] JDK vendor/version và platform hỗ trợ collector đã được xác minh.
- [ ] Allocation rate và post-GC live set đã được đo.
- [ ] Heap max, committed và memory headroom đã được tính.
- [ ] CPU quota, throttling và host contention đã được đo.
- [ ] GC pause distribution và concurrent phase đã được ghi log.
- [ ] TTSP đã được tách khỏi time-at-safepoint khi cần.
- [ ] Native memory, RSS và container limit được theo dõi.
- [ ] Benchmark dùng cùng workload, heap policy và môi trường.
- [ ] Có warm-up và nhiều lần chạy.
- [ ] Đã so sánh latency, throughput, CPU và memory cùng lúc.
- [ ] Không có leak/allocation churn chưa được xử lý bị nhầm thành vấn đề collector.
- [ ] Thay đổi flags được ghi lại và có phương án quay lại baseline.

## 14. Những nhầm lẫn cần tránh

1. **Cho rằng có một collector tốt nhất cho mọi ứng dụng.** Mỗi collector có trade-off khác nhau.
2. **Chỉ chọn theo pause trung bình.** Tail latency, max pause và throughput cũng quan trọng.
3. **Cho rằng collector pause thấp luôn có throughput cao.** Concurrent GC có thể tiêu thụ CPU khi ứng dụng chạy.
4. **Cho rằng Parallel GC không có STW vì dùng nhiều worker.** Parallel mô tả nhiều worker; collection chính vẫn có thể dừng application thread.
5. **Cho rằng G1 là concurrent hoàn toàn.** G1 vẫn có các STW evacuation pauses.
6. **Cho rằng ZGC/Shenandoah không có pause.** Chúng hướng tới pause thấp, không loại bỏ mọi pha dừng.
7. **Cho rằng concurrent work miễn phí.** Nó cạnh tranh CPU, cache và memory bandwidth với ứng dụng.
8. **Cho rằng heap lớn luôn giúp mọi collector.** Heap lớn có thể tăng headroom nhưng cũng làm footprint, live set và chi phí vận hành tăng.
9. **Cho rằng -Xmx có thể bằng container memory limit.** Process còn cần native memory và headroom.
10. **Cho rằng thêm CPU host tự động giúp container.** JVM bị giới hạn bởi CPU quota thực tế được cấp.
11. **Cho rằng tăng GC worker luôn rút ngắn thời gian tổng.** Nó có thể làm application CPU thiếu và throttling tăng.
12. **Cho rằng G1 pause target là hard deadline.** Đây là mục tiêu mềm, không phải bảo đảm.
13. **Cho rằng đổi collector sẽ sửa memory leak.** Object còn reachable vẫn phải được giữ.
14. **Cho rằng đổi collector sẽ giảm allocation churn.** Tốc độ tạo object do workload và code quyết định.
15. **Cho rằng mọi latency spike đều do GC.** Lock, I/O, network, queueing và scheduling cũng có thể là nguyên nhân.
16. **Cho rằng TTSP cao là GC pause work cao.** Phải tách thời gian đi tới safepoint khỏi thời gian operation.
17. **Cho rằng các collector có cùng metric generation/pool.** Cấu trúc và event phụ thuộc collector/JDK.
18. **Cho rằng benchmark một lần là đủ.** Warm-up, host noise và tải có thể làm kết quả sai lệch.
19. **Cho rằng flag của một JDK có mặt trên mọi JDK/vendor.** Kiểm tra tài liệu và runtime đang triển khai.
20. **Cho rằng giảm pause là mục tiêu duy nhất.** Một cấu hình phải đáp ứng cả SLA, throughput, CPU và memory budget.

## Kết luận

Lựa chọn collector là bài toán cân bằng bốn yếu tố: độ trễ, thông lượng, bộ nhớ và CPU. Serial GC có thể phù hợp với workload nhỏ và footprint thấp; Parallel GC hướng tới throughput; G1 cân bằng và quản lý pause theo mục tiêu; ZGC và Shenandoah tập trung vào latency thấp bằng nhiều công việc concurrent, đổi lại cần CPU và heap headroom.

Hãy bắt đầu từ SLA và số liệu workload: p95/p99 latency, throughput, allocation rate, live set, GC pause, CPU quota và memory limit. Benchmark các ứng viên phù hợp trong điều kiện tương đương, chạy đủ lâu và nhiều lần, rồi so sánh mọi metric cùng lúc. Không đổi collector để che memory leak, allocation churn, TTSP cao hoặc native memory growth.

Một quyết định tốt cần có bằng chứng, cấu hình được ghi lại và khả năng đo lại sau khi JDK, phần cứng hoặc workload thay đổi. Collector phù hợp là collector đáp ứng ràng buộc thực tế của dịch vụ với mức chi phí CPU và bộ nhớ có thể vận hành được.
