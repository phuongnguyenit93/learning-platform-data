# Đánh đổi khi đổi collector và yêu cầu đo lại trên tải đại diện

Đổi Garbage Collector (GC) có thể làm thay đổi cách JVM sử dụng CPU, heap, bộ nhớ native và thời gian dừng luồng ứng dụng. Một collector có thể giảm pause nhưng dùng thêm CPU cho công việc concurrent; collector khác có thể đạt throughput cao nhưng tạo stop-the-world pause dài hơn. Vì vậy, không có collector tốt nhất cho mọi workload.

Quyết định đổi collector phải bắt đầu từ vấn đề cần giải quyết và kết thúc bằng phép đo trên tải đại diện. Nếu mục tiêu là giảm p99 latency, cần đo phân phối latency và pause. Nếu mục tiêu là rút ngắn batch job, cần đo throughput và thời gian hoàn tất. Nếu mục tiêu là giảm footprint, cần đo heap, native memory và RSS. Chỉ nhìn một con số như tổng GC time hoặc số lần GC sẽ không đủ.

Bài học thuộc phần Các bộ thu gom của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào những đánh đổi khi chuyển collector, cách thiết kế thử nghiệm công bằng, cách đọc số liệu và cách triển khai thay đổi có kiểm soát.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao đổi collector làm thay đổi pause, throughput, CPU và footprint.
- So sánh định hướng Serial, Parallel, G1, ZGC và Shenandoah.
- Xác định vấn đề thực tế trước khi đổi collector.
- Thiết kế tải thử đại diện cho traffic, dữ liệu và hành vi cấp phát production.
- Giữ ổn định điều kiện thử nghiệm để so sánh có ý nghĩa.
- Thu thập GC log, JFR, heap, CPU, latency và error metrics.
- Phân tích kết quả theo SLA và mục tiêu vận hành.
- Triển khai canary, theo dõi và rollback khi thay đổi không đạt yêu cầu.

## 1. Vì sao đổi collector là một quyết định có đánh đổi?

Collector quyết định cách JVM tìm object sống, thu hồi vùng nhớ, di chuyển object, phối hợp với luồng ứng dụng và sử dụng CPU. Khi đổi collector, có thể thay đổi:

- Tần suất và thời lượng stop-the-world pause.
- Phần công việc GC chạy concurrent với ứng dụng.
- Số GC worker và mức cạnh tranh CPU.
- Lượng heap cần giữ làm khoảng trống cho cấp phát hoặc di chuyển object.
- Allocation behavior và promotion giữa các thế hệ, tùy collector.
- Chi phí xử lý tham chiếu, barrier và cập nhật con trỏ.
- Kích thước và tên các memory pool mà JVM công bố.
- Các cờ tuning, log, JMX metrics và dashboard cần theo dõi.

Ví dụ, chuyển từ Parallel GC sang một collector ưu tiên pause ngắn có thể giảm thời gian dừng ứng dụng, nhưng collector mới có thể dùng nhiều CPU hơn cho các pha concurrent. Nếu container đã bị giới hạn CPU, phần CPU tăng thêm cho GC có thể cạnh tranh trực tiếp với request processing.

Ngược lại, chuyển từ G1 sang Parallel GC có thể tăng throughput cho batch job, nhưng một lần old/full collection có thể tạo pause dài hơn. Nếu batch không có SLA latency cho từng request thì đây có thể là đánh đổi chấp nhận được; với API tương tác thì chưa chắc.

### 1.1. Không có một chỉ số đại diện cho hiệu năng GC

| Mục tiêu | Chỉ số cần quan sát |
|---|---|
| Phục vụ request nhanh | p50, p95, p99, p99.9 latency và timeout |
| Hoàn tất nhiều công việc | Throughput, records/second, requests/second, job completion time |
| Giảm gián đoạn do GC | Pause distribution, pause dài nhất, tần suất pause |
| Giảm CPU | Process CPU, GC CPU, CPU throttling |
| Giảm bộ nhớ | Heap committed/used, native memory, RSS, container memory |
| Ổn định dài hạn | Error rate, queue depth, allocation rate, live set và xu hướng GC |

