# Phân biệt thu gom song song, đồng thời và stop-the-world

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt `parallel`, `concurrent` và `stop-the-world` (STW) trong hoạt động garbage collection.
- Giải thích vì sao parallel GC vẫn có thể dừng các application thread trong lúc thu gom.
- Phân biệt GC worker thread với application thread (mutator) và mô tả cách chúng chạy theo từng chế độ.
- Nhận biết một collector có thể kết hợp nhiều pha STW, parallel và concurrent trong cùng một chu kỳ.
- Đọc GC log để xác định pause, concurrent phase, thời gian đồng bộ safepoint và dấu hiệu thiếu tiến triển.
- So sánh ảnh hưởng của từng chế độ đến latency, throughput, CPU và memory footprint.
- Hiểu vai trò của write barrier, remembered set và cơ chế theo dõi thay đổi reference trong concurrent GC.
- Chọn chỉ số và công cụ phù hợp để điều tra GC pause hoặc CPU overhead.

## 1. Ba khái niệm mô tả ba khía cạnh khác nhau

Khi nói một garbage collector là parallel, concurrent hay stop-the-world, ta đang mô tả cách GC phối hợp với các thread và thời điểm GC chạy so với ứng dụng. Đây không phải ba lựa chọn loại trừ nhau.

- **Parallel (song song):** nhiều GC worker thread cùng thực hiện công việc thu gom tại cùng thời điểm. Parallel mô tả mức song song bên trong phần việc của GC.
- **Concurrent (đồng thời):** GC thực hiện công việc trong khi application thread vẫn tiếp tục chạy. Concurrent mô tả sự chồng lấp về thời gian giữa GC và ứng dụng.
- **Stop-the-world (STW):** các application thread liên quan bị tạm dừng để JVM thực hiện một pha cần trạng thái nhất quán. STW mô tả việc mutator có bị dừng hay không trong pha đó.

Vì vậy, một pha GC có thể vừa **parallel** vừa **STW**: nhiều GC worker chạy song song trong khi application thread đã dừng. Một pha khác có thể vừa **parallel** vừa **concurrent**: nhiều GC worker làm việc đồng thời với application thread. Một pha concurrent cũng có thể dùng một hoặc nhiều GC worker; concurrent không tự động có nghĩa là parallel.

Trong ngữ cảnh GC, application thread đôi khi được gọi là *mutator* vì nó tạo object và thay đổi reference trong heap. GC phải phối hợp với mutator để biết object nào còn sống và tránh thu hồi object vẫn đang được ứng dụng sử dụng.

## 2. Hình dung hai trục: GC worker và application thread

Hãy tách hai câu hỏi:

1. Có bao nhiêu GC worker cùng làm một pha? Một worker là serial; nhiều worker có thể xử lý parallel.
2. Application thread có được chạy trong lúc pha đó diễn ra không? Nếu có, pha đó concurrent; nếu bị dừng, pha đó STW.

```mermaid
flowchart TB
    A[Mot pha GC] --> B{Application thread co tiep tuc chay?}
    B -->|Khong| C[Stop-the-world]
    B -->|Co| D[Concurrent voi ung dung]
    C --> E{So GC worker?}
    D --> F{So GC worker?}
    E -->|Mot| G[Serial STW]
    E -->|Nhieu| H[Parallel STW]
    F -->|Mot| I[Concurrent GC voi mot worker]
    F -->|Nhieu| J[Parallel concurrent GC]
```

Sơ đồ phân loại một pha theo hai đặc tính độc lập. Một collector thực tế thường có nhiều pha khác nhau, do đó không thể gắn một nhãn duy nhất cho toàn bộ vòng đời GC rồi suy ra mọi pha đều có cùng cách chạy.

## 3. Stop-the-world có nghĩa gì?

### 3.1. Application thread tạm dừng tại điểm an toàn

Một số công việc GC cần JVM có thể xác định chính xác root reference và trạng thái object graph. Để đạt trạng thái đó, JVM yêu cầu các Java thread liên quan đi tới safepoint hoặc một trạng thái được coi là an toàn. Khi tất cả thread cần thiết đã phối hợp, VM operation có thể thực hiện pha STW.

Trong thời gian STW:

