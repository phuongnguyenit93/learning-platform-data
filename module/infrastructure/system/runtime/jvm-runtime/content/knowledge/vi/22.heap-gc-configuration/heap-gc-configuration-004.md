# Mục tiêu khoảng dừng và giới hạn của cam kết từ collector

Khi cấu hình Garbage Collector (GC), người vận hành thường đặt mục tiêu như “pause không quá 200 ms” hoặc chọn collector có độ trễ thấp để bảo vệ p99 của request. Tuy nhiên, một **pause-time goal** của collector không phải cam kết thời gian thực cứng. Nó là tín hiệu để collector điều chỉnh cách làm việc trong các giới hạn của heap, CPU, allocation rate, live set và workload.

Ví dụ, `-XX:MaxGCPauseMillis=200` trong HotSpot là mục tiêu mềm mà một số collector như G1 dùng để cân bằng kích thước vùng thu gom và tần suất collection. Nó không bảo đảm mọi GC pause đều nhỏ hơn 200 ms. Một Full GC, evacuation failure, heap pressure hoặc VM operation khác vẫn có thể tạo pause dài hơn mục tiêu.

Muốn đánh giá đúng một collector, cần phân biệt:

- **Pause-time goal:** mục tiêu điều chỉnh của collector.
- **Observed pause:** thời gian dừng thực tế được GC log ghi nhận.
- **Application latency:** thời gian request/job mà người dùng quan sát.
- **SLA/SLO:** mục tiêu dịch vụ do hệ thống đặt ra, thường bao gồm percentile, error rate và cửa sổ đo.
- **Hard real-time guarantee:** giới hạn thời gian có thể chứng minh trong mọi tình huống thuộc mô hình vận hành xác định.

Collector tổng quát của JVM thường hướng đến throughput, latency hoặc footprint theo trade-off; bản thân một cờ GC không biến ứng dụng Java thành hệ thống hard real-time.

## 1. Pause-time goal là gì?

Pause-time goal là mục tiêu thời gian dừng mà collector dùng làm đầu vào cho heuristic hoặc chính sách lập lịch collection. Collector cố gắng tổ chức công việc để pause phù hợp mục tiêu, nhưng vẫn phải thu hồi đủ bộ nhớ và duy trì tính đúng đắn.

Với một số collector, pause goal có thể ảnh hưởng đến:

- Kích thước young generation hoặc collection set.
- Số region được chọn trong một pause.
- Mức độ song song của công việc GC.
- Thời điểm bắt đầu collection hoặc concurrent cycle.
- Cân bằng giữa số lần pause và thời gian mỗi pause.

Mục tiêu này là một **heuristic target**, không phải deadline được bảo đảm. Nếu dữ liệu sống quá nhiều, tốc độ cấp phát quá cao, CPU không đủ hoặc heap sắp cạn, collector có thể không đạt được mục tiêu.

### 1.1. Ví dụ về mục tiêu mềm

Khởi chạy HotSpot với G1 và đặt mục tiêu pause:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -jar app.jar
~~~

Ý nghĩa:

- Chọn G1 trên các JDK HotSpot hỗ trợ tùy chọn này.
- Đưa mục tiêu pause 200 ms cho chính sách G1.
- G1 có thể điều chỉnh lượng công việc trong collection set để hướng đến mục tiêu.

Không có nghĩa:

- Mọi pause đều bị cắt ở 200 ms.
- Request p99 chắc chắn dưới 200 ms.
- GC không bao giờ chạy Full GC.
- Tổng thời gian GC trong một phút bị giới hạn.
- Mọi VM operation hoặc safepoint đều bị giới hạn ở 200 ms.

### 1.2. Goal khác với guarantee

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Goal/target | Mục tiêu để thuật toán tối ưu hoặc điều chỉnh | G1 cố gắng hướng pause về 200 ms |
| Measurement | Số đo thực tế trong workload đã chạy | Pause lớn nhất trong recording là 310 ms |
| SLO | Mục tiêu dịch vụ theo cách đo đã định nghĩa | 99% request hoàn tất dưới 250 ms trong cửa sổ 30 ngày |
| Hard guarantee | Giới hạn có thể chứng minh theo giả định và mô hình hệ thống | Một tác vụ phải hoàn tất trước deadline trong mọi trường hợp được xét |