Một collector có thể tốt hơn ở một mục tiêu nhưng kém hơn ở mục tiêu khác. Cần xác định mục tiêu nào là bắt buộc theo SLA và mục tiêu nào là ràng buộc phụ.

## 2. Các collector và đặc điểm đánh đổi

Các mô tả dưới đây là định hướng chung. Hành vi thực tế phụ thuộc JDK, vendor, phiên bản collector, kiến trúc, heap size, workload và cấu hình.

### 2.1. Serial GC

Serial GC dùng một GC worker cho các pha thu gom chính và thường có stop-the-world pause. Nó có ưu điểm là đơn giản, overhead thấp và phù hợp với ứng dụng nhỏ, heap nhỏ hoặc môi trường chỉ có ít CPU.

Đánh đổi:

- Ít CPU dành cho GC nên overhead nền có thể thấp.
- Trên máy nhiều lõi, collection có thể kéo dài vì công việc không được chia cho nhiều worker.
- Pause có thể dài khi heap hoặc live set tăng.
- Không phù hợp với workload cần xử lý nhiều object trong heap lớn trên nhiều CPU.

Serial GC vẫn có thể là lựa chọn hợp lý cho công cụ nhỏ, job đơn giản hoặc môi trường tài nguyên hạn chế. Không nên loại bỏ nó chỉ vì tên “Serial”.

### 2.2. Parallel GC

Parallel GC dùng nhiều GC worker để thực hiện các pha thu gom stop-the-world. Nó thường hướng đến throughput và phù hợp với batch hoặc workload có thể chấp nhận pause dài hơn.

Đánh đổi:

- Có thể tận dụng nhiều CPU để rút ngắn tổng công việc GC.
- Có thể đạt throughput tốt khi workload phù hợp.
- Pause STW vẫn chặn ứng dụng trong pha thu gom.
- Nhiều GC worker có thể cạnh tranh CPU với ứng dụng hoặc bị giới hạn bởi CPU quota.

Parallel GC thường đáng thử khi mục tiêu chính là tổng thời gian hoàn tất hoặc số công việc mỗi giây, thay vì tail latency rất thấp.

### 2.3. G1 GC

G1 chia heap thành các region và thu gom theo tập region được chọn. Nó kết hợp các pha stop-the-world với một số pha concurrent và có chính sách hướng đến pause goal.

Đánh đổi:

- Cân bằng giữa throughput và pause cho nhiều workload server tổng quát.
- Có thể chọn các region có nhiều object chết để thu hồi hiệu quả.
- Có công việc concurrent và chi phí quản lý region, remembered set.
- Pause goal là mục tiêu chính sách, không phải bảo đảm hard real-time.
- Workload có nhiều object sống, allocation đặc thù hoặc humongous object có thể cần phân tích riêng.

G1 thường là điểm bắt đầu hợp lý cho server workload trên nhiều bản HotSpot hiện đại, nhưng vẫn cần xác nhận default và đo trên đúng JDK.

### 2.4. ZGC

ZGC được thiết kế để giữ pause rất ngắn bằng cách thực hiện nhiều công việc thu gom concurrent. Tùy phiên bản JDK, ZGC có thể có các chế độ hoặc đặc điểm generational khác nhau.

Đánh đổi:

- Có thể giảm pause và tail latency do GC trên workload phù hợp.
- Cần CPU cho các pha concurrent trong khi ứng dụng vẫn chạy.
- Có thể cần heap headroom để collector di chuyển và quản lý object.
- Hiệu quả phụ thuộc JDK, kiến trúc, allocation rate và memory pressure.
- Không làm biến mất latency do lock contention, I/O, scheduler hoặc downstream.

ZGC phù hợp để đánh giá khi pause GC là vấn đề rõ ràng và hệ thống có đủ CPU/memory headroom. Cần kiểm tra hỗ trợ và các tùy chọn theo đúng JDK.

### 2.5. Shenandoah

Shenandoah cũng hướng đến pause thấp bằng cách thực hiện nhiều công việc thu gom và di chuyển object concurrent.

Đánh đổi:

- Có thể giảm pause cho workload nhạy latency.
- Dùng CPU cho công việc concurrent và barrier.
- Cần đánh giá mức tiêu thụ heap, CPU và hành vi dưới áp lực bộ nhớ.
- Khả năng hỗ trợ phụ thuộc vendor build, JDK và nền tảng.

