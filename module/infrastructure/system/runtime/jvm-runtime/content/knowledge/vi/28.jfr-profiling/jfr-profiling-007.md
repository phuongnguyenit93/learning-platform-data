# Liên kết đợt trễ của ứng dụng với sự kiện runtime

Khi p95 hoặc p99 latency tăng, câu hỏi đầu tiên thường là liệu JVM có gây ra độ trễ đó hay không. Một đợt GC pause, safepoint, thread bị park, lock contention, CPU saturation hoặc I/O chậm đều có thể trùng với thời điểm request bị kéo dài. Java Flight Recorder (JFR) cung cấp timeline sự kiện runtime để kiểm tra những giả thuyết này; application metrics và distributed tracing cho biết request nào bị ảnh hưởng và mức độ ảnh hưởng.

Muốn liên kết hai nguồn dữ liệu, cần đặt chúng trên cùng trục thời gian, hiểu đúng semantics của từng event và kiểm tra sự chồng lấp giữa request với hoạt động runtime. Một GC event xảy ra gần thời điểm p99 tăng chưa đủ chứng minh GC là nguyên nhân. Cần xác định pause có bao phủ thời gian request bị chậm hay không, các request khác có cùng bị ảnh hưởng không, và mức trễ giải thích được bao nhiêu phần latency tăng thêm.

Bài học này trình bày quy trình liên kết application latency với GC, safepoint, CPU samples, thread park/lock, I/O, allocation và class/runtime events. Bạn sẽ học cách đồng bộ timestamp, sử dụng trace ID và custom JFR event, đọc timeline, phân biệt tương quan với quan hệ nhân quả, và viết kết luận có bằng chứng cùng giới hạn rõ ràng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt request latency, service latency, queue time, CPU time và runtime event duration.
2. Đồng bộ timestamp giữa application metrics, trace, log và JFR.
3. Xác định cửa sổ thời gian xảy ra latency spike.
4. Liên kết GC pause và safepoint với request bị ảnh hưởng.
5. Dùng CPU samples để điều tra code path tiêu thụ CPU.
6. Dùng thread park, monitor contention và I/O events để tìm thời gian chờ.
7. Hiểu giới hạn của sampling, threshold và event coverage.
8. Thiết kế custom JFR event có operation context/correlation ID phù hợp.
9. Kết hợp JFR với histogram, trace, log và OS/container metrics.
10. Phân biệt tương quan thời gian với bằng chứng nhân quả.
11. Xây dựng timeline và báo cáo chẩn đoán có thể kiểm chứng.
12. Tránh kết luận sai từ một event gần thời điểm request chậm.

## 1. Hiểu đúng các đại lượng thời gian

### 1.1. Request latency

Request latency là thời gian từ điểm bắt đầu tới điểm kết thúc của một request theo định nghĩa của hệ thống đo. Ví dụ, gateway đo từ lúc nhận request tới lúc gửi response; application đo từ lúc handler bắt đầu tới lúc handler hoàn tất.

Hai điểm đo khác nhau có thể tạo ra latency khác nhau. Trước khi phân tích, phải xác định chính xác boundary và tầng đang phát metric.

### 1.2. Queue time, service time và downstream time

Một request có thể trải qua nhiều giai đoạn:

- Chờ vào worker/thread pool.
- Chạy code ứng dụng.
- Chờ lock hoặc semaphore.
- Chờ database, HTTP service, filesystem hoặc network.
- Chờ GC pause/safepoint làm thread không tiến triển.
- Serialize và gửi response.

Tổng latency là thời gian wall-clock của cả chuỗi. CPU time chỉ là phần thời gian thread thực sự được CPU thực thi. Một request có CPU time thấp nhưng latency cao thường dành nhiều thời gian chờ, bị scheduling delay hoặc bị pause.

### 1.3. Wall-clock duration và CPU duration

| Đại lượng | Ý nghĩa | Nguồn thường dùng |
|---|---|---|
| Request wall-clock latency | Thời gian từ request start tới end | Metrics, trace/span |
| Thread CPU time | Thời gian CPU thực thi trên thread | JFR/OS/profiler |
| Runtime event duration | Thời gian event được định nghĩa kéo dài | JFR duration event |
| GC pause duration | Khoảng application bị dừng trong pause | GC log/JFR |
| Queue wait | Thời gian chờ trước khi được xử lý | Application metrics/trace |
| Downstream duration | Thời gian gọi dependency | Trace/span, client metrics |

Không cộng mọi duration event trong JFR để suy ra request latency. Các event có thể chồng lấp, xảy ra trên nhiều thread hoặc nằm ngoài critical path của request.

### 1.4. Latency spike có thể ảnh hưởng nhiều request

Một STW pause thường ảnh hưởng đồng thời nhiều application thread. Nếu nhiều request đang chạy trong khoảng pause, chúng có thể cùng bị kéo dài.

Ngược lại, một request chậm do chờ một connection hoặc lock có thể chỉ ảnh hưởng một nhóm request. Phạm vi ảnh hưởng là một tín hiệu quan trọng để phân biệt nguyên nhân toàn JVM với nguyên nhân cục bộ.

## 2. Chuẩn bị nguồn dữ liệu

### 2.1. Application metrics

Tối thiểu nên có:

- Request count.
- Error count/rate.
- Latency histogram theo endpoint hoặc operation.
- p50/p95/p99 theo cửa sổ thời gian.
- Concurrency/in-flight requests.
- Queue depth và queue wait nếu có.
- Downstream latency nếu ứng dụng gọi dependency.

