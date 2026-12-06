# Parallel GC và ưu tiên thông lượng

Parallel GC là bộ thu gom rác của HotSpot hướng đến **thông lượng ứng dụng** (application throughput). Nó dùng nhiều GC worker thread để thực hiện các pha thu gom dừng ứng dụng (stop-the-world), nhờ đó tận dụng nhiều lõi CPU và rút ngắn thời gian xử lý một đợt GC so với cách thực hiện tuần tự trong những workload phù hợp.

Trong HotSpot, Parallel GC thường kết hợp Parallel Scavenge cho thế hệ trẻ (young generation) và Parallel Old cho thế hệ già (old generation). Cả hai đều dùng nhiều worker và có các pha dừng ứng dụng. Collector này phù hợp với workload có nhiều công việc CPU hoặc batch, nơi tổng thời gian xử lý quan trọng hơn việc giữ từng pause thật ngắn. Đổi lại, một đợt thu gom có thể tạo pause dài, đặc biệt khi heap lớn hoặc có nhiều object sống.

Ưu tiên thông lượng không có nghĩa Parallel GC bỏ qua latency. HotSpot có các mục tiêu như thời gian pause tối đa và tỷ lệ thời gian dành cho GC, đồng thời có thể điều chỉnh kích thước các vùng heap để cân bằng mục tiêu. Những mục tiêu này là hướng dẫn cho chính sách thích nghi, không phải cam kết hard real-time.

Bài học thuộc phần Các bộ thu gom của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào kiến trúc Parallel GC, cách thu gom young/old generation, ý nghĩa của các mục tiêu thông lượng và pause, cấu hình HotSpot, cách đọc GC log và quy trình đánh giá collector trên workload thực tế.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích Parallel GC và mục tiêu tối ưu thông lượng.
- Phân biệt vai trò của Parallel Scavenge và Parallel Old.
- Mô tả các pha chính của young GC và old/full GC.
- Hiểu vì sao Parallel GC dừng các luồng ứng dụng và dùng nhiều GC worker.
- Giải thích các mục tiêu MaxGCPauseMillis, GCTimeRatio và adaptive sizing.
- Cấu hình Parallel GC bằng các cờ HotSpot thường gặp.
- Đọc GC log để đánh giá pause, throughput, heap occupancy và promotion.
- Chọn workload phù hợp và điều chỉnh collector dựa trên số liệu.

## 1. Parallel GC là gì?

Parallel GC là một collector generational của HotSpot sử dụng nhiều luồng GC để thực hiện công việc thu gom. Nó được thiết kế để đạt thông lượng ứng dụng cao bằng cách giảm tổng thời gian ứng dụng phải dành cho GC, đồng thời khai thác nhiều lõi CPU khi thực hiện các pha thu gom.

Thông lượng ứng dụng có thể được hiểu khái quát là phần thời gian tiến trình dùng để thực thi công việc của ứng dụng, thay vì thực hiện GC:

\[
\text{Throughput} =
\frac{\text{Application time}}
{\text{Application time} + \text{GC time}}
\]

Ví dụ, nếu trong một khoảng quan sát ứng dụng chạy công việc hữu ích 99 giây và dành 1 giây cho GC, thông lượng theo cách tính này xấp xỉ 99%. Đây là phép nhìn tổng thể; nó không mô tả độ trễ của từng request hoặc từng pause.

### 1.1. Parallel GC và stop-the-world

Các pha thu gom chính của Parallel GC là stop-the-world (STW). Khi một pha STW bắt đầu:

1. JVM đưa các luồng ứng dụng (mutator threads) đến trạng thái an toàn cần thiết.
2. Các luồng ứng dụng tạm dừng thực thi Java code.
3. GC worker threads thực hiện công việc thu gom song song.
4. Khi pha GC hoàn tất, JVM cho các luồng ứng dụng tiếp tục.

Việc dùng nhiều worker có thể làm một pha thu gom hoàn tất nhanh hơn trên máy có nhiều CPU. Tuy nhiên, trong khoảng pause, ứng dụng không xử lý request mới bằng các luồng đang bị dừng. Một pause dài vẫn có thể làm tăng p99/p999 latency hoặc khiến client timeout.

### 1.2. Parallel GC không phải Concurrent GC