Không phải mọi bản JDK đều cung cấp Shenandoah. Cần xác nhận collector có sẵn trong runtime được triển khai.

### 2.6. Bảng so sánh định hướng

| Collector | Mục tiêu nổi bật | Đánh đổi chính | Workload thường đáng thử |
|---|---|---|---|
| Serial | Overhead đơn giản, thấp | STW có thể dài trên heap lớn | Ứng dụng nhỏ, ít CPU |
| Parallel | Throughput | Pause STW và CPU cho nhiều worker | Batch, throughput-oriented |
| G1 | Cân bằng pause/throughput | Quản lý region và công việc concurrent | Server tổng quát |
| ZGC | Pause thấp | Concurrent CPU, heap headroom, version constraints | Service nhạy latency, heap lớn |
| Shenandoah | Pause thấp | Concurrent CPU, barrier và hỗ trợ theo build | Service nhạy latency khi runtime hỗ trợ |

Bảng không phải bảng xếp hạng. Một collector chỉ tốt hơn khi kết quả trên workload thực tế đáp ứng mục tiêu và ràng buộc của hệ thống.

## 3. Xác định vấn đề trước khi đổi collector

Không nên đổi collector chỉ vì thấy GC log có nhiều dòng hoặc vì một bài viết khuyến nghị collector khác. Trước tiên, hãy xác định triệu chứng và chứng minh nó liên quan đến GC.

### 3.1. Pause dài

Nếu latency spike trùng với stop-the-world pause, hãy xem:

- Loại collection tạo pause.
- Pause duration và phân phối pause.
- Heap occupancy trước/sau collection.
- Lượng object sống và lượng object di chuyển/copy.
- CPU quota và số GC worker.

Nếu latency spike không trùng pause, nguyên nhân có thể nằm ở lock, I/O, thread scheduling, network hoặc downstream.

### 3.2. GC chiếm nhiều CPU

Nếu process CPU cao, cần xác định CPU đang dùng cho application code hay GC. Concurrent collector có thể giảm pause nhưng dùng CPU nền nhiều hơn. Parallel collector có thể dùng nhiều worker trong pause.

Đối chiếu process CPU, GC logs, JFR và CPU throttling. Đừng chỉ nhìn CPU tổng của máy.

### 3.3. Throughput thấp

Throughput thấp có thể do:

- GC time cao.
- Allocation rate quá lớn.
- Live set lớn và nhiều object phải scan/copy.
- CPU bị throttling.
- Downstream chậm hoặc connection pool cạn.
- Lock contention hoặc queueing.

Chỉ đổi collector khi có bằng chứng GC là yếu tố đáng kể trong giới hạn throughput.

### 3.4. Memory footprint cao

Collector có thể thay đổi heap occupancy, committed heap và nhu cầu headroom. Nhưng RSS cao không đồng nghĩa heap leak. Cần phân biệt:

- Heap used và committed.
- Metaspace.
- Code cache.
- Thread stacks.
- Direct buffers và native allocations.
- Native memory của JVM và thư viện.

Nếu mục tiêu là giảm memory footprint, phải đo cả heap lẫn native memory. Một collector pause thấp có thể cần thêm headroom hoặc giữ vùng trống để vận hành hiệu quả.

## 4. Tải đại diện là gì?

Một phép đo GC chỉ có giá trị khi workload thử phản ánh đủ hành vi quan trọng của production. “Tải đại diện” không chỉ là gửi cùng số request mỗi giây.

Các đặc điểm cần tái hiện:

- Request mix: tỷ lệ các endpoint hoặc loại tác vụ.
- Payload và kích thước dữ liệu.
- Phân bố object lifetime: object sống rất ngắn, trung hạn và dài hạn.
- Allocation rate và object size distribution.
- Tỷ lệ cache hit/miss và dữ liệu nóng/lạnh.
- Concurrency, burstiness và thời gian chờ I/O.
- Tỷ lệ lỗi, retry, timeout và cancellation.
- Mức tăng trưởng dữ liệu và live set theo thời gian.
- Batch size, transaction size và pattern truy cập.