Histogram có ích hơn chỉ ghi một gauge p99 tại mỗi lần scrape, vì histogram cho phép tính quantile theo cửa sổ phù hợp. Phải ghi rõ bucket, đơn vị và label.

### 2.2. Distributed tracing

Trace/span cung cấp thời điểm và duration của từng request hoặc operation. Khi có trace ID, có thể tìm request chậm và xem span nào chiếm phần lớn thời gian.

Trace giúp liên kết một request với downstream call, database query hoặc queue wait. JFR giúp bổ sung trạng thái runtime của JVM trong cùng khoảng thời gian.

Không phải JFR event mặc định nào cũng chứa trace ID. Nếu cần liên kết trực tiếp, phải có instrumentation hoặc custom event mang correlation context phù hợp.

### 2.3. JFR recording

Recording nên chứa các event cần thiết cho giả thuyết:

- GC và GC phase/pause.
- Safepoint nếu runtime/settings cung cấp.
- Execution samples và CPU load.
- Thread park và monitor contention.
- Socket/file I/O duration.
- Allocation sample.
- Class loading hoặc compilation khi liên quan.

Event names và settings phụ thuộc JDK/vendor. Xác nhận event thực sự tồn tại và được bật trong recording bằng JMC, JFR metadata hoặc công cụ JDK tương ứng.

### 2.4. GC log

GC log bổ sung timeline collection, pause, heap occupancy và phase. Nó hữu ích để xác nhận JFR event, đặc biệt khi cần chi tiết GC hoặc safepoint mà recording không bật.

Trên JDK 9 trở lên, có thể bật unified logging khi khởi chạy:

~~~bash
-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Cấu hình logging cần có rotation và retention phù hợp. Không thay đổi startup flags giữa incident nếu chưa đánh giá tác động và quy trình triển khai.

### 2.5. OS và container metrics

Thu thập CPU usage, throttling, run queue, RSS/working set, cgroup memory, disk/network và process thread count. JFR không mô tả toàn bộ tình trạng host/container.

Nếu CPU quota bị throttling, cả application thread lẫn concurrent GC worker có thể bị chậm dù JFR không cho thấy một pause GC dài.

## 3. Đồng bộ thời gian giữa JFR và application data

### 3.1. Dùng cùng clock domain

Để liên kết request với JFR event, timestamp cần cùng trục thời gian. Ghi rõ:

- Timezone của application log.
- Clock/time source của JFR viewer/export.
- Timestamp bắt đầu/kết thúc recording.
- Thời gian trên host/container.
- Clock skew giữa các host nếu trace đi qua nhiều service.

JFR thường hiển thị timestamp theo thời gian tuyệt đối hoặc relative timeline tùy công cụ. Khi export, giữ timestamp gốc và metadata recording để không nhầm mốc.

### 3.2. Wall clock và monotonic clock

Trong ứng dụng Java, `System.nanoTime()` phù hợp để đo elapsed duration trong cùng JVM vì nó không phụ thuộc đồng hồ lịch bị chỉnh. `Instant.now()` hoặc clock wall-time phù hợp để ghi mốc thời gian có thể đối chiếu với log/JFR.

Không so sánh trực tiếp một giá trị nanoTime với timestamp epoch. Nếu cần, ghi cả wall-clock start và elapsed duration, hoặc ánh xạ elapsed time về mốc wall-clock trong cùng operation.

Ví dụ:

~~~java
Instant startedAt = Instant.now();
long startNanos = System.nanoTime();

try {
    handleRequest();
} finally {
    long elapsedNanos = System.nanoTime() - startNanos;
    Instant endedAt = startedAt.plusNanos(elapsedNanos);

    recordLatency(startedAt, endedAt, elapsedNanos);
}
~~~

Đây là ví dụ khái niệm; nếu operation kéo dài và hệ thống clock có bước nhảy, wall-clock mapping vẫn có sai số. Dùng monotonic duration để tính latency, wall-clock chỉ để tương quan gần đúng.

### 3.3. Clock skew giữa các host

Trace có thể đi qua gateway, service A, service B và database trên các host khác nhau. Đồng hồ các máy có thể lệch nhau dù đã dùng NTP.

Khi phân tích trace xuyên host:

- Ưu tiên trace system có cơ chế xử lý clock skew.
- Dùng span duration tại từng service thay vì chỉ trừ hai wall-clock timestamp từ hai host.
- So sánh JFR với event của JVM trên cùng host/process.
- Ghi nhận sai số đồng bộ thời gian.
- Tránh kết luận event xảy ra trước/sau vài millisecond nếu clock uncertainty lớn hơn khoảng cách đó.

### 3.4. Xác định cửa sổ incident

Từ metrics hoặc alert, xác định:

- Thời điểm bắt đầu spike.
- Thời điểm kết thúc.
- Endpoint/operation bị ảnh hưởng.
- p50/p95/p99 trước và trong spike.
- Error rate và throughput.
- Tỷ lệ request đang in-flight.

Mở rộng cửa sổ quan sát một khoảng trước và sau spike để thấy trạng thái nền, nguyên nhân khởi phát và recovery.

### 3.5. Tương quan không yêu cầu timestamp giống tuyệt đối

Một pause có thể bắt đầu trước request start và kết thúc trước request end; request vẫn bị ảnh hưởng nếu pause nằm trong critical interval. Hãy xét khoảng chồng lấp thay vì chỉ so sánh timestamp start.