Tên “Parallel” nói về việc nhiều GC worker cùng thực hiện công việc. Nó không có nghĩa GC chạy đồng thời với ứng dụng.

| Thuật ngữ | Ý nghĩa |
|---|---|
| Parallel GC work | Nhiều GC worker cùng làm một pha thu gom |
| Stop-the-world | Các luồng ứng dụng bị dừng trong pha đó |
| Concurrent GC work | GC worker chạy đồng thời với luồng ứng dụng trong một số pha |

Parallel GC chủ yếu dùng các pha STW. Vì vậy, không nên nhầm Parallel GC với các collector có nhiều pha concurrent như G1, ZGC hoặc Shenandoah.

## 2. Hai thành phần chính: Parallel Scavenge và Parallel Old

Parallel GC trong HotSpot dùng cách thu gom generational:

- **Parallel Scavenge** thu gom young generation bằng nhiều worker.
- **Parallel Old** thu gom old generation bằng thuật toán mark-compact song song.

Young generation thường gồm Eden và hai survivor spaces. Object mới thường được cấp phát ở Eden. Object còn sống sau một hoặc nhiều lần young GC có thể được chuyển sang survivor space hoặc promote lên old generation.

Old generation giữ các object sống lâu hơn. Khi old generation chịu áp lực hoặc cần một lần thu gom toàn heap, Parallel Old có thể thực hiện pha thu gom và compact để tạo vùng trống liên tục.

Sơ đồ khái quát:

~~~text
Java heap
  |
  +-- Young generation
  |      |
  |      +-- Eden
  |      +-- Survivor 0
  |      +-- Survivor 1
  |              |
  |              +--> Young GC: Parallel Scavenge
  |                         |
  |                         +--> object sống sang survivor
  |                         +--> object đủ tuổi được promote
  |
  +-- Old generation
         |
         +--> Old/Full GC: Parallel Old
                    |
                    +--> mark object sống
                    +--> compact và thu hồi vùng trống
~~~

Sơ đồ chỉ thể hiện cấu trúc logic. Kích thước từng vùng và chính sách điều chỉnh có thể thay đổi theo heap, cờ JVM và hoạt động thích nghi.

## 3. Young GC với Parallel Scavenge

Young GC thường xảy ra khi Eden không còn đủ chỗ cho một yêu cầu cấp phát. Parallel Scavenge dùng nhiều worker để xác định object còn sống trong young generation và chuyển chúng đến vị trí mới.

### 3.1. Các bước khái quát

Một young collection thường có các công việc sau:

1. Dừng các luồng ứng dụng tại safepoint.
2. Xác định các root và các tham chiếu từ old generation có thể trỏ vào young generation.
3. Duyệt object còn sống trong Eden và survivor spaces.
4. Copy object sống sang survivor space đích hoặc promote sang old generation.
5. Cập nhật các tham chiếu đến object đã di chuyển.
6. Thu hồi vùng Eden và survivor space nguồn.
7. Tiếp tục các luồng ứng dụng.

Parallel Scavenge chia công việc cho nhiều worker. Các worker có thể xử lý những vùng object khác nhau, giúp tận dụng CPU trong thời gian pause.

### 3.2. Survivor và tuổi object

Object sống sót qua young GC có thể được copy sang survivor space. JVM theo dõi tuổi (age) của object qua các lần sống sót. Khi object đạt ngưỡng tuổi phù hợp hoặc survivor space không đủ chỗ, object có thể được promote lên old generation.

Một số yếu tố ảnh hưởng promotion:

- Tuổi của object.
- Kích thước và lượng object sống.
- Dung lượng survivor spaces.
- Tenuring threshold do JVM điều chỉnh.
- Áp lực bộ nhớ ở old generation.

Không nên mặc định mọi object sống qua một young GC đều vào old generation. Nhiều object có thể tiếp tục ở survivor spaces trong các chu kỳ sau.

### 3.3. Promotion và áp lực old generation

Nếu có nhiều object sống lâu hoặc survivor space không đủ, lượng object được promote có thể tăng. Điều này làm old generation đầy nhanh hơn và có thể dẫn đến old/full GC thường xuyên.

Khi điều tra, cần nhìn cả:

- Dung lượng Eden và survivor trước/sau GC.
- Lượng object sống sót.
- Dung lượng được promote.
- Occupancy của old generation.
- Tần suất và thời lượng old/full GC.