Một benchmark chỉ lặp một request nhỏ có thể tạo allocation pattern hoàn toàn khác production. Kết quả đó không đủ để chọn collector cho service thật.

### 4.1. Tái hiện cả tải trung bình và tải đỉnh

Nếu chỉ thử ở tải trung bình, có thể bỏ lỡ GC pressure xảy ra khi traffic burst. Nếu chỉ thử tải đỉnh, có thể bỏ qua footprint và hiệu quả vận hành ở trạng thái thường xuyên.

Nên có ít nhất các kịch bản:

1. Tải thông thường đại diện.
2. Tải cao trong giới hạn SLA.
3. Burst hoặc spike nếu production có.
4. Soak test đủ lâu để quan sát nhiều chu kỳ GC và thay đổi live set.

Nếu service có các giai đoạn tải theo giờ, hãy tái hiện chu kỳ tăng/giảm tải thay vì chỉ chạy một mức cố định.

### 4.2. Giữ dữ liệu và trạng thái ứng dụng nhất quán

Collector có thể phản ứng khác nhau khi cache đang lạnh và khi cache đã nóng. Warmup cần làm nóng ứng dụng theo cùng quy trình cho mỗi lần thử. Dữ liệu, dataset size và trạng thái cache nên được reset hoặc chuẩn hóa giữa các lần chạy.

Nếu một lần thử dùng database có cache nóng còn lần khác dùng cache lạnh, chênh lệch latency có thể bị gán nhầm cho GC.

## 5. Thiết kế phép so sánh công bằng

Để biết collector có tạo khác biệt hay không, hãy thay đổi collector như biến thử nghiệm chính và giữ các yếu tố khác càng giống càng tốt.

### 5.1. Giữ ổn định môi trường

Các yếu tố nên cố định:

- Cùng JDK vendor, version và patch level.
- Cùng kiến trúc CPU và loại máy.
- Cùng container image hoặc hệ điều hành.
- Cùng CPU quota, memory limit và cgroup configuration.
- Cùng Xms, Xmx hoặc chính sách heap tương đương.
- Cùng application build, thư viện và cấu hình ứng dụng.
- Cùng dataset, request mix, concurrency và thời lượng tải.
- Cùng logging/monitoring overhead.

Nếu cần so sánh hai JDK khác nhau, hãy coi đó là một biến thử nghiệm riêng. Đừng vừa nâng JDK, vừa đổi collector, vừa thay heap size rồi quy toàn bộ kết quả cho collector.

### 5.2. Xác nhận collector thật sự được bật

Trước mỗi lần chạy:

1. Ghi lại command line.
2. Kiểm tra runtime flags.
3. Đọc GC initialization log.
4. Đối chiếu GarbageCollectorMXBean nếu có.
5. Lưu JDK version và collector name vào kết quả thử.

Một cờ có thể bị bỏ qua, không được hỗ trợ hoặc bị cấu hình khác override. Không xác nhận collector chỉ từ file cấu hình mong muốn.

### 5.3. Dùng tiến trình mới cho mỗi lần thử

JVM tích lũy profile JIT, code cache, heap state và cache ứng dụng trong suốt vòng đời. Nên khởi chạy tiến trình mới cho mỗi lượt benchmark để tránh kết quả lượt sau bị ảnh hưởng bởi trạng thái JIT hoặc heap của lượt trước.

Thứ tự thử collector nên được luân phiên hoặc lặp lại để giảm ảnh hưởng của nhiệt độ CPU, tải máy và biến động môi trường. Một lần chạy duy nhất không đủ để kết luận.

### 5.4. Warmup và measurement

Tách rõ:

- Startup: thời gian tiến trình khởi động và nạp lớp.
- Warmup: giai đoạn JIT và cache ứng dụng đạt trạng thái đại diện.
- Measurement: giai đoạn lấy số liệu so sánh.
- Soak: giai đoạn chạy dài để phát hiện xu hướng retention, memory pressure hoặc pause hiếm.

Nếu mục tiêu bao gồm startup latency, hãy đo startup riêng. Không bỏ startup khỏi báo cáo rồi kết luận một collector không có chi phí khởi động.

## 6. Những chỉ số cần thu thập

Một phép so sánh collector tốt phải kết hợp metrics ứng dụng, GC và hệ thống.