SLO của ứng dụng có thể bị ảnh hưởng bởi GC nhưng không đồng nhất với GC pause. Request có thể chậm do DB, lock, queue, scheduler hoặc network dù không có GC pause. Ngược lại, một GC pause có thể không ảnh hưởng request nào nếu hệ thống có đủ queue/buffer và latency budget.

## 2. GC pause và application latency không phải cùng một metric

**GC pause** đo khoảng thời gian các application threads bị dừng cho một pha GC hoặc VM operation cụ thể. **Application latency** đo thời gian một request hoặc thao tác nghiệp vụ hoàn tất.

Hai metric có quan hệ nhưng không ánh xạ một-một:

- Một stop-the-world pause có thể làm các request đang chạy bị kéo dài.
- Request đến trong pause có thể chờ ở load balancer, socket hoặc queue.
- Một request có thể bao gồm nhiều pause hoặc chờ thêm sau khi pause kết thúc.
- Latency cao có thể do I/O hoặc contention mà GC không liên quan.
- Concurrent GC có thể tiêu thụ CPU và memory bandwidth trong khi ứng dụng vẫn chạy, làm request chậm mà không có pause tương ứng.

~~~mermaid
flowchart TD
    A["GC activity"] --> B["Stop-the-world pause"]
    A --> C["Concurrent GC work"]
    B --> D["Thread ứng dụng tạm dừng"]
    C --> E["Cạnh tranh CPU / memory bandwidth"]
    D --> F["Có thể tăng request latency"]
    E --> F
    G["DB / network / lock / queue"] --> F
    F --> H["Đo latency p50 / p95 / p99"]
~~~

Để kết luận GC ảnh hưởng request, cần tương quan timestamp giữa GC log/JFR và request tracing hoặc latency histogram.

### 2.1. Một ví dụ

Giả sử GC log ghi một pause 80 ms. Trong cùng khoảng thời gian:

- Request A đang xử lý CPU có thể bị dừng và hoàn tất muộn hơn khoảng pause.
- Request B chưa đến server có thể chỉ bị trễ khi gửi hoặc nhận response.
- Request C đang chờ DB có thể không chịu toàn bộ 80 ms nếu DB wait chiếm phần lớn thời gian và timeline khác nhau.

Vì vậy, không nên cộng cơ học mọi pause vào mọi request. Hãy xem request timeline, thread state và timestamp.

## 3. Các collector tối ưu pause theo cách khác nhau

Collector khác nhau về thuật toán, mức độ concurrent, cách chia heap và trade-off. Tên “low latency” không có nghĩa mọi thao tác đều không pause.

| Collector | Cách tiếp cận khái quát | Trade-off cần lưu ý |
|---|---|---|
| Serial GC | GC chủ yếu bằng một thread; có các pha dừng ứng dụng | Đơn giản, footprint thấp; pause có thể dài khi heap lớn |
| Parallel GC | Dùng nhiều GC thread cho throughput | Tăng throughput nhưng pause có thể dài |
| G1 | Region-based, collection set và evacuation; kết hợp concurrent marking với pause | Hướng đến pause goal nhưng không bảo đảm giới hạn cứng |
| ZGC | Concurrent marking/relocation với barriers, pause thường rất ngắn trong workload phù hợp | Cần CPU và memory headroom; vẫn có giới hạn và các pha dừng |
| Shenandoah | Concurrent marking/evacuation với barriers | Giảm pause relocation trong điều kiện phù hợp; có overhead concurrent |

Chi tiết, khả năng và trạng thái hỗ trợ phụ thuộc JDK, vendor, nền tảng và phiên bản collector. Trước khi chọn, xác minh collector có sẵn và được hỗ trợ trong đúng runtime triển khai.

### 3.1. Throughput collector và low-latency collector