Chỉ nhìn số lần young GC không đủ để kết luận collector hoạt động tốt hay xấu.

## 4. Old GC với Parallel Old

Parallel Old là collector cho old generation, sử dụng nhiều worker và thuật toán mark-compact. Pha thu gom old generation có thể xảy ra khi old generation chịu áp lực cấp phát, khi promotion không đủ chỗ hoặc khi JVM cần thực hiện một lần Full GC.

### 4.1. Mark

GC xác định các object còn sống bằng cách duyệt từ các root và quan hệ tham chiếu. Object không còn reachable có thể được thu hồi.

### 4.2. Compact

Sau khi xác định object sống, Parallel Old có thể di chuyển chúng để tạo vùng nhớ trống liên tục. Compact giúp giảm phân mảnh và tạo điều kiện cho các lần cấp phát object lớn hơn trong old generation.

Việc di chuyển object đòi hỏi cập nhật tham chiếu. Đây là một phần công việc có thể tốn thời gian khi có nhiều object sống hoặc đồ thị tham chiếu lớn.

### 4.3. Vì sao old/full GC có thể pause dài?

Old generation thường chứa object sống lâu và nhiều cấu trúc dữ liệu được ứng dụng giữ lại. Khi lượng live data lớn, GC phải đánh dấu, xử lý tham chiếu và compact nhiều dữ liệu hơn.

Pause có thể tăng khi:

- Heap lớn và old generation có occupancy cao.
- Nhiều object còn sống.
- Đồ thị tham chiếu phức tạp.
- Có nhiều tham chiếu cần xử lý.
- Promotion thất bại hoặc cần một lần Full GC.
- CPU bị giới hạn hoặc GC worker cạnh tranh với workload khác.

Tăng số GC worker không luôn làm pause giảm tuyến tính. Băng thông bộ nhớ, đồng bộ nội bộ, cache CPU và lượng công việc tuần tự vẫn giới hạn tốc độ.

## 5. Vì sao Parallel GC hướng đến thông lượng?

Parallel GC phù hợp khi mục tiêu chính là hoàn thành nhiều công việc hữu ích trong tổng thời gian chạy. Các ví dụ:

- Batch processing.
- Tác vụ ETL hoặc xử lý dữ liệu theo lô.
- Công cụ dòng lệnh chạy đến khi hoàn tất.
- Dịch vụ nội bộ có thể chấp nhận pause tương đối dài.
- Workload có nhiều CPU và không yêu cầu latency rất thấp ở từng request.

Trong các workload này, việc dừng ứng dụng trong một khoảng thời gian để GC dùng nhiều CPU có thể là lựa chọn hợp lý. Nếu collector giảm tổng thời gian dành cho GC và ứng dụng hoàn tất nhiều công việc hơn, thông lượng có thể tốt hơn dù một số pause dài.

### 5.1. Throughput cao không đồng nghĩa latency thấp

Hai chỉ số trả lời hai câu hỏi khác nhau:

- Throughput: trong một giây hoặc một phút, hệ thống hoàn tất được bao nhiêu công việc?
- Latency: một request cụ thể phải chờ bao lâu để nhận kết quả?

Parallel GC có thể đạt throughput tốt nhưng tạo pause STW đủ dài để làm p99 latency xấu. Với hệ thống tương tác nhạy latency, cần đánh giá pause distribution và tail latency, không chỉ GC time tổng.

### 5.2. Đánh đổi giữa pause, throughput và footprint

Khi điều chỉnh heap và GC, thường phải cân bằng:

1. Pause goal: giới hạn thời gian một lần dừng ứng dụng.
2. Throughput goal: giới hạn tỷ lệ thời gian dành cho GC.
3. Footprint goal: giữ heap và tài nguyên sử dụng ở mức hợp lý.

Một mục tiêu chặt hơn có thể khiến JVM phải tăng dung lượng vùng cấp phát, thu gom thường xuyên hơn hoặc dùng nhiều CPU hơn. Không có cấu hình duy nhất tối ưu đồng thời cả ba mục tiêu cho mọi workload.

## 6. Adaptive sizing của Parallel GC