Với request interval \([R_s,R_e]\) và event interval \([E_s,E_e]\), thời gian overlap có thể ước lượng:

\[
\text{overlap} =
\max(0,\min(R_e,E_e)-\max(R_s,E_s))
\]

Công thức chỉ hữu ích khi cả hai interval cùng clock domain và semantics duration tương thích.

## 4. Đọc JFR timeline

### 4.1. Mở recording và kiểm tra metadata

Dùng JMC hoặc công cụ `jfr`:

~~~bash
jfr summary recording.jfr
~~~

Kiểm tra:

- Recording start/end.
- Event types và số event.
- Thời lượng recording.
- Event có mặt trong khoảng spike không?
- Có warning/data loss không?
- Settings/threshold có đủ để quan sát loại event cần thiết không?

Một recording có file hợp lệ vẫn có thể thiếu event quan trọng nếu settings không bật hoặc threshold lọc chúng.

### 4.2. Xem event theo timeline

Trong JMC, chọn khoảng thời gian trùng latency spike. Lọc theo event type, thread và duration. Đặt GC pause, safepoint, thread park, lock contention và I/O cạnh nhau trên timeline.

Đừng chỉ nhìn event list đã sort theo duration. Vị trí thời gian và thread liên quan thường quan trọng hơn event dài nhất toàn recording.

### 4.3. Dùng jfr print để trích event

Ví dụ:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.ThreadPark recording.jfr
~~~

Tên event và cú pháp lọc phụ thuộc phiên bản JDK. Xác minh event metadata và công cụ `jfr` trước khi dùng trong script.

Khi export, giữ timestamp, duration, thread, stack trace và các field cần thiết. Nếu chỉ trích message hoặc count, có thể mất thông tin cần cho correlation.

### 4.4. Phân đoạn timeline

Chia timeline thành các giai đoạn:

1. Baseline trước spike.
2. Spike bắt đầu.
3. Khoảng request bị ảnh hưởng.
4. Spike đạt đỉnh.
5. Recovery.
6. Baseline sau spike.

So sánh các giai đoạn giúp phân biệt một event đơn lẻ với thay đổi kéo dài như CPU saturation, allocation burst hoặc queue backlog.

## 5. Liên kết latency với GC pause và safepoint

### 5.1. GC pause có thể kéo dài request

Trong STW pause, application thread không tiến triển Java code. Request đang chạy có thể bị dừng giữa chừng và tiếp tục sau pause.

Ví dụ:

- Request bắt đầu lúc 10:00:00.100.
- GC pause diễn ra từ 10:00:00.300 tới 10:00:00.550.
- Request hoàn tất lúc 10:00:00.800.

Request interval chồng lấp pause 250 ms. Nếu không có pause, latency có thể thấp hơn gần khoảng đó, nhưng không thể mặc định toàn bộ 250 ms là phần tăng thêm nếu request còn chờ I/O hoặc bị scheduling delay.

### 5.2. Event GC cần kiểm tra

Một số JFR event thường gặp trên HotSpot gồm:

- `jdk.GarbageCollection`.
- `jdk.GCPhasePause`.
- Event phase/heap summary liên quan collector.

Tên và trường dữ liệu có thể thay đổi theo JDK/collector. GC log là nguồn bổ sung để xác nhận loại collection, pause duration và heap before/after.

### 5.3. So sánh pause với request latency

Kiểm tra:

- Pause có trùng với thời điểm p99 tăng không?
- Request nào đang in-flight trong pause?
- Bao nhiêu request bị overlap?
- Độ dài overlap có giải thích được phần latency tăng thêm không?
- Endpoint không bị ảnh hưởng có cùng pattern không?
- Có pause lặp lại hay chỉ một event đơn lẻ?

Nếu nhiều endpoint cùng tăng latency trong một khoảng pause, giả thuyết STW mạnh hơn. Tuy nhiên, downstream service hoặc host pause cũng có thể tạo pattern tương tự.

### 5.4. Phân biệt time-to-safepoint và time-at-safepoint

Một safepoint operation có thể có hai phần quan trọng:

- Time-to-safepoint (TTSP): thời gian từ lúc VM yêu cầu tới khi các thread cần thiết đạt trạng thái an toàn.
- Time-at-safepoint: thời gian VM operation thực hiện khi các thread đã dừng.

Nếu tổng pause lớn chủ yếu do TTSP, bản thân GC work có thể không phải phần chiếm thời gian lớn. CPU scheduling, thread đang ở native/critical path hoặc thời gian tới poll có thể góp phần.

Một số JDK có JFR safepoint event để quan sát chi tiết; nếu không, dùng unified safepoint log. Không giả định mọi recording có cùng event breakdown.

### 5.5. GC không phải nguyên nhân duy nhất của safepoint

VM operation khác cũng có thể yêu cầu safepoint. Nếu pause trùng một VM operation không phải GC, phải xác định operation đó trước khi thay collector hoặc tuning heap.

### 5.6. Ví dụ diễn giải

Metrics cho thấy p99 tăng từ 90 ms lên 340 ms trong 2 giây. JFR/GC log ghi nhận một pause 220 ms nằm trong cửa sổ đó; nhiều request đang in-flight cùng thời điểm.

Kết luận hợp lý: pause có overlap và có độ lớn đủ để giải thích một phần đáng kể latency spike. Tiếp tục kiểm tra GC cause, heap pressure, allocation rate và TTSP để tìm lý do pause.