Collector hướng throughput cố gắng hoàn thành nhiều công việc ứng dụng nhất trong tổng thời gian. Nó có thể chấp nhận pause dài hơn nếu đổi lại phần lớn thời gian CPU dành cho ứng dụng.

Collector hướng latency cố gắng giới hạn pause hoặc chuyển nhiều công việc GC sang concurrent phase. Điều đó thường cần:

- Nhiều CPU để GC và ứng dụng chạy song song.
- Memory bandwidth đủ lớn.
- Heap headroom để cấp phát trong lúc GC đang xử lý.
- Barrier khi ứng dụng đọc/ghi reference.
- Chính sách điều phối phức tạp hơn.

Low latency thường là một trade-off, không phải “miễn phí giảm pause”.

## 4. G1 và MaxGCPauseMillis

G1 chia heap thành các region và chọn một tập region để thu gom trong mỗi collection pause. Với young hoặc mixed collection, G1 ước lượng lượng công việc cần làm và có thể điều chỉnh collection set để hướng đến pause goal.

`-XX:MaxGCPauseMillis` là mục tiêu mềm cho G1. Giá trị nhỏ hơn có thể khiến G1 chọn collection set nhỏ hơn hoặc thay đổi nhịp thu gom, nhưng hệ quả có thể là:

- Young generation nhỏ hơn.
- GC xảy ra thường xuyên hơn.
- Tỷ lệ thời gian dành cho GC tăng.
- Throughput giảm nếu collection quá dày.
- Goal vẫn có thể bị vượt khi có nhiều dữ liệu sống hoặc điều kiện bất lợi.

Ví dụ:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=100 -Xms2g -Xmx2g -jar app.jar
~~~

Đây chỉ là một cấu hình thử nghiệm. Không thể kết luận 100 ms là giá trị tốt hơn 200 ms nếu chưa đo pause distribution, throughput, heap occupancy và CPU.

### 4.1. G1 không thể luôn chia pause theo đúng target

G1 cần cân bằng:

- Công việc copy/evacuate object sống.
- Số region cần xử lý.
- Chi phí quét roots và remembered sets.
- Lượng object được cấp phát trong lúc ứng dụng chạy.
- Dung lượng vùng đích cho evacuation.

Nếu region được chọn chứa quá nhiều object sống hoặc remembered set lớn, pause có thể vượt goal. Nếu collection set nhỏ để cố giảm pause, heap có thể thu hồi không đủ nhanh và collection tiếp theo đến sớm hơn.

### 4.2. Young, mixed và Full GC

Trong log G1, có thể gặp các loại collection như:

- **Pause Young (Normal):** thu gom young regions.
- **Pause Young (Concurrent Start):** young pause đồng thời khởi động concurrent marking cycle.
- **Pause Young (Mixed):** thu gom young regions và một số old regions đã chọn.
- **Pause Full (G1 Compaction Pause):** full collection/compaction khi cần xử lý tình huống nghiêm trọng hơn.

Tên log có thể thay đổi theo JDK. Full GC hoặc evacuation failure có thể tạo pause dài hơn nhiều so với mục tiêu thường ngày.

## 5. ZGC và mục tiêu độ trễ thấp

ZGC được thiết kế để thực hiện phần lớn công việc marking và relocation đồng thời với application threads, nhờ đó các pause thường rất ngắn trong các workload phù hợp.

Điều này không đồng nghĩa ZGC đưa ra một cam kết cứng rằng pause luôn dưới một con số bất kỳ. Runtime vẫn cần một số pha phối hợp, và ứng dụng vẫn có thể bị chậm bởi:

- CPU không đủ cho application và concurrent GC.
- Allocation rate vượt khả năng thu hồi.
- Heap headroom không đủ.
- Allocation stalls hoặc áp lực cấp phát.
- Page fault, memory pressure hoặc giới hạn container.
- Workload có live set lớn hoặc object graph khó xử lý.

Một số phiên bản ZGC hỗ trợ cấu hình soft maximum heap size, ví dụ:

~~~bash
java -XX:+UseZGC -Xms4g -Xmx8g -XX:SoftMaxHeapSize=6g -jar app.jar
~~~