Parallel Scavenge có chính sách adaptive sizing để điều chỉnh kích thước Eden, survivor spaces và các thế hệ theo hành vi cấp phát và mục tiêu hiệu năng. Thay vì cố định mọi vùng heap, JVM quan sát thời gian GC, lượng object sống và khả năng cấp phát để điều chỉnh.

Một số mục tiêu/cờ thường gặp:

| Cờ | Ý nghĩa |
|---|---|
| -XX:MaxGCPauseMillis=N | Mục tiêu pause tối đa theo mili giây |
| -XX:GCTimeRatio=N | Mục tiêu tỷ lệ thời gian GC so với thời gian ứng dụng |
| -XX:+UseAdaptiveSizePolicy | Bật chính sách điều chỉnh kích thước thích nghi; thường được bật mặc định với Parallel GC trên HotSpot |
| -Xms<size> | Kích thước heap ban đầu/tối thiểu được cấu hình |
| -Xmx<size> | Giới hạn heap tối đa |

Các cờ và giá trị mặc định phụ thuộc phiên bản HotSpot. Hãy kiểm tra trên JDK thực tế bằng lệnh java -XX:+PrintFlagsFinal -version hoặc jcmd <pid> VM.flags.

### 6.1. MaxGCPauseMillis

Ví dụ:

~~~bash
-XX:MaxGCPauseMillis=200
~~~

Đây là mục tiêu pause, không phải giới hạn cứng bảo đảm mọi pause đều dưới 200 ms. JVM có thể điều chỉnh kích thước young generation hoặc các thông số liên quan để cố gắng đáp ứng mục tiêu.

Nếu đặt mục tiêu pause quá thấp:

- Young generation có thể nhỏ hơn.
- GC có thể xảy ra thường xuyên hơn.
- Thời gian tổng dành cho GC có thể tăng.
- Throughput có thể giảm.

Nếu workload có nhiều object sống hoặc old collection nặng, mục tiêu pause có thể không đạt được dù đã điều chỉnh heap.

### 6.2. GCTimeRatio

GCTimeRatio đặt mục tiêu tỷ lệ thời gian dành cho GC so với thời gian chạy ứng dụng. Công thức khái quát của tỷ lệ mục tiêu là:

\[
\text{GC time fraction} \approx \frac{1}{1 + \text{GCTimeRatio}}
\]

Ví dụ, GCTimeRatio bằng 99 tương ứng mục tiêu GC chiếm xấp xỉ 1% tổng thời gian trong mô hình tỷ lệ này:

\[
\frac{1}{1+99} = 0.01
\]

Đây là mục tiêu thích nghi chứ không phải giới hạn cứng. Nếu đặt GCTimeRatio cao hơn, JVM được yêu cầu hướng đến tỷ lệ thời gian GC thấp hơn; điều đó có thể cần heap lớn hơn hoặc thay đổi chính sách cấp phát.

### 6.3. Heap size và adaptive sizing

Xms và Xmx xác định khoảng heap mà JVM được phép dùng. Heap quá nhỏ có thể khiến young/full GC diễn ra thường xuyên. Heap quá lớn có thể làm footprint tăng và một số lần thu gom phải xử lý lượng dữ liệu lớn hơn.

Đặt Xms bằng Xmx có thể giảm việc thay đổi dung lượng heap trong một số môi trường, nhưng cũng làm JVM giữ cam kết bộ nhớ lớn hơn ngay từ đầu. Cần xem memory limit của container và tiến trình khác trên máy.

Không nên tăng Xmx như phản xạ đầu tiên khi GC thường xuyên. Trước tiên hãy xác định allocation rate, live set, promotion rate, heap occupancy và nguyên nhân Full GC.

## 7. Cấu hình Parallel GC trên HotSpot

Để chọn Parallel GC, có thể dùng:

~~~bash
java -XX:+UseParallelGC -jar application.jar
~~~

Một cấu hình ví dụ cho workload batch:

~~~bash
java -XX:+UseParallelGC -Xms4g -Xmx4g -XX:MaxGCPauseMillis=500 -XX:GCTimeRatio=99 -XX:ParallelGCThreads=8 -jar batch-job.jar
~~~

Đây chỉ là cấu hình minh họa, không phải khuyến nghị mặc định. Cần chọn heap, pause goal, throughput goal và số GC worker dựa trên workload, CPU quota, memory limit và số liệu đo.