Kết luận quá mức: "GC giải thích chính xác toàn bộ 250 ms tăng thêm" nếu chưa đo request-level overlap, queueing và downstream duration.

## 6. Liên kết latency với CPU saturation

### 6.1. Execution samples

`jdk.ExecutionSample` lấy mẫu stack của thread đang thực thi. Nếu một code path xuất hiện với tỷ lệ mẫu cao trong khoảng spike, đó là dấu hiệu nó chiếm nhiều CPU trong tập mẫu.

Sample count không phải invocation count và không trực tiếp đo wall-clock latency. Một request có thể chậm do CPU contention dù stack riêng của nó không chiếm nhiều mẫu.

### 6.2. CPU load và thread CPU

Nếu runtime/settings cung cấp, xem các event như:

- `jdk.CPULoad`.
- `jdk.ThreadCPULoad`.
- `jdk.ExecutionSample`.

Event names, sampling period và field có thể khác giữa JDK. Đối chiếu với OS/container CPU và throttling metrics.

### 6.3. Pattern CPU-bound

Dấu hiệu thường gặp:

- CPU process/container cao hoặc bị throttling.
- Execution samples tập trung ở một số stack.
- Nhiều request cùng chậm dù không có pause dài.
- Thread đang runnable nhưng thiếu CPU scheduling.
- Concurrent GC worker và application worker cạnh tranh CPU.

Nếu CPU quota đã cạn, một concurrent collector có thể làm ứng dụng chậm dù pause rất ngắn. Cần phân tích cả GC CPU và application CPU.

### 6.4. Phân biệt CPU-bound với blocked

Thread bị block hoặc park có thể có CPU time thấp. Nếu latency cao nhưng execution samples không cho thấy code path nặng, xem thread state, lock, I/O và queue wait.

Không kết luận ứng dụng không có vấn đề CPU chỉ vì một thread dump cho thấy WAITING; nhiều thread khác có thể đang tiêu thụ CPU.

## 7. Liên kết latency với lock contention và thread park

### 7.1. Monitor contention

JFR có thể cung cấp event về Java monitor contention, thường được biểu diễn bằng event như `jdk.JavaMonitorEnter` tùy runtime.

Event duration có thể phản ánh thời gian chờ monitor vượt threshold. Kiểm tra:

- Thread chờ.
- Monitor/class liên quan.
- Stack trace tại điểm chờ.
- Duration.
- Thread đang giữ lock nếu có dữ liệu tương ứng.
- Số request bị ảnh hưởng.

### 7.2. Thread park

Event như `jdk.ThreadPark` có thể cho biết thread park do lock, synchronizer, queue hoặc cơ chế concurrency khác.

Park không nhất thiết là lỗi. Thread pool worker có thể park bình thường khi không có việc. Chỉ xem là bất thường khi duration, số lượng thread và request impact phù hợp với incident.

### 7.3. Một lock có thể tạo tail latency

Nếu nhiều request cần cùng lock, một thread giữ lock lâu có thể làm các request khác xếp hàng. JFR có thể cho thấy contention duration và stack của thread chờ; trace giúp biết operation nào bị kéo dài.

Để tìm thread giữ lock, cần kết hợp event, thread dump và stack của thread đang chạy trong critical section. Không phải mọi JFR event đều cung cấp đầy đủ owner context.

### 7.4. Thread pool starvation

Dấu hiệu:

- Queue depth tăng.
- Request chờ worker lâu.
- Worker thread bị block ở downstream hoặc lock.
- CPU có thể thấp dù latency cao.
- Thread dump cho thấy nhiều worker cùng WAITING/BLOCKED.

JFR thread events và trace queue-wait span giúp phân biệt worker starvation với GC pause.

### 7.5. Duration threshold

Monitor contention/park event có thể bị threshold lọc. Nếu chỉ event dài hơn 20 ms được ghi, số event không phải tổng số lần lock/park. Kiểm tra JFC settings trước khi diễn giải count.

## 8. Liên kết latency với I/O và dependency

### 8.1. Socket read/write

Một số JDK có event như `jdk.SocketRead` và `jdk.SocketWrite`. Chúng có thể ghi duration, byte count, peer/endpoint field và stack theo cấu hình.

Một socket read kéo dài không tự chứng minh remote service chậm. Nguyên nhân có thể là:

- Remote peer chưa gửi dữ liệu.
- Network delay hoặc packet loss.
- Socket timeout.
- Server đang xử lý chậm.
- Client thread bị scheduling delay.
- Dữ liệu đến theo từng phần.

Đối chiếu với downstream trace/span và network metrics.

### 8.2. File I/O

Event như `jdk.FileRead` hoặc `jdk.FileWrite` (nếu runtime cung cấp) giúp phát hiện thao tác filesystem chậm. Xem duration, path/descriptor metadata được ghi và thread/stack liên quan.

Đừng log hoặc chia sẻ path có thông tin nhạy cảm nếu không cần thiết.

### 8.3. Database call

JFR không tự hiểu mọi JDBC query như một operation nghiệp vụ. Có thể thấy socket I/O, thread park hoặc CPU trong driver, nhưng để đo query duration và SQL semantics cần JDBC instrumentation, tracing hoặc application metrics.

Một request chậm do database có thể hiển thị trong JFR như socket read hoặc park; cần trace để xác nhận downstream span.

### 8.4. So sánh span với runtime event