Ý nghĩa và khả năng hỗ trợ của tùy chọn phụ thuộc phiên bản JDK. Soft max là mục tiêu quản lý heap, không phải giới hạn cứng thay thế `-Xmx`. Luôn xác minh bằng `java -XX:+PrintFlagsFinal -version` hoặc tài liệu đúng JDK.

### 5.1. Concurrent work vẫn tiêu tốn tài nguyên

Khi ZGC chuyển nhiều công việc sang concurrent phase, application threads có thể tiếp tục chạy nhưng cùng cạnh tranh:

- CPU cycles.
- Memory bandwidth.
- Cache hierarchy.
- Allocation capacity.

Do đó, một workload CPU-bound có thể giảm throughput khi concurrent GC hoạt động mạnh dù stop-the-world pause rất nhỏ. Đánh giá low-latency collector phải đo cả pause, request latency, CPU và throughput.

## 6. Shenandoah và các collector concurrent

Shenandoah sử dụng concurrent marking và evacuation/compaction với barrier để giảm lượng công việc relocation phải thực hiện trong pause. Thiết kế này giúp hướng đến pause ngắn ngay cả khi heap tương đối lớn, nhưng vẫn cần tài nguyên để concurrent GC hoạt động.

Không nên suy diễn rằng:

- Tất cả phase đều concurrent.
- Pause không bao giờ vượt một ngưỡng.
- Heap có thể nhỏ tùy ý.
- CPU dành cho application không bị ảnh hưởng.

Mỗi collector có cách cân bằng pause, throughput, footprint và khả năng xử lý allocation pressure khác nhau. Hãy dựa trên tài liệu phiên bản cụ thể và workload thực tế.

## 7. Những nguyên nhân pause vượt mục tiêu

Một pause có thể vượt mục tiêu do nhiều yếu tố:

| Nguyên nhân | Tác động có thể xảy ra |
|---|---|
| Live set lớn | Nhiều object sống phải scan/copy/evacuate |
| Allocation rate cao | Heap nhanh đầy, collection phải diễn ra thường xuyên hoặc gấp |
| Object graph nhiều reference | Tăng chi phí scan và cập nhật remembered set |
| Evacuation failure | Collector không đủ vùng đích, cần xử lý dự phòng |
| Full GC | Công việc toàn heap/compaction có thể kéo dài |
| CPU quota thấp hoặc throttling | GC thread không nhận đủ CPU để hoàn tất trong thời gian dự kiến |
| Quá nhiều thread/root | Tăng chi phí root scanning và synchronization |
| JNI/native transition | Có thể làm một số thread đến safepoint chậm |
| Safepoint rendezvous chậm | Thời gian chờ thread đạt trạng thái an toàn tăng |
| Heap/region sizing không phù hợp | Collection set hoặc nhịp GC không phù hợp workload |

Một pause vượt goal không tự động chứng minh collector bị lỗi. Cần xác định pause đó thuộc phase nào, bao nhiêu thời gian ở reaching safepoint, bao nhiêu thời gian ở GC work, và điều kiện heap/CPU lúc đó.

## 8. Safepoint time và GC pause

GC pause thường bao gồm thời gian VM dừng các application threads để thực hiện một pha GC, nhưng trong log có thể tách:

- **Time to safepoint (TTSP):** thời gian từ lúc yêu cầu safepoint đến khi các thread cần thiết đã vào trạng thái an toàn.
- **Time at safepoint:** thời gian thực hiện VM operation trong lúc các thread đã dừng.

Ví dụ log giả định:

~~~text
Safepoint "G1CollectFull"
  Reaching safepoint: 75 ms
  At safepoint:       240 ms
~~~

Trong ví dụ, 75 ms là thời gian rendezvous; 240 ms là thời gian VM operation ở safepoint. Nếu chỉ xem tổng pause mà không tách hai phần, có thể tối ưu sai chỗ.

GC log và safepoint log:

~~~bash
java -Xlog:gc*,safepoint:file=gc-safepoint.log:time,uptime,level,tags -jar app.jar
~~~