### 7.1. ParallelGCThreads

ParallelGCThreads đặt số worker song song mà HotSpot dùng cho một số pha GC. Nếu số worker quá thấp, GC có thể không tận dụng đủ CPU. Nếu quá cao:

- GC worker cạnh tranh CPU với ứng dụng và tiến trình khác.
- Lợi ích tăng thêm có thể giảm do giới hạn băng thông bộ nhớ.
- Context switching và chi phí đồng bộ có thể tăng.
- Trong container có CPU quota nhỏ, cấu hình quá cao có thể gây throttling.

JVM thường chọn giá trị ergonomics dựa trên số CPU khả dụng và cấu hình runtime. Chỉ override khi đo đạc cho thấy lựa chọn mặc định chưa phù hợp.

### 7.2. Xác nhận collector thực sự được dùng

Đừng chỉ nhìn command line. Hãy kiểm tra cờ và log khởi động:

~~~bash
java -XX:+PrintCommandLineFlags -XX:+UseParallelGC -version
~~~

Với tiến trình đang chạy:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Tên cờ và thông tin được in phụ thuộc phiên bản. Mục tiêu là xác nhận runtime đang dùng đúng collector và các tham số đã dự kiến.

### 7.3. Không giả định Parallel GC là collector mặc định

Collector mặc định có thể thay đổi theo JDK, cấu hình máy và chính sách ergonomics của HotSpot. Nhiều bản HotSpot hiện đại thường chọn G1 trong cấu hình server thông dụng, nhưng không nên dựa vào giả định này cho mọi bản phân phối hoặc mọi môi trường.

Nếu muốn đánh giá Parallel GC, hãy chỉ định rõ UseParallelGC trong lần thử và ghi lại phiên bản JDK cùng các cờ thực tế.

## 8. Đọc GC log của Parallel GC

GC log cho biết khi nào collection xảy ra, loại collection, thời gian pause, lượng heap trước/sau và các pha con mà JVM ghi nhận.

Trên HotSpot JDK 9 trở lên, unified logging có thể bật bằng:

~~~bash
java -XX:+UseParallelGC -Xlog:gc*,gc+heap=info,gc+ergo=debug:file=gc.log:time,uptime,level,tags -jar application.jar
~~~

Để xem tag và mức log có sẵn trên runtime, có thể tham khảo trợ giúp unified logging của JDK tương ứng. Log mức debug có thể tạo lượng dữ liệu lớn; chỉ bật khi cần và lưu ý overhead.

### 8.1. Những thông tin cần đọc

Khi xem GC log, tập trung vào:

- Loại collection: young, full hoặc event tương ứng của Parallel GC.
- Thời điểm bắt đầu và kết thúc.
- Pause duration.
- Heap occupancy trước và sau GC.
- Eden/survivor/old generation trước và sau.
- Dung lượng object được promote.
- Số worker hoặc thông tin pha song song nếu log cung cấp.
- Lý do collection hoặc allocation failure nếu được ghi.

Không nên dựa vào một dòng log riêng lẻ. Hãy xem chuỗi nhiều GC để biết xu hướng.

### 8.2. Ví dụ log minh họa

Một dòng log có thể có dạng khái quát:

~~~text
[...][info][gc] GC(12) Pause Young (Allocation Failure) 1024M->256M(4096M) 45.2ms
~~~

Ý nghĩa minh họa:

- GC(12): mã sự kiện GC thứ 12 trong tiến trình.
- Pause Young: một young collection STW.
- Allocation Failure: Eden hoặc vùng cấp phát young không đủ chỗ cho yêu cầu tiếp theo.
- 1024M->256M: occupancy heap trước và sau collection theo định dạng log đang dùng.
- (4096M): dung lượng heap hiện tại/được báo cáo trong dòng log.
- 45.2ms: thời gian pause.

Định dạng cụ thể có thể khác theo JDK và mức log. Không giả định mọi bản Parallel GC sẽ in đúng chuỗi trên.