### 6.1. Metrics ứng dụng

- Throughput: requests/second, records/second hoặc job completion time.
- Latency p50, p95, p99, p99.9 và maximum.
- Error rate, timeout, retry và cancellation.
- Queue depth và thời gian chờ trong queue.
- Số request đang xử lý và concurrency thực tế.

Đối với service tương tác, p99/p99.9 thường quan trọng hơn latency trung bình. Một collector có average tốt nhưng tail latency xấu vẫn có thể vi phạm SLA.

### 6.2. GC metrics

- Số lần young, mixed, concurrent và full collection tùy collector.
- Pause count và pause duration distribution.
- Tổng thời gian STW.
- Tổng thời gian concurrent GC.
- Heap occupancy trước/sau collection.
- Allocation rate.
- Promotion rate hoặc thông tin thế hệ nếu collector cung cấp.
- Live set sau các chu kỳ collection.
- Reference processing và humongous allocation nếu liên quan.

Không so sánh trực tiếp tên event giữa các collector nếu ngữ nghĩa khác nhau. Ví dụ, số lần young collection của một collector không nhất thiết tương đương số lần collection tương ứng ở collector khác.

### 6.3. System metrics

- CPU utilization của process và container.
- CPU time của GC nếu có thể phân tách.
- CPU throttling và run queue.
- RSS và container memory usage.
- Heap committed/used/max.
- Native memory, direct buffer và thread count.
- Disk/network I/O nếu workload phụ thuộc downstream.

Một collector có pause thấp nhưng làm CPU gần bão hòa có thể khiến request processing chậm hơn dù GC không dừng ứng dụng lâu.

## 7. Thu thập bằng chứng từ GC log và JFR

### 7.1. Bật GC log trên JDK 9+

Với HotSpot JDK 9 trở lên:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar application.jar
~~~

Log này giúp quan sát loại collection, pause, heap changes và safepoint. Có thể thêm tag/mức chi tiết phù hợp theo câu hỏi, nhưng log quá chi tiết có thể tạo overhead và file lớn.

Với HotSpot JDK 8, unified logging chưa có. Có thể dùng các tùy chọn như:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar application.jar
~~~

Format log JDK 8 khác JDK 9+, nên parser và dashboard cần tương thích.

### 7.2. Dùng JFR

JFR giúp ghép GC với allocation, CPU, thread, lock và hoạt động ứng dụng theo timeline. Trên HotSpot có JFR:

~~~bash
jcmd <pid> JFR.start name=gc-comparison settings=profile duration=10m filename=gc-comparison.jfr
~~~

Mở recording bằng JDK Mission Control. Các event và mức chi tiết phụ thuộc JDK và recording configuration. Hãy xác nhận recording thực sự chứa các event cần phân tích.

### 7.3. Dùng jcmd và MXBean

Với tiến trình HotSpot:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Trong ứng dụng, GarbageCollectorMXBean có thể cung cấp collection count/time và tên memory pool. Lấy snapshot trước/sau để tính delta; không chỉ nhìn số tích lũy từ lúc JVM khởi động.

## 8. Quy trình thử nghiệm từng collector

~~~text
Định nghĩa SLA và triệu chứng
          |
          v
Chụp baseline trên collector hiện tại
          |
          v
Chuẩn hóa JDK, heap, CPU, memory và workload
          |
          v
Chọn một collector ứng viên
          |
          v
Khởi chạy JVM mới + xác nhận collector
          |
          v
Warmup theo kịch bản đại diện
          |
          v
Đo tải thường / tải cao / burst / soak
          |
          v
Thu thập app + GC + system metrics
          |
          v
Lặp lại và so sánh theo SLA
          |
          v
Canary có kiểm soát
          |
          v
Giữ cấu hình hoặc rollback
~~~

### 8.1. Bước 1: ghi baseline

Baseline là kết quả của collector hiện tại trong điều kiện đại diện. Ghi:

- JDK, vendor, version và command line.
- Collector đang hoạt động.
- Heap và CPU/memory limit.
- Throughput, latency percentiles và error rate.
- GC pause distribution, GC time và allocation rate.
- RSS, CPU và queue depth.

Nếu không có baseline, rất khó biết collector mới tốt hơn hay chỉ khác do tải hoặc môi trường.