Nếu reaching safepoint cao, hãy tìm thread đến muộn hoặc JNI/native path. Nếu at-safepoint cao, hãy phân tích GC phase hoặc VM operation tương ứng.

## 9. Pause goal không kiểm soát mọi loại pause

Một pause dài có thể không phải loại pause mà pause goal đang điều chỉnh:

- Full GC hoặc fallback collection.
- VM operation liên quan class unloading hoặc deoptimization.
- Safepoint phục vụ thao tác runtime khác.
- Explicit GC request nếu không bị vô hiệu hóa/điều chỉnh.
- Thread rendezvous chậm trước khi GC bắt đầu.

Do đó, khi thấy pause vượt target, trước hết xác định event type và nguyên nhân. Không tăng heap hoặc giảm pause goal theo phản xạ.

### 9.1. Explicit GC

`System.gc()` có thể yêu cầu JVM thực hiện GC theo chính sách runtime. Tác động của lời gọi này phụ thuộc collector và các cờ như `-XX:+DisableExplicitGC`; nó không phải API để lập lịch pause có deadline.

Không nên gọi `System.gc()` định kỳ để “giữ heap sạch”. Hành động này có thể gây pause hoặc công việc concurrent không cần thiết, đồng thời che giấu vấn đề allocation/retention.

## 10. Pause goal và trade-off latency/throughput/footprint

Một cấu hình GC phải cân bằng ít nhất ba mục tiêu:

- **Latency:** pause và ảnh hưởng đến request tail latency.
- **Throughput:** phần tài nguyên còn lại cho application work sau khi trừ GC overhead.
- **Footprint:** lượng heap/native memory cần giữ và giới hạn RAM của process/container.

~~~mermaid
flowchart TD
    A["Cấu hình collector"] --> B["Latency"]
    A --> C["Throughput"]
    A --> D["Memory footprint"]
    B --> E["Trade-off theo workload và SLA"]
    C --> E
    D --> E
~~~

Ví dụ:

- Giảm pause target có thể khiến GC thu gom thường xuyên hơn, tăng GC overhead.
- Dùng collector concurrent có thể giảm pause nhưng tiêu thụ thêm CPU và memory bandwidth.
- Tăng heap có thể tạo headroom và giảm collection frequency, nhưng tăng footprint và có thể kéo dài một số pha xử lý.
- Giảm heap có thể giảm footprint nhưng làm GC thường xuyên hoặc allocation failure.

Không có một giá trị pause goal tối ưu độc lập với workload và tài nguyên.

## 11. Heap sizing ảnh hưởng khả năng đạt mục tiêu

Heap quá nhỏ so với allocation rate và live set có thể khiến GC phải làm việc liên tục. Heap quá lớn có thể tăng footprint và một số chi phí quản lý/scan, tùy collector.

Các tham số cơ bản:

- `-Xms`: heap initial/minimum theo cấu hình JVM.
- `-Xmx`: giới hạn heap tối đa.
- `-XX:MaxGCPauseMillis`: pause goal cho collector hỗ trợ tùy chọn.

Ví dụ:

~~~bash
java -Xms4g -Xmx4g -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -jar app.jar
~~~

Đặt `-Xms` bằng `-Xmx` có thể tránh một số lần heap resize trong một số môi trường, nhưng cũng giữ footprint lớn hơn ngay từ đầu. Trong container, phải tính cả native memory, metaspace, thread stacks, direct buffers và memory do thư viện native cấp phát.

### 11.1. Live set quan trọng hơn heap occupancy đơn lẻ

Heap occupancy là lượng heap đang sử dụng tại thời điểm đo. Live set là lượng dữ liệu còn được giữ sống sau khi GC hoàn thành theo cách đo/collector tương ứng.

Nếu live set chiếm phần lớn heap, collector có ít không gian để hấp thụ allocation mới và phải xử lý nhiều dữ liệu sống. Tăng heap có thể tạo headroom nhưng không giải quyết memory leak hoặc cache không giới hạn.

Đọc heap after-GC và xu hướng qua nhiều chu kỳ thay vì chỉ nhìn một snapshot heap used.