Ví dụ:

| Quan sát | Diễn giải cần kiểm tra |
|---|---|
| Span DB 700 ms, JFR socket read 680 ms trên cùng request thread | Có bằng chứng I/O chờ chiếm phần lớn DB span |
| Span DB 700 ms, không có socket event | Event có thể không enabled/threshold; driver có thể dùng đường khác |
| Socket read 20 ms, span DB 700 ms | Phần lớn thời gian có thể nằm ở queue, driver, server hoặc nhiều lần call |
| Nhiều request chậm cùng một downstream | Kiểm tra dependency và network trước khi tuning GC |

## 9. Allocation và runtime activity

### 9.1. Allocation burst

Allocation rate tăng có thể dẫn tới GC frequency tăng và heap pressure. JFR allocation sample giúp tìm class/stack đóng góp nhiều allocation.

Nếu allocation burst xuất hiện trước GC pause và p99 spike, có thể có chuỗi sự kiện:

1. Request burst tạo nhiều object.
2. Heap occupancy tăng nhanh.
3. GC cycle/pause xuất hiện.
4. Request đang chạy bị ảnh hưởng.

Đây là giả thuyết cần xác nhận bằng GC log, allocation sample và heap metrics.

### 9.2. Allocation sample không phải object count

Event như `jdk.ObjectAllocationSample` là statistical sample. Weight có thể dùng để ước lượng allocation bytes theo semantics của event. Không dùng số sample như số object hoặc số invocation chính xác.

### 9.3. Class loading và compilation

Class loading, JIT compilation hoặc deoptimization có thể liên quan startup, warm-up hoặc thay đổi hiệu năng sau deploy. Nếu latency spike xảy ra ngay sau rollout, kiểm tra event class loading/compilation nếu JDK/settings hỗ trợ.

Không kết luận compilation gây spike chỉ vì có event trong cùng phút. Kiểm tra thread, duration, CPU, code path và thời điểm request.

### 9.4. Safepoint và runtime housekeeping

Một số hoạt động JVM khác có thể tạo pause hoặc CPU work. Dùng event/log cụ thể của runtime và xác định VM operation thay vì quy tất cả spike cho GC.

## 10. Liên kết request cụ thể với JFR

### 10.1. Trace ID là khóa nối hữu ích

JFR event mặc định thường không mang trace ID của request. Thread ID/name có thể giúp trong một số trường hợp, nhưng thread pool tái sử dụng thread cho nhiều request; virtual thread cũng làm quan hệ giữa request và carrier phức tạp hơn.

Nếu cần liên kết chính xác, đưa correlation ID an toàn vào custom event hoặc dùng tracing instrumentation tương ứng.

### 10.2. Custom JFR event cho operation duration

Ví dụ custom event:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.RequestOperation")
@Label("Request operation")
@Category({"Application", "Request"})
public final class RequestOperationEvent extends Event {
    @Label("Operation")
    public String operation;

    @Label("Trace")
    public String traceId;

    @Label("Outcome")
    public String outcome;
}
~~~

### 10.3. Ghi event quanh operation

~~~java
void handle(String traceId, Request request) {
    RequestOperationEvent event = new RequestOperationEvent();
    boolean enabled = event.isEnabled();

    if (enabled) {
        event.operation = "checkout";
        event.traceId = traceId;
        event.begin();
    }

    try {
        process(request);
        if (enabled) {
            event.outcome = "success";
        }
    } catch (RuntimeException failure) {
        if (enabled) {
            event.outcome = "error";
        }
        throw failure;
    } finally {
        if (enabled) {
            event.end();
            if (event.shouldCommit()) {
                event.commit();
            }
        }
    }
}
~~~

Event duration cho biết thời gian operation wrapper chạy trong ứng dụng. Nó không tự chia thời gian thành CPU, queue, lock và downstream; cần các event khác hoặc child spans để giải thích.

### 10.4. Giới hạn correlation ID

Trace ID có thể là high-cardinality field và có thể chứa thông tin liên kết tới dữ liệu nhạy cảm. Trước khi ghi:

- Xác nhận policy dữ liệu.
- Tránh ghi token hoặc user payload.
- Cân nhắc chỉ ghi một phần sample request.
- Giới hạn event volume.
- Không ghi ID nếu không cần truy vấn ngược.
- Bảo vệ file JFR như dữ liệu vận hành nhạy cảm.

### 10.5. Virtual threads và thread identity

Trong ứng dụng dùng virtual threads, một request có thể chạy trên virtual thread và được mount/unmount khỏi carrier thread. Chỉ nối theo tên carrier thread có thể dẫn tới nhầm request.

Dùng trace ID, operation ID hoặc context instrumentation để nối request. Kiểm tra JFR event và JDK version có cung cấp virtual-thread identity/fields phù hợp hay không.

## 11. Quy trình correlation từng bước

### Bước 1 — Xác định spike bằng application metrics

Ghi endpoint, thời điểm, p95/p99, request count, error rate, concurrency và queue depth. Chọn một khoảng baseline trước spike và một khoảng spike.

### Bước 2 — Chọn request đại diện bằng trace

Tìm trace chậm nhất hoặc một nhóm trace có latency bất thường. Xác định span chiếm phần lớn thời gian: application, queue, lock, database, HTTP downstream hay serialization.

### Bước 3 — Kiểm tra coverage của JFR

Xác nhận recording bao phủ toàn bộ khoảng spike, event cần thiết được enable và threshold không loại bỏ phần quan trọng. Ghi JDK/vendor/version và recording settings.