### 8.2. Bước 2: chọn một ứng viên có lý do

Ví dụ:

- Pause STW đang làm p99 vượt SLA: thử collector hướng đến pause thấp.
- Batch throughput thấp và pause chưa phải vấn đề: thử Parallel GC.
- Heap nhỏ và ứng dụng đơn giản: kiểm tra Serial GC.
- G1 đang ổn định: chỉ đổi nếu có triệu chứng và giả thuyết cụ thể.

Mỗi ứng viên cần có giả thuyết đo được, chẳng hạn “p99 giảm ít nhất 20% mà throughput không giảm quá 5% và RSS không vượt memory limit”.

### 8.3. Bước 3: chỉ đổi collector trước

Trong lần so sánh đầu tiên, giữ JDK, heap và workload cố định, chỉ thay cờ collector. Sau đó mới thử tuning đặc thù của collector nếu kết quả cho thấy có cơ hội cải thiện.

Nếu thay collector cùng lúc với Xmx, số GC worker, heap region hoặc pause goal, sẽ không biết yếu tố nào tạo ra khác biệt.

### 8.4. Bước 4: chạy nhiều lần

Mỗi collector cần được chạy nhiều lần trên JVM mới. Ghi median và phân bố giữa các lần chạy. Nếu kết quả dao động lớn, hãy tìm nguồn nhiễu trước khi kết luận.

### 8.5. Bước 5: thử đủ lâu

Một bài test ngắn có thể chỉ quan sát vài young GC và bỏ lỡ old/mixed/full collection hoặc memory pressure tích lũy. Thời gian thử cần đủ để:

- JIT đạt trạng thái đại diện.
- Cache ứng dụng được làm nóng.
- Nhiều chu kỳ GC xảy ra.
- Live set và promotion có thể ổn định hoặc bộc lộ xu hướng.
- Burst và tải cao được tái hiện nếu production có.

## 9. Diễn giải kết quả và các ví dụ quyết định

### 9.1. Pause giảm nhưng throughput cũng giảm

Giả sử collector mới giảm p99 latency 25%, nhưng throughput giảm 8% và CPU tăng đáng kể. Cần xác định SLA có ưu tiên p99 hay throughput. Nếu throughput vẫn đủ năng lực và CPU còn headroom, thay đổi có thể chấp nhận. Nếu hệ thống đã gần bão hòa CPU, throughput giảm có thể làm queue tăng và latency quay lại xấu.

### 9.2. Throughput tăng nhưng p99 xấu hơn

Collector mới có thể giảm tổng GC time nhưng tạo một số pause dài. Với batch job, thời gian hoàn tất có thể tốt hơn. Với API có SLA p99, đây có thể là kết quả không đạt yêu cầu.

### 9.3. Pause thấp nhưng RSS tăng

Một collector hướng đến pause thấp có thể cần heap headroom hoặc native structures. Nếu container memory limit chặt, RSS tăng có thể làm nguy cơ OOM cao hơn. Đánh giá cả heap committed, native memory và memory limit, không chỉ heap used.

### 9.4. GC time giảm nhưng latency không đổi

GC có thể không phải nút thắt chính. Request latency có thể bị chi phối bởi network, database, lock, queue hoặc CPU application. Đổi collector thêm lần nữa có thể không tạo lợi ích.

### 9.5. Average tốt nhưng tail latency xấu

Average che khuất các pause hiếm nhưng dài. Hãy xem p99/p99.9, pause dài nhất, timeout và correlation với GC event. Với hệ thống latency-sensitive, tail metrics cần được đặt thành điều kiện chấp nhận.

## 10. Không nhầm GC pause với mọi latency spike

Một request chậm không nhất thiết do GC. Những nguyên nhân khác:

- Thread bị BLOCKED trên monitor hoặc chờ lock.
- Virtual thread bị pin hoặc carrier thiếu.
- Thread pool cạn và request xếp hàng.
- Database hoặc HTTP downstream chậm.
- DNS, TLS handshake hoặc network retransmission.
- CPU throttling hoặc noisy neighbor.
- JIT compilation, deoptimization hoặc class loading.
- I/O, page fault hoặc storage latency.