- Java application thread không tiếp tục thực thi Java code thông thường.
- GC worker, VM thread và một số thread runtime vẫn có thể chạy để thực hiện công việc của JVM.
- Hệ điều hành vẫn lập lịch các thread của tiến trình; STW không có nghĩa toàn bộ process hoặc toàn bộ OS thread đều bị đóng băng.
- Request đang chạy có thể bị kéo dài vì thread phục vụ request phải tạm dừng.

Một pause STW có thể rất ngắn hoặc dài tùy collector, kích thước heap, số lượng object, root set, cấu hình và tình trạng hệ thống.

### 3.2. STW không đồng nghĩa GC chỉ dùng một thread

Trong một pha parallel STW, application thread đã dừng nhưng nhiều GC worker có thể cùng mark, copy, evacuate hoặc xử lý region. Ví dụ, Parallel GC dùng nhiều worker để thực hiện collection trong khoảng dừng ứng dụng.

Điều này giúp giảm thời gian hoàn thành pha GC trên máy có nhiều CPU core, nhưng không loại bỏ pause. Application chỉ tiếp tục sau khi pha STW hoàn tất và JVM resume các thread.

### 3.3. STW là một khoảng thời gian có thể đo

GC log thường ghi một sự kiện pause, ví dụ:

```text
[info][gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 512M->180M(1024M) 8.4ms
```

Đây là dòng minh họa định dạng, không phải số liệu của một ứng dụng cụ thể. Nó cho biết một pha Young evacuation pause của G1, dung lượng heap trước/sau và thời gian pause. Trong pha này application thread bị dừng, còn GC worker có thể chạy parallel.

Không nên chỉ nhìn tổng thời gian GC trong một khoảng rồi gọi toàn bộ thời gian đó là STW. Một chu kỳ GC có thể có nhiều pause ngắn xen giữa các concurrent phase kéo dài hơn nhưng không dừng toàn bộ application thread.

## 4. Parallel GC: nhiều worker cùng thu gom

### 4.1. Parallel mô tả cách GC chia việc

Trong parallel collection, JVM chia công việc GC thành các phần để nhiều worker thread xử lý đồng thời. Ví dụ, các worker có thể duyệt những vùng heap khác nhau, đánh dấu object, copy object sống hoặc xử lý remembered set.

Với một pha parallel STW:

1. JVM yêu cầu application thread dừng tại safepoint.
2. GC worker nhận các phần việc cần xử lý.
3. Nhiều worker thực hiện công việc cùng lúc trên các CPU core khác nhau.
4. JVM đợi các worker hoàn tất và kết thúc VM operation.
5. Application thread được resume.

### 4.2. Lợi ích và chi phí

Lợi ích:

- Tận dụng nhiều CPU core để hoàn thành pha GC nhanh hơn.
- Có thể tăng throughput tổng thể trong workload ưu tiên lượng công việc hoàn thành.
- Giảm pause so với cách serial trong một số workload và cấu hình.

Chi phí:

- Application vẫn bị dừng trong pha STW.
- GC worker dùng CPU; nhiều worker hơn không luôn làm pause giảm tuyến tính.
- Worker có thể tranh CPU với các process khác hoặc chịu giới hạn CPU của container.
- Công việc chia sẻ, đồng bộ và memory bandwidth có thể trở thành bottleneck.

Parallel không có nghĩa mọi phần việc được chia đều. Một số pha có thể bị chi phối bởi thread chậm nhất, công việc không cân bằng hoặc bước tuần tự.

### 4.3. Serial GC và Parallel GC

| Đặc điểm | Serial GC | Parallel GC |
|---|---|---|
| Số GC worker cho pha chính | Thường một worker | Nhiều worker |
| Application thread trong pha collection | STW | STW |
| Mục tiêu thường gặp | Giảm chi phí runtime cho heap nhỏ/ít thread | Throughput cao nhờ tận dụng nhiều core |
| Hạn chế | Pha collection có thể kéo dài khi heap lớn | Vẫn có pause; có thể dùng nhiều CPU trong thời gian pause |

Tên “Parallel GC” trong HotSpot thường chỉ collector throughput-oriented, nhưng ý nghĩa khái niệm parallel áp dụng cho một pha GC dùng nhiều worker, không phải lời cam kết mọi pha đều parallel hoặc concurrent.