### 8.3. Nhận diện vấn đề qua chuỗi GC

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Young GC xảy ra liên tục | Allocation rate cao, Eden nhỏ hoặc workload tạo nhiều object ngắn hạn |
| Old generation tăng sau mỗi young GC | Promotion rate cao hoặc live set lớn |
| Full GC thường xuyên | Old generation thiếu chỗ, promotion failure, explicit GC hoặc nguyên nhân runtime khác |
| Pause young tăng dần | Lượng object sống sót tăng, vùng young lớn hơn hoặc chi phí scan/copy tăng |
| Pause old/full rất dài | Live data lớn, compact tốn thời gian, CPU bị giới hạn hoặc heap lớn |
| GC time chiếm tỷ lệ cao | Heap sizing, allocation, retention hoặc cấu hình worker chưa phù hợp |
| Heap sau Full GC vẫn cao | Live set lớn, retention hoặc memory leak cần điều tra |

Đây là dấu hiệu định hướng, không phải chẩn đoán cuối cùng. Cần đối chiếu với heap dump, allocation profile, request rate và CPU.

## 9. Đo thông lượng và độ trễ

Vì Parallel GC ưu tiên throughput, đánh giá cần đo cả công việc hữu ích lẫn pause.

### 9.1. Chỉ số nên thu thập

- Throughput: request/second, records/second hoặc job completion time.
- GC time: tổng thời gian và tỷ lệ thời gian dành cho GC.
- Pause distribution: p50, p95, p99 và pause dài nhất.
- Young/full GC frequency.
- Heap occupancy trước và sau collection.
- Promotion rate và old generation occupancy.
- CPU usage của ứng dụng và GC workers.
- Container throttling hoặc CPU quota.
- Allocation rate và live set.

### 9.2. Đo trong workload đại diện

Không nên kết luận Parallel GC tốt hơn chỉ từ một lần chạy ngắn. Hãy:

1. Dùng cùng JDK, heap size và dữ liệu đầu vào cho các lần thử.
2. Giữ tải, concurrency và thời gian chạy tương đương.
3. Tách warmup khỏi giai đoạn đo nếu ứng dụng có JIT warmup.
4. Chạy nhiều lần để giảm ảnh hưởng nhiễu hệ thống.
5. Ghi GC log và metrics ứng dụng trong cùng khoảng thời gian.
6. So sánh throughput cùng pause distribution, không chỉ một chỉ số.

Với batch job, thời gian hoàn tất toàn bộ workload có thể là chỉ số chính. Với service tương tác, cần xem thêm tail latency và timeout.

## 10. Khi nào nên chọn Parallel GC?

Parallel GC thường đáng thử khi:

- Workload thiên về throughput hơn latency thấp.
- Máy có nhiều CPU và GC có thể tận dụng nhiều worker.
- Ứng dụng có thể chấp nhận các pause STW tương đối dài.
- Batch hoặc job chạy đến khi hoàn tất, không phải phục vụ request với SLA latency nghiêm ngặt.
- Live set và allocation pattern phù hợp với generational collection.

Các workload sau cần đánh giá cẩn thận:

- API server có SLA p99 rất thấp.
- Ứng dụng realtime hoặc gần realtime.
- Hệ thống có nhiều request đồng thời và không thể chấp nhận pause STW dài.
- Workload có live set rất lớn khiến old/full GC tốn thời gian.
- Container có CPU quota hạn chế khiến nhiều GC worker cạnh tranh với application threads.

Trong các trường hợp nhạy latency, có thể so sánh với G1, ZGC hoặc Shenandoah nếu JDK đang dùng hỗ trợ. Việc chọn collector phải dựa trên số liệu của workload, không dựa trên tên hoặc giả định chung.

## 11. Các tình huống điều chỉnh thường gặp

### 11.1. Young GC quá thường xuyên

Kiểm tra allocation rate, Eden size và thời gian sống của object. Nếu ứng dụng tạo nhiều object ngắn hạn, young GC thường xuyên có thể là hành vi bình thường. Nếu pause tổng hoặc GC time quá cao, hãy xem có thể giảm allocation không cần thiết hay điều chỉnh heap.

Không tăng young generation vô hạn. Young generation lớn hơn có thể giảm tần suất collection nhưng làm mỗi pause dài hơn và để lại ít chỗ hơn cho old generation.

### 11.2. Promotion rate cao

Kiểm tra object sống lâu, survivor occupancy, tenuring threshold và old generation. Promotion cao có thể là dấu hiệu workload giữ nhiều object lâu hơn, cache tăng hoặc dữ liệu được giữ lại ngoài dự kiến.