Để xác định tương quan, ghép timestamp của request latency với GC log, safepoint log, JFR và metrics hệ thống. Nếu spike xảy ra ngoài các pause, hãy mở rộng điều tra sang thread, network và downstream.

## 11. Những thay đổi phụ sau khi chuyển collector

### 11.1. Cờ JVM

Một số cờ chỉ có ý nghĩa với collector cụ thể. Ví dụ, cờ điều chỉnh G1 region hoặc pause goal có thể không áp dụng cho Serial GC. Một số cờ cũ có thể bị deprecated, ignored hoặc removed trong JDK mới.

Kiểm tra:

- Cờ được runtime chấp nhận hay cảnh báo ignored.
- Giá trị hiệu lực sau ergonomics.
- Số GC worker và heap sizing.
- Tùy chọn logging có còn đúng với JDK.

### 11.2. Dashboard và alert

Tên GarbageCollectorMXBean và MemoryPoolMXBean có thể thay đổi. Dashboard đang tìm tên pool của collector cũ có thể mất dữ liệu sau khi chuyển.

Hãy cập nhật:

- GC count/time metrics.
- Memory pool names.
- Pause event parser.
- Alert theo pause, heap occupancy và full collection.
- Runbook chẩn đoán.

Không hardcode một tên pool hoặc GC bean cho mọi collector nếu hệ thống giám sát cần hỗ trợ nhiều cấu hình.

### 11.3. Heap sizing và container

Collector mới có thể cần heap headroom khác. Nếu memory limit của container không thay đổi, việc tăng Xmx có thể đẩy RSS vượt giới hạn khi tính cả native memory và thread stacks.

Hãy kiểm tra memory limit, CPU quota, JVM container awareness và OOM kill history sau khi đổi.

## 12. Triển khai canary và rollback

Sau khi thử nghiệm thành công trong môi trường kiểm soát, triển khai theo giai đoạn:

1. Đưa collector mới vào một nhóm instance nhỏ.
2. Giữ cùng application build và traffic routing tương đương.
3. Theo dõi latency, throughput, error rate, GC pause, CPU và memory.
4. So sánh với instance baseline trong cùng khoảng thời gian.
5. Mở rộng dần nếu các chỉ số đáp ứng ngưỡng đã định.
6. Rollback nếu có SLA violation, OOM, CPU saturation hoặc error spike.

Nên định nghĩa trước điều kiện rollback, ví dụ:

- p99 latency vượt ngưỡng trong nhiều cửa sổ liên tiếp.
- Error/timeout rate tăng vượt ngưỡng.
- RSS tiến gần memory limit.
- CPU throttling tăng mạnh.
- Full GC hoặc pause dài xuất hiện bất thường.

Rollback cần khôi phục cả cờ JVM và cấu hình giám sát liên quan. Giữ lại log và recording của lần thử để phân tích sau.

## 13. Ví dụ kế hoạch so sánh G1 và ZGC

Giả sử một API service có p99 latency cao và GC pause xuất hiện gần thời điểm latency spike. Nhóm vận hành muốn đánh giá ZGC thay cho G1.

Một kế hoạch thử có thể gồm:

| Thành phần | Baseline | Ứng viên |
|---|---|---|
| JDK | Cùng một build | Cùng một build |
| Application | Cùng binary | Cùng binary |
| CPU/memory limit | Giữ nguyên | Giữ nguyên |
| Heap | Giữ cùng giới hạn ban đầu để so sánh collector | Giữ cùng giới hạn ban đầu |
| Workload | Request mix production, cùng dataset | Cùng request mix và dataset |
| Warmup | Cùng quy trình | Cùng quy trình |
| Metrics | App + GC + system | App + GC + system |
| Lặp lại | Nhiều process mới | Nhiều process mới |

Sau phép so sánh đầu, nếu ZGC cho p99 tốt hơn nhưng CPU hoặc RSS tăng, có thể thực hiện một vòng tuning riêng. Không thay đổi heap size ngay trong phép thử đầu vì sẽ làm mất khả năng cô lập tác động của collector.

Ngưỡng chấp nhận cần do SLA của service quyết định. Ví dụ, nếu p99 giảm đáng kể nhưng throughput giảm vượt mức hệ thống có thể chịu, kết quả không đạt. Nếu p99 giảm và CPU/RSS còn trong ngân sách, có thể tiến hành canary.