## 5. Concurrent GC: thu gom trong khi ứng dụng vẫn chạy

### 5.1. Concurrent mô tả sự chồng lấp

Trong một concurrent phase, GC worker làm việc trong khi application thread vẫn tiếp tục thực thi. Ví dụ, GC có thể đánh dấu object sống trong lúc ứng dụng vẫn tạo object mới và thay đổi reference.

Vì mutator vẫn thay đổi object graph, GC cần cơ chế theo dõi các thay đổi đó để không bỏ sót object sống. Tùy collector, cơ chế có thể gồm write barrier, card marking, remembered set, snapshot-at-the-beginning hoặc load barrier.

### 5.2. Concurrent không có nghĩa GC chạy miễn phí

GC worker và application thread cùng tiêu thụ tài nguyên:

- Cạnh tranh CPU core và CPU time.
- Cạnh tranh cache, memory bandwidth và truy cập heap.
- Write barrier hoặc load barrier thêm công việc vào đường thực thi của application.
- GC có thể cần thêm heap headroom để ứng dụng tiếp tục cấp phát trong khi collection chưa hoàn tất.

Do đó, concurrent GC có thể giảm pause dài nhưng làm tăng CPU overhead hoặc giảm throughput. Khi CPU bị giới hạn, concurrent phase kéo dài hơn và có thể không theo kịp allocation rate.

### 5.3. Concurrent phase có thể đi cùng các pause STW

Concurrent collector thường vẫn cần một số điểm dừng ngắn để thiết lập hoặc hoàn tất công việc:

- Initial mark hoặc root snapshot.
- Remark/final marking để xử lý thay đổi reference còn lại.
- Một số bước relocation/evacuation hoặc cập nhật metadata.
- Các thao tác runtime cần trạng thái thread nhất quán.

Tên pha và mức độ STW khác nhau theo collector. Không nên suy luận rằng collector được gọi là concurrent thì toàn bộ chu kỳ GC không có STW.

## 6. Vì sao concurrent GC cần barrier?

### 6.1. Vấn đề khi mutator thay đổi object graph

Giả sử GC đang đánh dấu từ object A và chưa quét tới field `A.next`. Trong lúc đó, application thread thay đổi reference. Nếu GC không ghi nhận thay đổi, nó có thể đánh dấu sai object graph và thu hồi object vẫn còn được ứng dụng tham chiếu.

GC cần một giao thức phối hợp với mutator để bảo đảm tính đúng đắn của tập object sống.

### 6.2. Write barrier

Write barrier là đoạn logic được thực hiện khi ứng dụng ghi một reference, nhằm ghi nhận thay đổi cần thiết cho GC. Ví dụ, collector có thể đánh dấu card chứa field bị thay đổi để quét lại vùng đó hoặc lưu reference cũ/mới vào một cấu trúc theo dõi.

Trong generational collector, card table/remembered set thường giúp GC xác định vùng old generation có reference tới young generation. Trong concurrent marking, barrier có thể giúp duy trì invariant đánh dấu khi mutator thay đổi graph.

Không phải mọi write barrier đều có cùng mục đích hoặc cùng thuật toán. Chi tiết phụ thuộc collector và pha GC.

### 6.3. Snapshot-at-the-beginning và SATB

Một số collector dùng Snapshot-at-the-Beginning (SATB) cho concurrent marking. Ý tưởng là bảo đảm GC đánh dấu được những object còn sống theo snapshot logic tại thời điểm bắt đầu pha mark, ngay cả khi mutator thay đổi reference trong lúc GC đang chạy.

Một dạng SATB barrier có thể ghi lại reference cũ trước khi field bị ghi đè, để GC không bỏ lỡ object mà snapshot ban đầu cần coi là reachable. Sau đó collector xử lý các reference đã ghi nhận.

SATB là một ví dụ về cách concurrent collector duy trì tính đúng đắn; không phải mọi collector đều dùng cùng một thuật toán.

## 7. Một chu kỳ GC có thể kết hợp cả ba chế độ

### 7.1. Ví dụ khái niệm với G1