## 12. Allocation rate và khoảng thời gian giữa các lần GC

Allocation rate cao làm vùng cấp phát cạn nhanh hơn. Nếu collector không thu hồi đủ nhanh hoặc không có headroom, pause có thể xuất hiện dày hơn hoặc application có thể bị allocation stall.

Một mô hình đơn giản:

~~~text
Thời gian đến khi vùng cấp phát cạn
  ≈ vùng trống có thể dùng / allocation rate
~~~

Đây chỉ là ước lượng trực giác; collector có nhiều vùng, TLAB, promotion và concurrent allocation. Nhưng nó cho thấy cùng một pause goal có thể đạt được dễ hơn ở allocation rate thấp so với allocation rate rất cao.

Ví dụ:

| Headroom giả định | Allocation rate | Thời gian tiêu thụ headroom |
|---:|---:|---:|
| 512 MiB | 64 MiB/s | khoảng 8 s |
| 512 MiB | 256 MiB/s | khoảng 2 s |
| 1 GiB | 256 MiB/s | khoảng 4 s |

Số liệu chỉ minh họa. Headroom không phải toàn bộ heap free và collector có thể thu hồi trong lúc allocation tiếp tục.

## 13. CPU quota và container limits

Collector cần CPU để chạy GC thread. Trong container có CPU quota, GC thread có thể bị throttling khi process dùng hết quota. Điều này có thể làm:

- Concurrent marking/relocation kéo dài.
- Evacuation không theo kịp allocation.
- Pause work hoàn thành chậm hơn.
- Application threads và GC threads cạnh tranh CPU.

Nếu container có 2 CPU nhưng cấu hình/quan sát dựa trên host có nhiều core, số GC thread và throughput thực tế có thể không phù hợp. Kiểm tra cgroup/container awareness của JDK và CPU quota thực tế.

Các lệnh quan sát:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Đối chiếu CPU usage, throttling metrics của container và GC log. Không nên chỉ tăng `ParallelGCThreads` hoặc `ConcGCThreads` nếu quota không đủ; tăng thread có thể làm contention nặng hơn.

## 14. Đọc GC log để đánh giá pause goal

Trên HotSpot, bật unified logging:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Khi đọc log, hãy ghi nhận:

1. Collector và JDK version.
2. Loại collection: young, mixed, concurrent cycle, full.
3. Pause duration từng event.
4. Heap used trước/sau và live data sau collection.
5. Evacuation/compaction result.
6. Safepoint reaching time và at-safepoint time nếu có.
7. Concurrent cycle duration và CPU.
8. Dấu hiệu allocation failure, evacuation failure hoặc Full GC.

Không chỉ lấy giá trị pause lớn nhất. Hãy tính phân phối và tần suất:

- p50/p95/p99 pause.
- Maximum pause trong cửa sổ.
- Tổng thời gian pause trong cửa sổ.
- Số pause mỗi phút.
- Khoảng cách giữa các pause.

Ví dụ giả định:

| Metric trong 10 phút | Collector A | Collector B |
|---|---:|---:|
| p95 pause | 85 ms | 28 ms |
| p99 pause | 170 ms | 55 ms |
| Max pause | 420 ms | 130 ms |
| Tổng pause | 3,2 s | 5,8 s |
| Throughput | 12.000 req/s | 11.300 req/s |

Collector B có pause thấp hơn nhưng tổng thời gian GC và throughput khác. Việc chọn phụ thuộc SLA latency và khả năng throughput, không chỉ một cột.

## 15. Đo application latency cùng GC

Để biết pause có ảnh hưởng SLO hay không, thu thập:

- Request latency histogram p50/p95/p99/p99.9 nếu số mẫu đủ.
- Request rate, completed throughput và error rate.
- GC pause timeline.
- CPU usage và throttling.
- Thread pool queue, monitor contention và downstream latency.

Nếu p99 tăng đúng các cửa sổ có pause lớn, GC có thể là một phần nguyên nhân. Nếu p99 tăng nhưng GC pause không thay đổi, hãy tìm queueing, I/O, lock hoặc CPU contention.