### Bước 4 — Đưa mọi nguồn về cùng timeline

Dùng timestamp JFR và wall-clock logs cùng timezone; dùng duration monotonic trong ứng dụng. Kiểm tra clock skew giữa host. Đánh dấu request start/end và runtime event start/end.

### Bước 5 — Kiểm tra event toàn JVM

Xem GC pause, safepoint, CPU load, compilation và các event toàn process. Xác định có sự kiện ảnh hưởng nhiều thread cùng lúc không.

### Bước 6 — Kiểm tra event theo thread/operation

Lọc thread park, monitor contention, socket/file I/O và custom operation event. Nối với trace ID nếu có; nếu không, dùng thread/stack/time overlap một cách thận trọng.

### Bước 7 — Đo overlap và mức giải thích

Ước lượng thời gian event chồng lấp với request. So sánh với phần latency tăng thêm so với baseline. Không cộng các event chồng lấp hoặc các event trên thread không thuộc critical path.

### Bước 8 — Kiểm tra giả thuyết cạnh tranh

Ví dụ, nếu GC pause trùng spike nhưng CPU throttling cũng tăng, cần xác định yếu tố nào chiếm phần lớn. Nếu socket read kéo dài, kiểm tra downstream trace và network.

### Bước 9 — Kiểm tra tính lặp lại

Một nguyên nhân có sức thuyết phục hơn khi pattern lặp lại ở nhiều spike, nhiều request bị ảnh hưởng và các khoảng không spike không có cùng event.

### Bước 10 — Ghi kết luận và giới hạn

Nêu event, timestamp, duration, request/trace liên quan, metric trước/sau, settings và khoảng sai số. Phân biệt bằng chứng trực tiếp, giả thuyết và dữ liệu chưa có.

## 12. Ví dụ phân tích tình huống

### 12.1. Spike trùng GC pause

Quan sát:

- p99 tăng từ 100 ms lên 420 ms trong cửa sổ 3 giây.
- GC log có một pause 280 ms.
- Nhiều request in-flight overlap pause.
- Heap occupancy cao trước collection.
- Sau pause, request latency trở lại gần baseline.

Diễn giải:

- Có bằng chứng mạnh pause đóng góp đáng kể vào spike.
- Cần kiểm tra collection cause, allocation rate, live set, heap headroom và TTSP.
- Nếu TTSP lớn, tối ưu GC work một mình có thể chưa đủ.

### 12.2. Spike do lock contention

Quan sát:

- Không có GC pause dài.
- Một nhóm request cùng endpoint có p99 cao.
- JFR có monitor contention duration lớn.
- Thread dump cho thấy nhiều worker chờ cùng monitor.
- Stack của thread đang giữ lock nằm trong đoạn cập nhật cache.

Diễn giải:

- Lock serialization là giả thuyết mạnh.
- Xác minh lock owner và critical section duration.
- Cân nhắc giảm phạm vi lock hoặc thay đổi concurrency design.
- Không đổi collector khi không có bằng chứng GC liên quan.

### 12.3. Spike do downstream I/O

Quan sát:

- Trace cho thấy downstream span chiếm 85% request latency.
- JFR có socket read duration dài trên thread/operation tương ứng.
- CPU process không bão hòa.
- Nhiều request cùng downstream bị ảnh hưởng.

Diễn giải:

- I/O/dependency là hướng điều tra chính.
- Kiểm tra remote service, network, timeout, retry và connection pool.
- Không quy lỗi cho JVM chỉ vì socket event nằm trong recording.

### 12.4. Spike do CPU saturation

Quan sát:

- CPU container ở gần quota và throttling tăng.
- Không có GC pause dài.
- Execution samples tập trung ở một số code path.
- Nhiều request tăng latency, queue depth tăng.
- Thread runnable nhưng thiếu CPU.

Diễn giải:

- CPU saturation hoặc code path CPU-intensive có thể là nguyên nhân.
- Xác định stack tiêu thụ CPU, concurrency và quota.
- So sánh application CPU với GC concurrent CPU.
- Sampling chỉ cho ước lượng phân bố CPU, không cho invocation count.

### 12.5. Spike không có event runtime tương ứng

Nếu application p99 tăng nhưng JFR không có GC, lock, I/O hoặc CPU event rõ ràng:

- Kiểm tra recording có bao phủ spike không.
- Kiểm tra event settings và threshold.
- Kiểm tra clock alignment.
- Xem queueing ở gateway/load balancer.
- Kiểm tra network, DNS, TLS, remote service và host scheduling.
- Xem liệu latency được đo ở tầng khác với process JVM hay không.

Không có event không đồng nghĩa không có nguyên nhân; có thể telemetry chưa thu thập đúng loại dữ liệu.

## 13. Tương quan không đồng nghĩa nhân quả

### 13.1. Gần nhau về thời gian chưa đủ

Một GC event xảy ra cùng phút với latency spike có thể chỉ là trùng hợp. Nếu pause không overlap request hoặc duration quá nhỏ để giải thích spike, cần tìm nguyên nhân khác.

### 13.2. Cần bằng chứng trên critical path

Một event chỉ có thể trực tiếp kéo dài request nếu nó nằm trên đường thực thi hoặc ảnh hưởng tài nguyên mà request cần. Ví dụ, I/O event trên một thread không liên quan không giải thích request đang chậm.