Nếu nghi ngờ retention, dùng heap dump và dominator tree để tìm object giữ live set.

### 11.3. Full GC thường xuyên

Tìm nguyên nhân cụ thể trong log:

- Old generation gần đầy.
- Promotion không đủ chỗ.
- Explicit GC từ ứng dụng hoặc thư viện.
- Allocation pattern tạo nhiều object sống lâu.
- Heap quá nhỏ so với live set.

Đừng chỉ tăng Xmx. Nếu live set thực sự tăng liên tục, tăng heap có thể chỉ trì hoãn Full GC mà không giải quyết retention.

### 11.4. Pause dài

Xem loại collection và lượng object sống. Young pause có thể tăng khi lượng object cần copy lớn. Old/full pause có thể tăng khi cần mark và compact nhiều object.

Nếu pause goal được đặt quá thấp, thử điều chỉnh mục tiêu theo SLA thực tế và so sánh throughput. Nếu cần pause rất ngắn, cân nhắc collector khác sau khi đo.

### 11.5. GC dùng quá nhiều CPU

Kiểm tra số GC worker, số CPU khả dụng, container quota và mức cạnh tranh CPU với ứng dụng. Giảm ParallelGCThreads có thể giảm tranh chấp nhưng cũng làm GC kéo dài hơn. Chỉ thay đổi sau khi đo cả pause lẫn throughput.

## 12. Quy trình tuning Parallel GC

Một quy trình có kiểm soát:

1. **Ghi nhận baseline:** JDK, JVM, collector, heap, CPU, container limit và command line.
2. **Đo workload:** throughput, latency, allocation rate, GC time và pause distribution.
3. **Đọc log:** phân loại young/full GC, promotion, occupancy và nguyên nhân collection.
4. **Xác định nút thắt:** allocation, live set, heap sizing, CPU worker hay downstream.
5. **Chọn một thay đổi:** ví dụ heap size, pause goal, GCTimeRatio hoặc ParallelGCThreads.
6. **Chạy lại cùng workload:** giữ các điều kiện khác càng giống càng tốt.
7. **So sánh kết quả:** throughput, tail latency, GC time, heap footprint và CPU.
8. **Kiểm tra ổn định:** chạy đủ lâu để quan sát các chu kỳ GC và biến động live set.
9. **Ghi lại cấu hình:** lưu cờ JVM và số liệu để có thể tái hiện.

Không thay đổi nhiều cờ cùng lúc. Nếu throughput tăng nhưng p99 latency vượt SLA, cấu hình đó không phù hợp với yêu cầu dịch vụ.

## 13. Ví dụ triển khai và phân tích

Giả sử một batch job xử lý 20 triệu bản ghi. Mỗi bản ghi tạo một số object tạm thời, nhưng phần lớn object không sống qua một young GC. Job chạy trên máy 16 CPU và có thể chấp nhận pause vài trăm mili giây.

Một cấu hình thử nghiệm có thể bắt đầu:

~~~bash
java -XX:+UseParallelGC -Xms4g -Xmx4g -XX:ParallelGCThreads=8 -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar batch-job.jar
~~~

Sau khi chạy, thu thập:

- Tổng thời gian job hoàn tất.
- Số lượng young GC và Full GC.
- Tổng GC time.
- Pause dài nhất và phân vị pause.
- Heap occupancy sau các collection.
- CPU usage và mức throttling.

Nếu log cho thấy young GC thường xuyên nhưng pause ngắn, old generation ổn định và tổng GC time thấp, có thể không cần điều chỉnh. Nếu Full GC lặp lại và old generation sau GC vẫn chiếm phần lớn heap, cần điều tra live set hoặc retention trước khi tăng heap.

Ví dụ này chỉ minh họa quy trình; giá trị 4g và 8 worker không phải cấu hình chuẩn cho mọi batch job.

## 14. So sánh Parallel GC với các collector khác