### 15.1. Percentile phải có đủ mẫu

Percentile là thống kê trên một tập mẫu. p99 của 100 request gần như chỉ phản ánh một vài mẫu cuối và dễ biến động. Cần đủ số request và cửa sổ đo phù hợp với traffic thực tế.

Không nên so sánh p99 của hai collector nếu:

- Offered load khác nhau.
- Một test có ít request hơn đáng kể.
- Warm-up hoặc cache state khác nhau.
- Downstream service ở trạng thái khác.
- Test chạy trên CPU quota hoặc memory limit khác.

## 16. JFR để tương quan GC với runtime

Java Flight Recorder có thể ghi GC events, heap summaries, allocation, CPU samples, thread states và một số event runtime khác tùy JDK/settings.

Bắt recording:

~~~bash
jcmd <pid> JFR.start name=gc-analysis settings=profile duration=180s filename=gc-analysis.jfr
~~~

Xem summary:

~~~bash
jfr summary gc-analysis.jfr
~~~

Trong Java Mission Control, xem:

- Garbage Collections và pause phases.
- Heap after GC và allocation rate.
- CPU load và execution samples.
- Thread park/monitor contention.
- Compilation hoặc safepoint events nếu recording có.

JFR giúp tương quan sự kiện theo timeline. Event có sẵn và độ chi tiết phụ thuộc phiên bản JDK và recording configuration.

## 17. Tuning pause goal có phương pháp

Không nên giảm pause goal liên tục cho đến khi log xuất hiện các con số mong muốn. Một quy trình an toàn hơn:

### Bước 1: Xác định SLO thực tế

Ví dụ:

- p99 request dưới 250 ms.
- Error rate dưới ngưỡng đã định.
- Throughput tối thiểu 8.000 request/s.
- Memory footprint nằm trong giới hạn container.

Pause budget chỉ là một phần của latency budget. Không nên đặt GC pause target bằng toàn bộ request latency SLO.

### Bước 2: Thu baseline

Chạy workload đại diện và ghi GC log, JFR, latency histogram, CPU và memory. Giữ cấu hình, dữ liệu và offered load cố định.

### Bước 3: Phân loại pause

Tách young/mixed/full GC, safepoint rendezvous và VM operation khác. Xác định pause dài do nhiều object sống, evacuation failure, CPU throttling hay thread đến safepoint muộn.

### Bước 4: Thay đổi một biến

Ví dụ thay pause goal từ 200 ms xuống 150 ms, giữ các yếu tố khác. Không đồng thời đổi heap, collector, thread count và workload.

### Bước 5: Đo trade-off

So sánh p95/p99/max pause, tổng GC time, throughput, CPU, allocation stalls, heap occupancy và error rate.

### Bước 6: Kiểm chứng nhiều lần

Lặp lại trong các process mới, qua nhiều cửa sổ tải và trạng thái cache khác nhau. Kiểm tra cả peak load và workload bình thường.

### Bước 7: Rollout có kiểm soát

Thử trên canary hoặc nhóm instance nhỏ. Theo dõi SLO và có rollback khi throughput/error rate hoặc memory pressure xấu đi.

## 18. Ví dụ diễn giải tuning

Giả sử một service dùng G1 có cấu hình:

~~~bash
-XX:+UseG1GC
-XX:MaxGCPauseMillis=200
-Xms4g
-Xmx4g
~~~

GC log cho thấy pause p99 260 ms, có một số pause 450 ms. Trước khi hạ target, hãy hỏi:

1. Các pause 450 ms là young/mixed hay Full GC?
2. Có evacuation failure không?
3. Bao nhiêu thời gian là reaching safepoint?
4. Live set và heap after-GC có xu hướng tăng không?
5. Allocation rate có tăng đột biến?
6. Container có CPU throttling?
7. p99 request có tăng cùng timestamp không?

Nếu pause dài do Full GC sau evacuation failure, hạ target từ 200 xuống 100 ms không giải quyết gốc rễ. Cần xem headroom, live set, region availability và allocation pressure.