### 13.3. Hiệu ứng toàn cục và cục bộ

- STW pause có thể ảnh hưởng nhiều request đồng thời.
- Lock contention thường ảnh hưởng nhóm thread cùng tranh lock.
- Downstream latency thường ảnh hưởng request gọi dependency đó.
- CPU saturation có thể ảnh hưởng rộng trên process/container.
- Một allocation hotspot có thể gián tiếp tăng GC pressure sau đó.

Pattern phạm vi ảnh hưởng giúp đánh giá giả thuyết.

### 13.4. Kiểm tra đối chứng

So sánh:

- Request bị ảnh hưởng và không bị ảnh hưởng.
- Khoảng spike và baseline.
- Endpoint gọi dependency và endpoint không gọi.
- Các instance cùng service nhưng khác host.
- Các lần spike khác nhau.

Nếu event xuất hiện ở mọi khoảng thời gian nhưng latency chỉ tăng ở một khoảng, event đó có thể không phải nguyên nhân đủ.

### 13.5. Tránh cộng duration chồng lấp

Một request có thể đồng thời chờ downstream trong lúc một thread khác giữ lock; event durations có thể overlap. Cộng mọi duration sẽ đếm trùng thời gian.

Dùng critical path/span hierarchy hoặc timeline theo thread để xác định phần thời gian thực sự nối tiếp trong request.

## 14. Giới hạn dữ liệu và chất lượng recording

### 14.1. Sampling

Execution sample và allocation sample là dữ liệu thống kê. Số sample không phải số lần method được gọi hoặc số object tạo. Một recording ngắn có thể bỏ lỡ burst.

### 14.2. Threshold

Duration event có thể chỉ được ghi khi duration vượt threshold. Nếu threshold 10 ms, thao tác 2 ms không xuất hiện. Đếm event không phải tổng số thao tác.

### 14.3. Event disabled

Nếu event không enabled trong settings, JFR không thể cung cấp event đó cho khoảng recording. Không suy ra rằng hoạt động không xảy ra.

### 14.4. Data loss và buffer pressure

Kiểm tra warning/data loss, recording gaps, file integrity và event rate. Nếu có loss, kết luận count và timeline có thể không đầy đủ.

### 14.5. Recording start/end

Nếu recording bắt đầu sau spike hoặc dừng trước recovery, không thể phân tích toàn bộ incident. Ghi lại start/end và duration thực tế.

### 14.6. Overhead

Settings quá chi tiết có thể tạo thêm CPU/disk overhead, làm thay đổi chính hệ thống đang đo. Hãy ghi rõ cấu hình recording và đánh giá overhead trước/sau.

## 15. Tối ưu instrumentation và observability

### 15.1. Dùng histogram cho phân bố latency

Metrics histogram hỗ trợ p95/p99 theo cửa sổ và có thể giữ được xu hướng toàn service. Chọn bucket phù hợp với SLA, tránh quá ít bucket khiến tail bị lượng tử hóa thô.

### 15.2. Dùng trace cho request cụ thể

Trace/span cung cấp critical path của một request. Giữ trace sampling policy đủ để có mẫu của request chậm; tail-based sampling có thể hữu ích nếu hạ tầng hỗ trợ.

### 15.3. Dùng JFR cho runtime context

JFR bổ sung event JVM và stack/runtime context. Không dùng nó thay thế metrics hoặc trace. Dùng event cụ thể theo giả thuyết để giảm overhead và dễ phân tích.

### 15.4. Custom event ở boundary ổn định

Đặt custom event ở operation boundary có ý nghĩa: xử lý request, transaction, batch job hoặc downstream call. Định nghĩa rõ begin/end, outcome, duration và correlation key.

Không phát nhiều event cho mọi helper method nếu không có mục tiêu. Event volume và high-cardinality fields có thể làm recording lớn.

### 15.5. Giữ context đủ nhưng tối thiểu

Field hữu ích:

- Operation name/route template.
- Outcome/status class.
- Duration.
- Trace/correlation ID đã được policy cho phép.
- Instance/region hoặc workload class.
- Một vài dimension có cardinality kiểm soát.

Tránh ghi request body, credentials, user data hoặc SQL nhạy cảm.

## 16. Mẫu báo cáo correlation

Một báo cáo tốt nên gồm:

| Mục | Nội dung |
|---|---|
| Incident window | Start/end và timezone |
| Application impact | Endpoint, p95/p99, request count, error rate |
| Trace evidence | Trace/span đại diện và critical path |
| JFR recording | JDK, settings, start/end, event coverage |
| Runtime event | Event type, timestamp, duration, thread/stack |
| Overlap | Khoảng event overlap request |
| System context | CPU, throttling, RSS, memory, network |
| Hypothesis | Nguyên nhân chính và giả thuyết cạnh tranh |
| Confidence | Mức độ bằng chứng và giới hạn |
| Next action | Thay đổi/đo lường cần thực hiện |

Ví dụ kết luận:

"Trong cửa sổ 10:02:14–10:02:17 UTC, p99 endpoint checkout tăng từ 110 ms lên 390 ms. JFR và GC log ghi nhận một STW pause 240 ms overlap với nhiều request in-flight. Trace của các request chậm cho thấy application span kéo dài trong cùng khoảng; downstream spans không tăng tương ứng. Bằng chứng cho thấy GC pause đóng góp đáng kể vào spike. Cần tiếp tục kiểm tra allocation burst và heap headroom để xác định nguyên nhân collection."