| Tiêu chí | Parallel GC | G1 | ZGC/Shenandoah |
|---|---|---|---|
| Mục tiêu nổi bật | Throughput | Cân bằng throughput và pause | Pause thấp |
| Thu gom | Generational, các pha chính STW | Region-based, có pha concurrent và STW | Nhiều công việc concurrent, có các pha STW ngắn |
| Pause | Có thể dài hơn khi heap/live set lớn | Có pause goal nhưng không hard real-time | Thiết kế để giảm pause, tùy phiên bản và cấu hình |
| CPU | Có thể dùng nhiều worker trong pause | Dùng CPU cho concurrent và STW work | Dùng CPU cho concurrent work |
| Phù hợp | Batch, throughput-oriented | General-purpose server workload | Workload nhạy latency hoặc heap lớn |

Đây là so sánh định hướng. Khả năng và đặc điểm cụ thể thay đổi theo JDK, collector version, nền tảng và cấu hình. Cần benchmark cùng workload thay vì chọn chỉ dựa trên bảng.

## 15. Những nhầm lẫn thường gặp

1. **“Parallel GC chạy đồng thời với ứng dụng.”** Không đúng. Parallel nói về nhiều GC worker; các pha thu gom chính là stop-the-world.
2. **“Parallel GC luôn nhanh hơn collector khác.”** Không đúng. Nó hướng đến throughput và chỉ phù hợp với workload, CPU và heap nhất định.
3. **“Throughput cao nghĩa là latency thấp.”** Không đúng. Pause STW có thể làm tail latency tăng dù tổng thời gian GC thấp.
4. **“Mọi object sống qua young GC đều được promote.”** Không đúng. Object có thể được copy sang survivor và sống qua nhiều chu kỳ.
5. **“Tăng ParallelGCThreads luôn làm pause ngắn hơn.”** Không đúng. CPU quota, memory bandwidth và contention giới hạn lợi ích.
6. **“MaxGCPauseMillis là giới hạn cứng.”** Không đúng. Đây là mục tiêu cho chính sách adaptive sizing.
7. **“GCTimeRatio=99 bảo đảm GC luôn chiếm đúng 1%.”** Không đúng. Đây là mục tiêu tỷ lệ, không phải bảo đảm.
8. **“Full GC thường xuyên chỉ cần tăng Xmx.”** Không đúng. Cần phân biệt heap nhỏ với live set tăng, promotion failure hoặc explicit GC.
9. **“Heap lớn hơn luôn tốt hơn.”** Không đúng. Heap lớn làm tăng footprint và có thể khiến một số pha thu gom xử lý nhiều dữ liệu hơn.
10. **“Parallel GC là collector mặc định trên mọi JDK.”** Không đúng. Default phụ thuộc phiên bản, nền tảng và ergonomics; cần xác nhận collector thực tế.

## 16. Checklist trước khi đưa Parallel GC vào production

- Đã xác nhận JDK, JVM vendor/version và collector thực tế.
- Đã đo workload đại diện, không chỉ chạy thử ngắn.
- Đã ghi throughput và latency, gồm cả p95/p99 nếu là service.
- Đã kiểm tra young/full GC frequency và pause distribution.
- Đã xem promotion rate và old generation occupancy.
- Đã kiểm tra CPU quota, số GC worker và mức cạnh tranh CPU.
- Đã kiểm tra Xms, Xmx, MaxGCPauseMillis và GCTimeRatio.
- Đã xác nhận memory limit của container hoặc máy đủ cho heap và native memory.
- Đã lưu GC log và cấu hình để tái hiện.
- Đã có phương án quay lại cấu hình trước nếu SLA hoặc throughput xấu đi.

## Kết luận

Parallel GC là collector generational của HotSpot hướng đến thông lượng. Parallel Scavenge thu gom young generation và Parallel Old thu gom old generation bằng nhiều worker. Các pha thu gom chính là stop-the-world; dùng nhiều worker giúp tận dụng CPU để hoàn thành GC nhanh hơn nhưng không loại bỏ pause đối với ứng dụng.

Các mục tiêu như MaxGCPauseMillis và GCTimeRatio hỗ trợ adaptive sizing, nhưng không phải cam kết hard real-time. Muốn tuning hiệu quả, hãy đo throughput, pause distribution, allocation, promotion, live set, CPU và heap occupancy trên workload đại diện. Parallel GC thường phù hợp với batch hoặc hệ thống ưu tiên tổng công việc hoàn tất; với ứng dụng nhạy latency, cần so sánh thêm collector khác và xác nhận bằng số liệu trước khi triển khai.