Nếu pause young thường xuyên vượt goal do collection set lớn, điều chỉnh target có thể làm thay đổi kích thước collection set và tần suất collection. Nhưng phải đo throughput và tổng GC time vì pause nhỏ hơn có thể đổi lấy nhiều lần GC hơn.

## 19. Giới hạn của hard real-time trên JVM tổng quát

Hard real-time yêu cầu deadline có thể được bảo đảm theo mô hình hệ thống xác định. Một collector có pause goal không đủ để chứng minh điều đó.

Ngoài GC, latency của Java process còn chịu ảnh hưởng:

- JIT compilation và deoptimization.
- Class loading/initialization.
- Safepoint và VM operation.
- OS scheduling và CPU throttling.
- Page fault, memory pressure và swap.
- Lock contention và thread scheduling.
- Native code, JNI và driver.
- Network, storage và downstream dependency.

Ngay cả khi một collector có pause rất thấp trong benchmark, điều đó không chứng minh toàn bộ ứng dụng có deadline cứng.

### 19.1. Soft real-time và hard real-time

- **Soft real-time:** deadline quan trọng nhưng một số lần trễ vẫn có thể chấp nhận; chất lượng dịch vụ giảm khi trễ.
- **Hard real-time:** bỏ lỡ deadline được xem là thất bại hệ thống; cần giới hạn thời gian có thể chứng minh.

Nhiều dịch vụ web, API và batch processing thuộc nhóm latency-sensitive hoặc soft real-time hơn là hard real-time.

Nếu yêu cầu hard real-time, cần kiến trúc, runtime, OS và quy trình kiểm chứng chuyên biệt; không thể đạt bảo đảm chỉ bằng cách đặt `MaxGCPauseMillis=1`.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `MaxGCPauseMillis=200` bảo đảm mọi pause dưới 200 ms | Đây là pause goal mềm của collector hỗ trợ, không phải hard cap |
| GC pause bằng request latency | Request latency còn gồm queue, CPU, I/O, lock và downstream |
| Collector low-latency không có pause | Vẫn có pha đồng bộ và giới hạn trong điều kiện bất lợi |
| Giảm pause goal luôn cải thiện ứng dụng | Có thể tăng tần suất GC, overhead và giảm throughput |
| G1 luôn đáp ứng pause target | Heuristic có thể không đạt khi live set, allocation hoặc CPU bất lợi |
| Full GC cũng bị giới hạn bởi pause goal | Full GC/fallback có thể vượt target đáng kể |
| ZGC không dùng CPU khi application chạy | Concurrent GC tiêu thụ CPU và memory bandwidth |
| Tăng heap luôn giảm pause | Có thể tăng footprint và không giải quyết live set/leak |
| Tổng pause thấp nghĩa p99 tốt | Cần tương quan pause với request latency và phân phối |
| Safepoint reaching time là GC work | TTSP là thời gian rendezvous; at-safepoint là thời gian VM operation |
| Một benchmark chứng minh hard real-time | Benchmark chỉ mô tả các lần chạy đã quan sát, không chứng minh mọi trường hợp |
| GC log không có pause dài nghĩa service không có tail latency | Tail latency có thể đến từ I/O, queue, lock hoặc CPU |

## Ghi nhớ

Pause-time goal là mục tiêu mềm để collector điều chỉnh công việc, không phải cam kết rằng mọi pause hoặc mọi request đều nằm dưới một giới hạn. `-XX:MaxGCPauseMillis` của G1 hướng heuristic đến pause mong muốn; nó không ngăn Full GC, evacuation failure, safepoint rendezvous chậm hoặc các VM operation khác vượt mục tiêu.

Đánh giá GC phải kết hợp pause distribution, tổng GC time, application latency percentiles, throughput, CPU, allocation rate, live set và memory footprint. Collector concurrent có thể giảm pause nhưng tiêu thụ CPU/bandwidth và vẫn có các pha dừng. Khi tuning, hãy xác định SLO, phân loại pause, thu baseline, thay một biến mỗi lần và kiểm chứng trên workload đại diện. Một pause goal không tạo ra hard real-time guarantee cho JVM hoặc toàn bộ ứng dụng.