Báo cáo này mô tả bằng chứng và phần cần điều tra tiếp; nó không khẳng định pause giải thích toàn bộ latency nếu chưa đo overlap cho từng request.

## 17. Checklist điều tra latency spike bằng JFR

- [ ] Xác định endpoint/operation và latency metric đang tăng.
- [ ] Ghi rõ request boundary, timezone và cửa sổ incident.
- [ ] Có histogram/trace để biết request nào bị ảnh hưởng.
- [ ] Recording JFR bao phủ trước, trong và sau spike.
- [ ] Xác nhận JDK version, settings và event coverage.
- [ ] Kiểm tra GC pause và GC log.
- [ ] Kiểm tra safepoint/TTSP nếu có dấu hiệu pause.
- [ ] Kiểm tra CPU load, throttling và execution samples.
- [ ] Kiểm tra monitor contention và thread park.
- [ ] Kiểm tra socket/file I/O và downstream spans.
- [ ] Kiểm tra allocation samples nếu heap pressure tăng.
- [ ] Xác nhận event threshold, sampling period và data loss.
- [ ] Liên kết request bằng trace ID hoặc context an toàn khi có thể.
- [ ] Đo overlap thay vì chỉ so timestamp gần nhau.
- [ ] Không cộng các event durations chồng lấp.
- [ ] Kiểm tra giả thuyết cạnh tranh và nhóm request đối chứng.
- [ ] Ghi rõ bằng chứng, mức tin cậy và giới hạn kết luận.
- [ ] Bảo vệ JFR/trace/log theo policy dữ liệu.

## 18. Những nhầm lẫn cần tránh

1. **Cho rằng event gần thời điểm spike là nguyên nhân.** Cần overlap và bằng chứng trên critical path.
2. **Cho rằng GC pause giải thích toàn bộ request latency tăng.** Request có thể còn queue, I/O hoặc downstream wait.
3. **Cho rằng p99 tại một scrape timestamp đại diện một request cụ thể.** Quantile là thống kê của một tập mẫu trong cửa sổ.
4. **Cho rằng CPU time bằng wall-clock latency.** Request có thể dành phần lớn thời gian chờ.
5. **Cho rằng execution sample count là invocation count.** Sampling chỉ ước lượng phân bố hoạt động CPU.
6. **Cho rằng không có JFR event nghĩa là không có hoạt động.** Event có thể disabled, thresholded hoặc recording thiếu coverage.
7. **Cho rằng duration event count là tổng số thao tác.** Threshold/throttle có thể lọc event ngắn.
8. **Cho rằng ThreadPark luôn là bất thường.** Park có thể là trạng thái chờ bình thường.
9. **Cho rằng socket read lâu chứng minh remote service chậm.** Network, scheduling và client behavior cũng ảnh hưởng.
10. **Cho rằng mọi safepoint đều là GC.** VM operation khác cũng có thể dừng thread.
11. **Cho rằng time-at-safepoint và TTSP là một.** Hai phần cần phân biệt khi chẩn đoán pause.
12. **Cho rằng thread name đủ nối request với JFR.** Thread pool reuse và virtual threads làm liên kết này không ổn định.
13. **Cho rằng trace ID có thể ghi không giới hạn.** High cardinality và privacy cần được kiểm soát.
14. **Cho rằng cộng duration event sẽ ra request latency.** Event có thể chồng lấp hoặc nằm ngoài critical path.
15. **Cho rằng heap dump cần thiết cho mọi latency spike.** Chỉ dùng khi câu hỏi liên quan object retention.
16. **Cho rằng một recording ngắn đủ đại diện.** Có thể bỏ lỡ burst hoặc periodic workload.
17. **Cho rằng JFR overhead luôn không đáng kể.** Event volume/settings có thể ảnh hưởng hệ thống.
18. **Cho rằng clock của mọi host luôn đồng bộ tuyệt đối.** Clock skew có thể làm sai thứ tự event.
19. **Cho rằng JFR mặc định có trace ID của ứng dụng.** Cần instrumentation hoặc custom event để nối trực tiếp.
20. **Cho rằng tương quan một lần đủ để thay đổi cấu hình production.** Tìm pattern lặp lại và kiểm tra đối chứng.

## Kết luận

Liên kết latency spike với runtime event đòi hỏi ba nguồn dữ liệu bổ sung cho nhau: application metrics xác định thời điểm và mức độ spike, trace/span xác định request và critical path, JFR cung cấp timeline hoạt động bên trong JVM. GC pause, safepoint, CPU samples, lock contention, thread park, I/O và allocation đều có thể giải thích một phần độ trễ, nhưng mỗi event có semantics và giới hạn riêng.

Hãy đồng bộ thời gian, xác nhận recording coverage/settings, đặt request interval cạnh runtime event interval và đo phần overlap. Kiểm tra event có nằm trên critical path, phạm vi request bị ảnh hưởng có phù hợp và pattern có lặp lại hay không. Với request-level correlation, dùng trace ID hoặc custom JFR event được kiểm soát; với số liệu toàn service, dùng histogram và counter.

Một kết luận đáng tin cậy phải nêu event, timestamp, duration, request/span liên quan, metrics đối chứng và giới hạn của dữ liệu. Phân biệt rõ bằng chứng trực tiếp với giả thuyết giúp tránh tuning sai collector hoặc CPU khi nguyên nhân thực sự nằm ở lock, I/O, queueing hay hạ tầng bên ngoài JVM.