G1 chia heap thành các region và tổ chức collection theo nhiều pha. Một chu kỳ có thể bao gồm:

1. **Young evacuation pause:** STW; nhiều GC worker có thể parallel evacuate các region young.
2. **Concurrent marking:** GC worker chạy trong khi application thread tiếp tục; collector theo dõi thay đổi reference bằng barrier.
3. **Remark/cleanup:** có các bước cần STW hoặc pha xử lý ngắn; cách chia cụ thể phụ thuộc phiên bản và trạng thái heap.
4. **Mixed evacuation pause:** STW; parallel evacuate một số young và old regions được chọn.

Vì vậy, nói “G1 là concurrent collector” không có nghĩa mọi collection event của G1 đều concurrent. Các evacuation pause của G1 vẫn là STW.

### 7.2. Collector khác nhau có trade-off khác nhau

| Collector trong HotSpot | Cách phối hợp điển hình | Mục tiêu/đặc điểm khái quát |
|---|---|---|
| Serial GC | Các pha collection chính STW, dùng ít worker/serial | Đơn giản, phù hợp một số heap nhỏ hoặc môi trường ít CPU |
| Parallel GC | Pha collection chính STW, nhiều GC worker parallel | Ưu tiên throughput |
| G1 | Kết hợp STW parallel evacuation với concurrent marking và các pha hỗ trợ | Cân bằng throughput/latency trên heap lớn vừa và lớn |
| ZGC | Nhiều pha mark/relocate concurrent, có các pha STW ngắn | Hướng tới pause rất thấp, dùng barrier và cơ chế relocation riêng |
| Shenandoah | Nhiều pha marking/evacuation/compaction concurrent, vẫn có một số pha STW | Hướng tới pause thấp bằng concurrent relocation/compaction |

Bảng mô tả xu hướng kiến trúc, không phải lịch pha đầy đủ hoặc cam kết latency. Tên pha, tính năng và trạng thái hỗ trợ phụ thuộc JDK, nền tảng và cấu hình. Hãy đọc tài liệu của đúng JDK/collector đang chạy.

### 7.3. Không đánh đồng tên collector với một chế độ duy nhất

Một collector có thể:

- Dùng STW cho root processing nhưng concurrent cho marking.
- Dùng parallel worker trong một pause STW.
- Dùng concurrent worker để relocate object trong khi mutator vẫn chạy.
- Dùng barrier để theo dõi reference thay đổi.

Khi đọc log, hãy phân loại từng event/phase thay vì chỉ nhìn tên collector.

## 8. Stop-the-world pause và latency của ứng dụng

### 8.1. Pause ảnh hưởng request như thế nào?

Nếu một request thread bị dừng 30 ms trong lúc đang xử lý, request đó thường phải chờ thêm ít nhất khoảng thời gian pause tương ứng trước khi tiếp tục. Nhiều pause có thể đẩy latency p95/p99 tăng dù thời gian xử lý trung bình không đổi nhiều.

Trong service real-time hoặc tương tác người dùng, tail latency có thể quan trọng hơn throughput trung bình. Vì vậy, một collector có throughput cao nhưng pause dài có thể không phù hợp với mục tiêu latency của ứng dụng.

### 8.2. Concurrent GC giảm pause nhưng có thể làm tăng tổng CPU

Concurrent collector chuyển một phần công việc sang lúc application đang chạy. Request không bị dừng trong phần concurrent work, nhưng GC worker vẫn sử dụng CPU và memory bandwidth. Nếu máy đã gần bão hòa CPU, request có thể chậm hơn do cạnh tranh tài nguyên ngay cả khi không có pause dài.

### 8.3. Pause time không phải toàn bộ chi phí GC

Để đánh giá GC, cần xem:

- Tổng thời gian application bị dừng.
- Tổng CPU time dành cho GC worker.
- Throughput của application.
- Concurrent cycle duration và khả năng theo kịp allocation.
- Heap occupancy, live set và memory headroom.
- Allocation failure, evacuation failure hoặc Full GC.

Một collector có pause ngắn nhưng concurrent cycle kéo dài và tiêu thụ CPU cao vẫn có thể không đáp ứng yêu cầu vận hành.

## 9. Đọc GC log để phân biệt các chế độ