## 14. Checklist trước khi đổi collector

- Đã xác định triệu chứng có liên quan đến GC bằng timestamp và số liệu.
- Đã ghi baseline trên collector hiện tại.
- Đã xác định SLA chính: latency, throughput, footprint hay startup.
- Đã chọn workload có request mix, dữ liệu và allocation pattern đại diện.
- Đã chuẩn hóa JDK, CPU, memory limit và application build.
- Đã xác nhận collector thực tế trong mỗi lần chạy.
- Đã tách warmup khỏi measurement và có soak test.
- Đã thu thập app metrics, GC logs/JFR và system metrics.
- Đã chạy nhiều lần trên JVM mới.
- Đã so sánh p95/p99, throughput, pause, CPU và RSS.
- Đã kiểm tra cờ JVM, JMX names, dashboard và alert sau khi đổi.
- Đã định nghĩa canary, điều kiện rollback và người chịu trách nhiệm.

## 15. Những nhầm lẫn thường gặp

1. **“Collector có pause thấp nhất luôn là lựa chọn tốt nhất.”** Không đúng. CPU, throughput, heap headroom và chi phí vận hành cũng quan trọng.
2. **“Tổng GC time thấp nghĩa request nhanh hơn.”** Không đúng. Một pause dài hoặc nguyên nhân ngoài GC vẫn có thể làm p99 xấu.
3. **“Chỉ cần benchmark một vòng lặp cấp phát.”** Không đủ. Workload cần phản ánh request mix, object lifetime, concurrency và dữ liệu production.
4. **“Có thể đổi JDK, heap và collector cùng lúc rồi so sánh.”** Kết quả không cô lập được tác động của collector.
5. **“Một lần chạy đã đủ kết luận.”** Không đúng. JIT, CPU, cache và môi trường có thể làm kết quả dao động.
6. **“Collector concurrent không dùng CPU trong lúc ứng dụng chạy.”** Không đúng. Công việc concurrent cạnh tranh CPU với application threads.
7. **“Pause thấp đồng nghĩa không còn latency spike.”** Không đúng. Lock, I/O, queue, scheduling và downstream vẫn có thể gây spike.
8. **“Heap committed là toàn bộ memory của tiến trình.”** Không đúng. RSS còn gồm native memory, stacks, code cache và các vùng khác.
9. **“Tên GC bean và memory pool không đổi khi đổi collector.”** Không đúng. Dashboard và parser có thể cần cập nhật.
10. **“Cờ tuning của collector cũ vẫn có ý nghĩa với collector mới.”** Không nhất thiết. Cần xác minh cờ được hỗ trợ và có hiệu lực.
11. **“Nếu thử nghiệm tốt thì có thể rollout toàn bộ ngay.”** Không nên. Canary giúp phát hiện khác biệt giữa tải thử và production.
12. **“System.gc() làm cho benchmark collector công bằng.”** Không đúng. Nó có thể thay đổi trạng thái heap và không tái hiện lịch GC tự nhiên.

## Kết luận

Đổi collector là một thay đổi về cách JVM sử dụng CPU, heap và thời gian của ứng dụng. Serial và Parallel có thể phù hợp với workload nhỏ hoặc throughput-oriented; G1 cân bằng cho nhiều server workload; ZGC và Shenandoah hướng đến pause thấp nhưng cần đánh giá CPU, memory headroom và khả năng hỗ trợ theo JDK. Những đặc điểm này chỉ là định hướng, không thay thế đo đạc.

Hãy xác định vấn đề, ghi baseline, chọn một ứng viên có giả thuyết rõ ràng và thử trên tải đại diện. Giữ ổn định JDK, heap, CPU, memory, dữ liệu và request mix; dùng JVM mới, warmup nhất quán, lặp lại nhiều lần và đo đủ lâu. Kết hợp latency percentiles, throughput, pause distribution, allocation, live set, CPU, RSS và error rate để quyết định. Sau khi đạt kết quả trong thử nghiệm, triển khai canary với điều kiện rollback đã định trước. Chỉ số đo trên workload thực tế mới cho biết collector nào phù hợp với yêu cầu của ứng dụng.