### 9.1. Bật unified GC logging

Trên JDK 9 trở lên:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar application.jar
```

Tùy chọn này ghi GC và safepoint log ra file. Mức chi tiết và tag có thể điều chỉnh theo câu hỏi; log chi tiết hơn có thể tăng lượng dữ liệu ghi.

### 9.2. Nhận diện STW pause

Một event có dạng `Pause Young`, `Pause Full` hoặc `Pause Remark` thường biểu thị một pause. Cần đọc tên event, collector, thời lượng và phần chi tiết để biết chính xác pha nào diễn ra.

Ví dụ minh họa:

```text
[info][gc] GC(21) Pause Young (Normal) (G1 Evacuation Pause) 640M->220M(2048M) 11.2ms
[info][gc] GC(22) Pause Remark 310M->310M(2048M) 3.1ms
```

Đây là log giả lập để minh họa cách đọc. Cả hai dòng đều là pause event. Trong G1, evacuation pause thường STW và có thể dùng nhiều worker; remark cũng là một pha dừng ứng dụng trong chu kỳ marking.

### 9.3. Nhận diện concurrent phase

Concurrent phase có thể được ghi bằng các dòng như `Concurrent Mark`, `Concurrent Rebuild Remembered Sets`, `Concurrent Cleanup` hoặc tên tương ứng của collector/JDK.

Ví dụ minh họa:

```text
[info][gc] GC(20) Concurrent Mark Cycle
[info][gc] GC(20) Concurrent Mark 145.6ms
[info][gc] GC(20) Concurrent Mark Cycle 162.0ms
```

Các dòng này cho biết một phần công việc marking chạy concurrent trong khoảng thời gian dài hơn pause ngắn. Thời gian concurrent phase không đồng nghĩa application bị dừng suốt khoảng đó.

Tên event và cách trình bày khác nhau giữa collector và JDK. Không nên parse log bằng một regex duy nhất cho mọi phiên bản nếu chưa kiểm tra format.

### 9.4. Đọc safepoint log riêng

GC pause thường liên quan safepoint, nhưng thời gian đạt safepoint và thời gian VM operation là hai thành phần khác nhau. Unified logging có thể bật chi tiết safepoint:

```bash
java -Xlog:safepoint*=debug,gc*=info:file=gc-safepoint.log:time,uptime,level,tags -jar application.jar
```

Khi phân tích pause dài, tách:

- **Time to reach safepoint:** thời gian chờ các thread cần thiết phối hợp và đến trạng thái an toàn.
- **At-safepoint/VM operation time:** thời gian GC hoặc VM operation thực hiện công việc khi application thread đã dừng.
- **Resume/cleanup:** công việc kết thúc và cho phép application tiếp tục.

Nếu thời gian reaching safepoint lớn, cần điều tra thread chưa tới polling point, scheduling, native transition hoặc JNI critical region. Nếu VM operation time lớn, hãy xem pha GC cụ thể và công việc đang chiếm thời gian.

## 10. Các dấu hiệu bất thường trong GC log

| Dấu hiệu | Diễn giải có thể | Hướng kiểm tra |
|---|---|---|
| Pause STW dài | Collection có nhiều object/region cần xử lý, copy chậm hoặc root processing lớn | GC phase details, live set, object count, worker utilization |
| Concurrent cycle kéo dài | GC cạnh tranh CPU, heap lớn hoặc marking/relocation nhiều việc | CPU, allocation rate, concurrent worker activity, heap headroom |
| Concurrent cycle không theo kịp allocation | Ứng dụng tạo object nhanh hơn tốc độ GC hoàn thành | Allocation rate, heap sizing, collector pacing và cycle duration |
| Nhiều pause ngắn liên tiếp | Tần suất collection cao hoặc heap region pressure | Pause frequency, allocation rate, young generation/region sizing |
| Full GC | Collector cần xử lý toàn heap hoặc đường cấp phát/evacuation không còn đáp ứng | Full GC cause, heap occupancy sau GC, promotion/evacuation failure |
| CPU cao trong concurrent phase | GC và application cùng tranh CPU | GC worker CPU, container quota, application throughput |
| Safepoint reaching time cao | Một hoặc nhiều thread chậm phối hợp tới safepoint | Safepoint log, thread dump, native call và scheduler |

Một dòng log riêng lẻ thường chưa đủ để xác định nguyên nhân. Cần xem chuỗi event trước/sau, heap trước/sau, allocation rate và workload tại thời điểm đó.

## 11. Quan sát GC worker và application thread

### 11.1. Thread dump

Lấy thread dump:

```bash
jcmd <pid> Thread.print -l
```

Thread dump có thể cho thấy GC worker, VM thread và application thread tùy JDK. Trong lúc STW, application thread có thể xuất hiện ở trạng thái liên quan safepoint hoặc stack runtime; GC worker đang thực hiện pha có thể nằm trong GC code.

Thread dump chỉ là snapshot và không thay thế GC log. Nếu cần biết thread nào dùng CPU trong khoảng thời gian, dùng JFR hoặc OS profiler.

### 11.2. Java Flight Recorder

JFR có thể ghi các event liên quan GC, safepoint, thread CPU, allocation và execution sample. Bắt đầu recording:

```bash
jcmd <pid> JFR.start name=gc-analysis settings=profile duration=60s filename=gc-analysis.jfr
```

Mở recording bằng Java Mission Control và xem:

- GC pause events và duration.
- GC phase events nếu recording có.
- Concurrent phase duration.
- CPU load và execution samples của GC/application threads.
- Allocation rate và object allocation samples.
- Safepoint events nếu được ghi.

Event và trường dữ liệu có thể khác theo JDK/settings. JFR giúp liên kết hoạt động GC với CPU và workload, còn GC log là nguồn trực tiếp hữu ích để đọc chuỗi phase và pause.

### 11.3. OS CPU và container quota

Concurrent GC có thể dùng CPU đáng kể. Trên Linux, đối chiếu process/thread CPU với container CPU quota và throttling. Trên Kubernetes/container, một JVM có nhiều CPU core nhìn thấy nhưng bị quota giới hạn có thể không nhận được lượng CPU mà số processor gợi ý.

Khi GC concurrent không theo kịp allocation, đừng chỉ tăng số GC worker. Kiểm tra CPU quota, CPU throttling, application CPU demand và memory bandwidth trước.

## 12. So sánh trade-off theo mục tiêu vận hành

| Tiêu chí | Serial STW | Parallel STW | Concurrent collector/phase |
|---|---|---|---|
| Application pause | Có trong pha collection | Có trong pha collection | Vẫn có ở một số pha, nhưng concurrent work chồng lấp với application |
| GC worker CPU | Ít worker | Nhiều worker trong pause | Dùng CPU trong khi application vẫn chạy |
| Throughput | Có thể thấp khi heap/collection lớn | Thường ưu tiên throughput | Có thể giảm do barrier và cạnh tranh CPU |
| Tail latency | Có thể tăng theo pause | Phụ thuộc thời gian pause | Thường hướng tới pause ngắn hơn, nhưng không bằng zero pause |
| Memory headroom | Phụ thuộc collector | Phụ thuộc collector | Có thể cần thêm headroom để GC hoàn tất trong khi ứng dụng tiếp tục cấp phát |
| Độ phức tạp runtime | Thường đơn giản hơn | Cần phối hợp worker | Cần barrier, concurrent phase và cơ chế giữ tính đúng đắn |

Không có chế độ tối ưu tuyệt đối. Chọn collector dựa trên:

- Heap size và live set.
- Allocation rate và object lifetime.
- CPU core thực tế được cấp, không chỉ CPU mà máy có.
- Mục tiêu throughput hoặc tail latency.
- Thời gian pause tối đa chấp nhận được.
- Memory headroom và giới hạn container.
- Phiên bản JDK, nền tảng và hỗ trợ collector.

## 13. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Parallel và concurrent là một | Parallel là nhiều GC worker cùng làm; concurrent là GC chồng lấp thời gian với application |
| Parallel GC không dừng application | Parallel GC throughput-oriented thường dùng các pha STW parallel |
| Concurrent GC không có pause | Concurrent collector vẫn có thể cần pause STW ngắn |
| STW nghĩa toàn bộ process/OS thread dừng | Chủ yếu application thread liên quan bị dừng; VM/GC worker vẫn có thể chạy |
| Concurrent luôn nhanh hơn | Nó có thể tăng CPU overhead, barrier cost và giảm throughput |
| Nhiều GC worker luôn làm pause ngắn hơn tuyến tính | Có bottleneck tuần tự, contention, memory bandwidth và CPU quota |
| G1 là concurrent nên mọi pha đều concurrent | G1 có concurrent marking nhưng evacuation pause vẫn STW |
| Thời gian concurrent cycle là pause time | Concurrent cycle có thể kéo dài trong khi application vẫn chạy |
| Pause ngắn nghĩa GC không gây overhead | GC vẫn có thể tiêu thụ CPU và memory bandwidth ngoài pause |
| Chỉ cần xem heap trước/sau GC | Cần xem phase, duration, allocation, CPU và safepoint timing |

## 14. Quy trình phân tích một chu kỳ GC

Khi latency tăng hoặc GC dùng CPU cao, thực hiện theo thứ tự:

1. **Xác định collector và JDK:** ghi lại phiên bản runtime, collector thực tế và các flags.
2. **Thu thập log đại diện:** bật GC/safepoint logging trong khoảng có workload tương ứng.
3. **Tách event:** đánh dấu từng pause STW, concurrent phase, Full GC và thời điểm resume.
4. **Đo pause:** tính tổng thời gian STW, số lần pause, max/p95 và phân bố theo loại event.
5. **Đo concurrent work:** xem cycle duration, CPU time, allocation rate và khả năng theo kịp heap growth.
6. **Xem phase breakdown:** xác định thời gian nằm ở root processing, marking, evacuation, cleanup hoặc relocation.
7. **Đối chiếu ứng dụng:** so sánh latency/throughput với GC timeline và request rate.
8. **Đối chiếu CPU/memory:** kiểm tra CPU quota, throttling, live set, heap headroom và native memory.
9. **Đưa ra giả thuyết cụ thể:** pause do copy object, concurrent cycle thiếu CPU, allocation burst hay safepoint synchronization?
10. **Thử một thay đổi có kiểm soát:** workload và cấu hình phải giữ tương đương; đo lại các chỉ số trước/sau.

Không đổi collector hoặc tăng heap chỉ dựa trên một pause bất thường. Xác định đúng pha và nguyên nhân trước khi thay cấu hình.

## 15. Tự kiểm tra sau bài học

1. Phân biệt parallel và concurrent trong một pha GC.
2. Vì sao Parallel GC có thể vừa parallel vừa stop-the-world?
3. STW dừng những thread nào? GC worker có thể chạy trong lúc đó không?
4. Vì sao concurrent marking cần phối hợp với mutator bằng barrier?
5. SATB giúp concurrent marking duy trì tính đúng đắn như thế nào?
6. G1 kết hợp STW và concurrent phase ra sao trong một chu kỳ?
7. Concurrent GC có thể giảm pause nhưng vẫn làm throughput giảm vì những nguyên nhân nào?
8. Phân biệt thời gian reaching safepoint với thời gian VM operation.
9. Vì sao thời gian concurrent cycle không thể được cộng thẳng vào tổng STW pause?
10. Khi GC log cho thấy concurrent phase dài, cần đối chiếu thêm CPU quota và allocation rate như thế nào?

## Ghi nhớ

Parallel mô tả nhiều GC worker cùng thực hiện công việc; concurrent mô tả GC chạy chồng lấp với application thread; stop-the-world mô tả pha mà application thread liên quan phải dừng. Ba khái niệm độc lập và một collector có thể kết hợp chúng ở các pha khác nhau. Parallel GC thường dùng nhiều worker trong pause STW; G1 có concurrent marking nhưng vẫn có evacuation pause; ZGC và Shenandoah hướng tới nhiều công việc concurrent nhưng vẫn có một số pha dừng ngắn. Concurrent không miễn phí: GC và application cạnh tranh CPU/memory bandwidth, còn barrier tạo thêm công việc cho mutator. Khi phân tích, tách pause event khỏi concurrent phase, phân biệt thời gian reaching safepoint với VM operation, rồi đối chiếu GC log, JFR, thread dump, allocation rate, live set và CPU quota trước khi tối ưu.
