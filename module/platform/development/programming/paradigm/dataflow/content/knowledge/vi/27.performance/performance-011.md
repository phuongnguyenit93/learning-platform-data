# Đo tải ổn định, tải tăng đột biến và khả năng phục hồi

> **Ý chính:** Một pipeline chỉ đạt throughput cao trong vài phút chưa chắc đã đủ năng lực production. Cần kiểm tra ít nhất ba trạng thái: tải ổn định trong thời gian đủ dài, burst vượt tốc độ xử lý trong một khoảng ngắn, và khả năng phục hồi khi tải giảm hoặc một dependency/worker gặp sự cố. Đo cả arrival rate, completion rate, latency, backlog, event age, resource và tính đúng đắn của dữ liệu. Khi burst kết thúc, hệ thống chỉ xả được backlog nếu capacity còn lại lớn hơn traffic mới tiếp tục đến; nếu không, queue sẽ không bao giờ trở về mức bình thường.

Bài học thuộc chương **Hiệu năng** của module **DATAFLOW_PROGRAMMING**. Nội dung đặt load testing vào mô hình dataflow: producer phát dữ liệu, graph xử lý theo dependency, queue và backpressure điều tiết tải, worker thực thi operator, sink hoàn tất kết quả. Trọng tâm là thiết kế workload có thể lặp lại, đo steady state và burst, tính backlog/recovery, kiểm tra autoscaling và failure recovery, đồng thời xác minh pipeline không mất hoặc nhân đôi dữ liệu khi quá tải.

## 1. Vì sao phải đo cả tải ổn định, burst và recovery?

Một hệ thống có thể xử lý tốt 5.000 event/s trong 30 giây nhưng không duy trì được mức đó trong 2 giờ. Nó cũng có thể phục vụ tải trung bình 2.000 event/s nhưng sụp khi producer tăng lên 8.000 event/s trong 20 giây.

Ba bài kiểm tra trả lời ba câu hỏi khác nhau:

| Kiểu tải | Câu hỏi chính | Dấu hiệu cần quan sát |
| --- | --- | --- |
| **Steady-state** | Hệ thống có duy trì SLO ở tải mục tiêu không? | Throughput, p95/p99, queue ổn định, resource |
| **Burst/spike** | Hệ thống phản ứng thế nào khi arrival rate tăng nhanh? | Backpressure, queue growth, reject/drop, autoscale |
| **Recovery** | Sau burst hoặc failure, hệ thống có trở lại trạng thái bình thường không? | Backlog drain, freshness, error rate, state và resource |

Ngoài ba nhóm này, soak test kéo dài giúp phát hiện memory leak, state growth, connection leak và suy giảm dần theo thời gian.

~~~mermaid
flowchart LR
    A["Warm-up"] --> B["Steady load"]
    B --> C["Burst / spike"]
    C --> D["Return to normal load"]
    D --> E["Backlog drain"]
    E --> F["Recovered steady state"]
~~~

Một test chỉ đo throughput trong lúc burst mà không đo giai đoạn sau burst sẽ bỏ lỡ vấn đề quan trọng: hệ thống có thể tiếp tục chạy nhưng backlog và event age không bao giờ giảm.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế profile tải steady-state, burst, step, soak và recovery.
2. Phân biệt open-loop và closed-loop load generation.
3. Đo arrival rate, completion rate, latency, queue depth và event age.
4. Ước lượng backlog phát sinh khi tải vượt capacity.
5. Tính thời gian drain backlog khi traffic bình thường vẫn tiếp tục.
6. Kiểm tra backpressure, admission control, autoscaling và bounded queue.
7. Thiết kế failure/recovery test cho worker, source, sink và dependency.
8. Xác minh completeness, duplicate, ordering và freshness sau recovery.

## 2. Định nghĩa SLO và tiêu chí thành công trước khi chạy

Không bắt đầu bằng câu hỏi “hệ thống chạy được bao nhiêu event mỗi giây?”. Trước tiên cần xác định kết quả mà người dùng hoặc downstream cần nhận.

Một bộ SLO có thể gồm:
- Throughput tối thiểu trong steady state.
- p50, p95 và p99 end-to-end latency.
- Freshness: tuổi tối đa chấp nhận được của event tại sink.
- Backlog tối đa và thời gian được phép tồn tại.
- Error/reject/drop rate.
- Thời gian phục hồi sau burst hoặc failure.
- Completeness và duplicate rate.
- Giới hạn CPU, memory, connection và chi phí.

Ví dụ tiêu chí minh họa:

| Chỉ số | Mục tiêu thử nghiệm |
| --- | --- |
| Sustained arrival rate | 4.000 event/s |
| Completion rate | Ít nhất 4.000 event/s sau warm-up |
| p99 latency | Dưới 500 ms |
| Error rate | Dưới 0,1% |
| Queue depth | Không tăng liên tục |
| Burst | 10.000 event/s trong 30 giây |
| Recovery | Backlog trở về baseline trong 2 phút |
| Data correctness | Không mất event đã được acknowledge; duplicate nằm trong contract |

Đây chỉ là ví dụ. SLO thật phải xuất phát từ nghiệp vụ, contract source/sink và khả năng chấp nhận độ trễ.

### 2.1. Định nghĩa chính xác điểm bắt đầu và kết thúc

Latency có thể được đo từ:
- Producer tạo event.
- Broker nhận event.
- Source connector đọc event.
- Worker bắt đầu xử lý.
- Sink commit kết quả.
- Downstream xác nhận có thể đọc kết quả.

Nếu mỗi môi trường dùng một mốc khác nhau, so sánh latency sẽ sai. Hãy ghi rõ timestamp source và sink, đồng bộ clock khi đo xuyên process, và phân biệt processing latency với end-to-end event age.

## 3. Thiết kế workload đại diện

Load test chỉ có giá trị nếu dữ liệu và hành vi giống workload thật ở những yếu tố ảnh hưởng đến tài nguyên.

Cần mô phỏng:
- Kích thước payload và phân phối payload.
- Tỷ lệ event type.
- Key cardinality và key skew.
- Tỷ lệ record hợp lệ/lỗi.
- Batch size.
- Window và late event distribution.
- Join match rate và fan-out.
- Tỷ lệ gọi external API/database.
- Retry, timeout và duplicate.
- Burst pattern theo giờ hoặc theo tenant.

Không dùng một chuỗi payload nhỏ, key phân phối đều và sink giả để kết luận pipeline production đủ capacity. Workload quá dễ có thể che hot key, serialization cost, state growth và sink bottleneck.

### 3.1. Dữ liệu test an toàn

Dùng dữ liệu tổng hợp hoặc dữ liệu đã được phê duyệt và giảm thiểu thông tin nhạy cảm. Giữ phân phối có ý nghĩa như kích thước record, số key, skew và timestamp mà không sao chép dữ liệu cá nhân vào môi trường test.

## 4. Các profile tải cần có

| Profile | Cách chạy | Mục đích |
| --- | --- | --- |
| Warm-up | Tăng tải từ thấp lên mức mục tiêu | Cho JIT, cache và autoscaling ổn định |
| Steady-state | Giữ arrival rate cố định | Đo capacity và SLO dài hạn |
| Step load | Tăng từng bậc rồi giữ | Tìm điểm bắt đầu saturation |
| Burst/spike | Tăng nhanh trong thời gian ngắn | Đo hấp thụ burst và backpressure |
| Soak | Giữ tải nhiều giờ | Phát hiện leak và suy giảm dài hạn |
| Recovery | Giảm tải hoặc khôi phục dependency | Đo backlog drain và thời gian phục hồi |
| Stress | Tăng tới khi vượt giới hạn | Xác định failure mode và capacity boundary |

Một kịch bản hoàn chỉnh thường kết hợp nhiều profile thay vì chỉ chạy một kiểu.

## 5. Steady-state test

Steady-state kiểm tra hệ thống có duy trì được mức tải mục tiêu trong thời gian đủ dài hay không.

Quy trình:
1. Khởi động pipeline và load generator.
2. Tăng tải theo ramp-up có kiểm soát.
3. Chờ warm-up, JIT compilation, cache và autoscaling ổn định.
4. Giữ arrival rate mục tiêu trong một khoảng đo đã định.
5. Ghi metric theo từng stage và end-to-end.
6. Kiểm tra queue/backlog có ổn định hay tăng dần.
7. Đối soát output và error.
8. Lặp lại để xác nhận kết quả có thể tái lập.

### 5.1. Thế nào là ổn định?

Không chỉ nhìn throughput gần như không đổi. Một steady state tốt thường có:
- Completion rate xấp xỉ arrival rate.
- Queue depth dao động quanh một mức bounded.
- Event age không tăng liên tục.
- p95/p99 không trôi dần lên.
- CPU, memory và GC không tăng vô hạn.
- State size và connection usage ổn định.
- Error/retry rate nằm trong SLO.

Nếu throughput đạt mục tiêu nhưng queue tăng đều, hệ thống đang tiêu thụ backlog chứ chưa chứng minh capacity bền vững.

## 6. Warm-up và JIT compilation

Java workload có thể thay đổi hiệu năng sau khi JVM khởi động:
- Class loading và initialization.
- JIT compilation.
- Profile-guided optimization.
- Cache warm-up.
- Connection pool initialization.
- DNS/TLS setup.
- Worker startup và autoscaling.

Không tính giai đoạn này vào steady-state measurement nếu mục tiêu là capacity ổn định. Tuy nhiên, cần đo riêng cold-start nếu production có job ngắn hoặc autoscaling thường xuyên.

Đặt warm-up đủ dài để metric ổn định. Đừng chọn một thời lượng cố định cho mọi hệ thống; xác minh qua CPU, compilation, latency, connection và worker count.

## 7. Open-loop và closed-loop load generation

Cách load generator phát request ảnh hưởng kết quả benchmark.

### 7.1. Open-loop

Open-loop phát event theo arrival rate đã định, không đợi request trước hoàn tất mới phát request tiếp.

Ưu điểm:
- Mô phỏng producer độc lập với tốc độ xử lý.
- Thể hiện overload và queue growth.
- Phù hợp đo spike và hệ thống event-driven.

Rủi ro:
- Khi hệ thống chậm, generator có thể tự tạo backlog.
- Cần theo dõi generator CPU, memory và send rate thực tế.
- Phải phân biệt event được schedule với event thật sự được gửi.

### 7.2. Closed-loop

Closed-loop chỉ gửi request tiếp theo sau khi request trước hoàn tất hoặc có một số request in-flight giới hạn.

Ưu điểm:
- Dễ kiểm soát concurrency.
- Phù hợp đo service capacity ở concurrency cố định.

Giới hạn:
- Khi hệ thống chậm, generator tự giảm arrival rate.
- Có thể che saturation và tail latency do hiện tượng coordinated omission.
- Không mô phỏng producer độc lập đang tiếp tục phát dữ liệu.

### 7.3. Chọn mô hình theo câu hỏi

- Dùng open-loop để kiểm tra pipeline có chịu được arrival rate độc lập hay không.
- Dùng closed-loop để kiểm tra response time ở concurrency xác định.
- Dùng cả hai khi cần hiểu capacity và hành vi overload.
- Ghi lại actual arrival rate, completion rate, concurrency và generator lag.

Không so sánh hai kết quả nếu mô hình load generation khác nhau mà không ghi rõ.

## 8. Coordinated omission và cách tránh kết quả đẹp giả

Trong closed-loop test, khi response chậm, generator cũng gửi ít request hơn. Những khoảng thời gian hệ thống bị chậm có thể không được phản ánh đầy đủ trong latency histogram.

Đây là coordinated omission: generator ngừng tạo tải trong lúc hệ thống chậm, khiến benchmark bỏ qua những request lẽ ra đã đến.

Để giảm sai lệch:
- Dùng open-loop khi cần giữ arrival schedule độc lập.
- Ghi scheduled time và actual send time.
- Đo latency từ thời điểm request dự kiến đến, nếu công cụ hỗ trợ.
- Ghi số request bị trễ hoặc không gửi kịp.
- Theo dõi load generator để bảo đảm nó không phải bottleneck.

Latency tính từ lúc request thực sự được gửi có thể bỏ qua thời gian request chờ trong chính generator.

## 9. Đo arrival rate, completion rate và backlog

Ba số liệu cần đặt cạnh nhau:

- **Arrival rate:** số event đến pipeline mỗi giây.
- **Completion rate:** số event hoàn tất tại sink mỗi giây.
- **Backlog:** số event đã đến nhưng chưa hoàn tất.

Trong một khoảng đo:
- Nếu arrival lớn hơn completion, backlog tăng.
- Nếu arrival gần bằng completion, backlog có thể ổn định.
- Nếu completion lớn hơn arrival, backlog có thể giảm.

~~~mermaid
flowchart TD
    A["Measure arrival rate"] --> B["Measure completion rate"]
    B --> C{"Arrival > completion?"}
    C -->|Yes| D["Backlog grows"]
    C -->|No| E{"Completion > arrival?"}
    E -->|Yes| F["Backlog drains"]
    E -->|No| G["Backlog approximately stable"]
~~~

Đo backlog ở nhiều boundary:
- Broker/source backlog.
- Queue giữa các operator.
- In-flight async task.
- State pending.
- Sink write queue.

Tổng backlog ở một điểm có thể che việc một stage khác đang nghẽn. Dùng cùng timestamp và cùng đơn vị khi so sánh.

## 10. Ước lượng backlog trong burst

Giả sử:
- Arrival rate trong burst là \(\lambda_b\) event/s.
- Processing capacity là \(\mu\) event/s.
- Burst kéo dài \(T_b\) giây.
- Ban đầu queue không có backlog.

Nếu \(\lambda_b > \mu\), backlog tăng gần đúng:

\[
B_{burst} = (\lambda_b - \mu) \times T_b
\]

Ví dụ:
- Arrival: 10.000 event/s.
- Capacity: 6.000 event/s.
- Burst: 30 giây.

\[
B_{burst} = (10.000 - 6.000) \times 30 = 120.000
\]

Hệ thống cần giữ thêm khoảng 120.000 event trong queue, broker hoặc buffer để hấp thụ burst, chưa tính overhead và biến động theo thời gian.

Nếu queue capacity chỉ 50.000, phần còn lại phải được backpressure, reject, drop hoặc lưu ở durable source theo contract.

### 10.1. Burst có hình dạng khác nhau

Một spike 10 giây và một burst 10 phút có cùng peak rate nhưng yêu cầu capacity khác nhau. Đo:
- Peak arrival rate.
- Burst duration.
- Tổng event vượt capacity.
- Số lần burst lặp lại.
- Khoảng nghỉ giữa các burst.
- Queue có kịp drain trước burst tiếp theo không.

Nếu burst lặp lại nhanh hơn thời gian drain, backlog có thể tăng theo từng chu kỳ.

## 11. Tính thời gian phục hồi và backlog drain

Sau burst, producer trở về arrival rate bình thường \(\lambda_n\). Hệ thống có capacity phục hồi \(\mu_r\).

Nếu:

\[
\mu_r > \lambda_n
\]

thì backlog giảm với tốc độ ròng:

\[
DrainRate = \mu_r - \lambda_n
\]

Thời gian drain gần đúng:

\[
T_{drain} = \frac{B}{\mu_r - \lambda_n}
\]

Ví dụ backlog 120.000 event, traffic bình thường 4.000 event/s và capacity sau burst 8.000 event/s:

\[
T_{drain} = \frac{120.000}{8.000 - 4.000} = 30 \text{ giây}
\]

Nếu capacity chỉ còn 4.000 event/s trong khi traffic mới vẫn đến 4.000 event/s, backlog không giảm. Nếu capacity thấp hơn arrival, backlog tiếp tục tăng.

Công thức giả định rate ổn định và một bottleneck chính. Với graph nhiều stage, hãy tính drain theo stage giới hạn và xác minh bằng đo thực tế.

### 11.1. Recovery time không chỉ là queue bằng zero

Một pipeline chỉ được xem là phục hồi khi:
- Backlog trở về baseline hoặc ngưỡng cho phép.
- Event age/freshness trở lại SLO.
- p95/p99 trở về mức bình thường.
- Error và retry giảm về baseline.
- Worker, connection và memory ổn định.
- State và checkpoint không tiếp tục tăng.
- Output completeness và duplicate rate được đối soát.

Backlog có thể bằng zero trong khi event mới vẫn bị xử lý chậm hoặc output còn thiếu.

## 12. Step load để tìm saturation point

Tăng tải từng bậc, ví dụ:
- 1.000 event/s trong 5 phút.
- 2.000 event/s trong 5 phút.
- 3.000 event/s trong 5 phút.
- 4.000 event/s trong 5 phút.
- Tiếp tục đến khi SLO không còn đạt.

Ở mỗi bậc, ghi:
- Actual arrival/completion rate.
- p50/p95/p99.
- Queue và backlog slope.
- CPU/memory/GC.
- I/O pool wait và sink latency.
- Worker count/autoscaling.
- Error/reject/drop.

Saturation point không nhất thiết là CPU 100%. Có thể là connection pool, sink quota, hot key, shuffle, memory hoặc một queue chạm capacity trước.

## 13. Soak test và suy giảm dài hạn

Soak test giữ tải đại diện trong thời gian dài để tìm vấn đề không xuất hiện trong test ngắn:
- Memory leak hoặc live set tăng.
- State/window không cleanup.
- Connection hoặc file descriptor leak.
- Timer hoặc scheduled task tích lũy.
- Cache không giới hạn.
- GC pause tăng dần.
- Metric/log cardinality tăng.
- Checkpoint và compaction ngày càng chậm.

Trong soak test, theo dõi xu hướng chứ không chỉ snapshot:
- Heap sau GC.
- RSS và native memory.
- Active connection.
- Queue depth.
- State bytes.
- Pending timer.
- Event age.
- Checkpoint duration.
- Retry và error.

Nếu tải đầu vào ổn định mà một tài nguyên tăng đều qua nhiều chu kỳ, cần điều tra retention và cleanup.

## 14. Backpressure và bounded capacity trong burst

Khi producer nhanh hơn consumer, hệ thống phải chọn một phản ứng:
- Chặn hoặc giảm tốc producer.
- Giới hạn số task in-flight.
- Buffer trong queue hữu hạn.
- Reject request/event.
- Drop theo policy được nghiệp vụ cho phép.
- Ghi vào durable log để xử lý sau.

~~~mermaid
flowchart TD
    P["Producer"] --> A["Admission control"]
    A --> Q["Bounded queue"]
    Q --> W["Workers"]
    W --> S["Downstream sink"]
    Q -. "Full" .-> R["Wait / reject / durable backlog"]
    S -. "Slow" .-> A
~~~

Queue hữu hạn bảo vệ memory nhưng không tự quyết định dữ liệu nào được giữ. Cần xác định policy theo loại event và đảm bảo source có thể retry/replay nếu bị reject.

### 14.1. Đừng chuyển backlog sang nơi khác

Một bounded queue trước executor không đủ nếu ứng dụng tạo hàng triệu CompletableFuture hoặc virtual thread đang chờ phía sau. Tương tự, một subscriber có backpressure không bảo vệ được nếu onNext đẩy mỗi item vào executor không giới hạn.

Giới hạn phải áp dụng ở nơi task được tạo và tại từng boundary giữ payload.

## 15. Kiểm tra CompletableFuture và executor dưới tải

CompletableFuture giúp biểu diễn dependency graph, nhưng submit hàng loạt task vào executor không giới hạn có thể tạo backlog trong memory.

Với CPU-bound stage, dùng executor có parallelism phù hợp với CPU hiệu dụng. Với blocking I/O, có thể dùng executor riêng hoặc virtual thread, nhưng vẫn cần giới hạn in-flight operation tới dependency.

Ví dụ executor có queue hữu hạn:

~~~java
ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(2_000),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

CallerRunsPolicy tạo một dạng backpressure bằng cách buộc thread submit thực hiện task khi queue đầy. Điều này chỉ phù hợp nếu thread submit có thể chạy task an toàn. Không dùng policy này trên event-loop hoặc thread nhạy cảm với latency.

Trong production, theo dõi active count, queue size, completed task, rejected task và thời gian task chờ.

### 15.1. Giới hạn in-flight với Semaphore

~~~java
Semaphore permits = new Semaphore(500);

void submitRequest(Request request) throws InterruptedException {
    permits.acquire();

    try {
        CompletableFuture
            .supplyAsync(() -> callRemoteService(request), ioExecutor)
            .whenComplete((result, error) -> permits.release());
    } catch (RuntimeException error) {
        permits.release();
        throw error;
    }
}
~~~

Semaphore giới hạn số operation đang bay. Cần bảo đảm permit được release đúng một lần ở mọi đường completion, rejection và cancellation. Nếu caller bị timeout nhưng remote operation vẫn chạy, permit chỉ nên được release khi resource thực sự được giải phóng theo contract.

## 16. Reactive Streams và demand trong tải tăng

Reactive Streams truyền demand qua Subscription.request(n). Subscriber yêu cầu số phần tử nó có thể nhận, giúp upstream điều tiết tốc độ phát.

Khi test burst:
- Request batch nhỏ và xử lý chậm.
- Quan sát demand và queue.
- Kiểm tra producer có được làm chậm hay không.
- Kiểm tra buffer có giới hạn không.
- Kiểm tra cancellation và downstream failure.
- Xác minh không có unbounded executor queue phía sau subscriber.

Backpressure có thể truyền ngược qua graph, nhưng chỉ khi từng operator giữ đúng contract. Một adapter chuyển stream thành callback rồi enqueue không giới hạn có thể phá vỡ backpressure.

### 16.1. Buffering và burst absorption

Buffer chỉ hấp thụ chênh lệch tạm thời. Nếu average arrival rate lâu dài lớn hơn average service rate, buffer cuối cùng sẽ đầy.

Để xử lý sustained overload cần tăng capacity thực, giảm input, partition lại, tối ưu operator hoặc có reject/durable backlog policy.

## 17. Kiểm tra autoscaling và cold-start

Autoscaling có thể tăng worker khi backlog hoặc utilization tăng, nhưng scale không tức thời.

Đo:
- Thời gian từ metric vượt ngưỡng tới quyết định scale.
- Thời gian worker khởi động và sẵn sàng.
- Thời gian source partition được phân phối lại.
- Thời gian throughput tăng sau scale.
- Queue/backlog tích lũy trong lúc chờ.
- Chi phí khi scale-out và scale-in.
- Ảnh hưởng của scale-in tới state/checkpoint.

Một burst ngắn có thể kết thúc trước khi worker mới sẵn sàng. Khi đó buffer, source retention và admission policy phải hấp thụ khoảng trễ autoscaling.

Không benchmark autoscaling bằng cách chỉ nhìn worker count cuối cùng. Đo thời điểm capacity thực sự tăng và backlog bắt đầu giảm.

## 18. Failure injection và recovery test

Khả năng phục hồi cần được kiểm tra bằng lỗi có kiểm soát:
- Worker/process restart.
- Một source partition chậm hoặc tạm mất kết nối.
- Database/API timeout.
- Sink rate limit hoặc unavailable.
- Network latency/loss.
- Executor saturation.
- Checkpoint failure.
- Một hot key tạo skew.
- Collector hoặc telemetry backend chậm nếu ảnh hưởng workload.

Với mỗi fault:
1. Ghi baseline.
2. Bắt đầu fault trong phạm vi an toàn.
3. Đo thời gian phát hiện.
4. Đo retry/restart và backlog phát sinh.
5. Gỡ fault.
6. Đo recovery time và backlog drain.
7. Đối soát dữ liệu.
8. Xác minh SLO trở lại.

Không tạo lỗi destructive trên production chỉ để thử nghiệm nếu chưa có quy trình và phạm vi cho phép. Dùng staging hoặc chaos test có giới hạn trước.

## 19. Data correctness trong overload và recovery

Throughput và latency không đủ để kết luận test thành công. Cần kiểm tra:
- Event đã acknowledge có bị mất không.
- Event có bị xử lý trùng không.
- Ordering theo key có được giữ theo contract không.
- Retry có tạo side effect trùng không.
- Late event có được xử lý đúng policy không.
- Window/pane có bị cộng hoặc ghi đè sai không.
- Checkpoint/offset có tạo gap sau restart không.
- Output count và checksum có khớp input hợp lệ không.

Dùng event ID, sequence number, idempotency key và reconciliation query để đối soát. Nếu hệ thống chấp nhận at-least-once, duplicate rate cần được đo và xử lý theo contract thay vì coi mọi duplicate là lỗi framework.

### 19.1. Exactly-once không thể chỉ kiểm tra bằng counter

Counter tổng input và output bằng nhau chưa chứng minh dữ liệu đúng: một event có thể mất trong khi event khác bị nhân đôi. Cần đối soát theo ID, key/version hoặc checksum theo partition/window.

## 20. Đo recovery sau burst theo từng mốc

Nên ghi các mốc:
- T0: burst bắt đầu.
- T1: queue/backlog vượt baseline.
- T2: burst kết thúc.
- T3: arrival trở về bình thường.
- T4: backlog bắt đầu giảm.
- T5: backlog về ngưỡng baseline.
- T6: event age và latency trở lại SLO.

Khoảng:
- Burst impact = T3 - T1 hoặc thời gian SLO bị vi phạm trong burst.
- Drain delay = T4 - T3.
- Drain duration = T5 - T4.
- Full recovery = T6 - T3.

Các mốc giúp phân biệt autoscaling delay với processing capacity thấp. Nếu backlog không bắt đầu giảm sau T3, capacity phục hồi chưa vượt arrival rate hoặc bottleneck khác vẫn tồn tại.

## 21. Load generator cũng cần được giám sát

Một load generator có thể trở thành bottleneck:
- CPU hết.
- Network interface bão hòa.
- Socket/connection giới hạn.
- Payload generation quá chậm.
- Clock hoặc scheduler không giữ được arrival schedule.
- GC pause làm request phát trễ.

Theo dõi generator CPU, memory, network, send rate, scheduled-vs-actual send time và dropped request. Với tải lớn, phân tán generator và đồng bộ clock phù hợp; tránh để một máy duy nhất giới hạn toàn bộ test.

## 22. Benchmark có thể lặp lại

Một báo cáo benchmark cần ghi:
- Commit/build artifact.
- JDK, Beam SDK và runner version.
- Worker type/count, CPU quota và memory.
- Source/sink configuration.
- Dataset, payload size và key distribution.
- Warm-up duration.
- Load profile và actual arrival rate.
- Duration của từng phase.
- Sampling interval và histogram configuration.
- Các fault đã inject.
- SLO và tiêu chí pass/fail.
- Kết quả nhiều lần chạy và variance.

Giữ workload và cấu hình không đổi khi so sánh hai phiên bản. Nếu thay runner, connector hoặc dataset cùng lúc, kết quả không chỉ ra nguyên nhân thay đổi.

## 23. Ma trận kết quả đề xuất

| Phase | Arrival rate | Completion rate | p99 | Backlog | CPU/memory | Data correctness |
| --- | --- | --- | --- | --- | --- | --- |
| Warm-up | Ramp | Ramp | Chưa dùng làm baseline | Theo dõi | Theo dõi JIT/scale | Kiểm tra |
| Steady | Cố định | Gần arrival | Trong SLO | Bounded | Ổn định | Đạt |
| Burst | Peak | Capacity thực | Ghi nhận vi phạm | Có thể tăng | Không vượt limit | Không mất ngoài contract |
| Recovery | Normal | Lớn hơn arrival | Trở về SLO | Giảm | Ổn định lại | Đối soát |
| Soak | Cố định | Gần arrival | Không drift | Bounded | Không tăng vô hạn | Đạt |

Không gộp mọi phase thành một average. Average có thể che spike p99 và thời gian recovery dài.

## 24. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân cần kiểm tra |
| --- | --- |
| Steady throughput thấp hơn arrival | Stage capacity, CPU, I/O, sink hoặc key skew |
| Queue tăng dù CPU thấp | I/O wait, connection pool, lock, source/sink quota |
| Burst kết thúc nhưng backlog không giảm | Recovery capacity không lớn hơn normal arrival |
| p99 tăng mạnh trong spike | Queue wait, GC pause, retry, autoscaling delay |
| Memory tăng sau mỗi burst | Queue không drain, retained task, state/cache không cleanup |
| Worker tăng nhưng throughput không tăng | Downstream bottleneck, hot key, quota hoặc contention |
| Recovery lâu sau restart | Checkpoint/restore, replay, state size hoặc source re-read |
| Duplicate sau recovery | At-least-once retry, sink commit và idempotency |
| Generator không đạt target rate | Load generator CPU/network/connection bottleneck |
| Soak test suy giảm dần | Leak, state growth, connection/timer/queue retention |

Dùng nhiều tín hiệu cùng lúc để xác nhận. Ví dụ backlog tăng cùng pool wait và sink latency gợi ý sink bottleneck rõ hơn CPU utilization riêng lẻ.

## 25. Quy trình thực hiện load test dataflow

1. **Định nghĩa SLO:** throughput, p95/p99, freshness, backlog, recovery và correctness.
2. **Mô hình hóa workload:** payload, key, window, external call và burst pattern.
3. **Chọn load model:** open-loop, closed-loop hoặc kết hợp.
4. **Kiểm tra generator:** bảo đảm phát đúng actual arrival rate.
5. **Chạy warm-up:** tách JIT, cache và autoscaling khỏi steady-state.
6. **Chạy steady-state:** giữ tải đủ lâu và kiểm tra queue ổn định.
7. **Chạy step/burst:** tăng tải theo profile có thể tái lập.
8. **Đo backlog:** tại source, operator queue, in-flight và sink.
9. **Chạy recovery:** đưa arrival về bình thường hoặc khôi phục dependency.
10. **Đo drain:** tính thời gian backlog và freshness trở lại baseline.
11. **Chạy soak/failure:** kiểm tra leak, restart, retry và checkpoint.
12. **Đối soát dữ liệu:** missing, duplicate, ordering và side effect.
13. **Phân tích bottleneck:** CPU, I/O, memory, GC, queue hoặc downstream.
14. **Thay đổi một yếu tố:** rồi chạy lại cùng workload.
15. **Báo cáo:** ghi actual rate, latency distribution, recovery và giới hạn.

## 26. Bài thực hành: đo burst và khả năng phục hồi

Một pipeline xử lý event đơn hàng:
- Steady arrival rate: 4.000 event/s.
- Burst arrival rate: 10.000 event/s trong 30 giây.
- Processing capacity đo được: 6.000 event/s trong burst.
- Sau burst, capacity có thể đạt 8.000 event/s.
- Mỗi event trung bình giữ 2 KB trong backlog.
- SLO yêu cầu p99 dưới 500 ms ở steady state và backlog phải drain trong 60 giây.

Hãy trả lời:

1. Backlog phát sinh trong burst là bao nhiêu?
2. Backlog memory gần đúng là bao nhiêu, chưa tính overhead?
3. Drain rate sau burst là bao nhiêu khi traffic trở về 4.000 event/s?
4. Thời gian drain lý thuyết là bao nhiêu?
5. Nếu capacity sau burst chỉ là 4.000 event/s thì điều gì xảy ra?
6. Queue capacity nên được đặt theo peak backlog và memory budget thế nào?
7. Cần dùng open-loop hay closed-loop để mô phỏng producer độc lập?
8. Metric nào xác định autoscaling delay?
9. Làm sao xác minh p99 đã phục hồi sau khi backlog về baseline?
10. Làm sao kiểm tra event không bị mất hoặc nhân đôi sau recovery?

<details>
<summary>Gợi ý lời giải</summary>

Backlog tăng gần đúng:

\[
(10.000 - 6.000) \times 30 = 120.000 \text{ event}
\]

Memory payload gần đúng:

\[
120.000 \times 2 \text{ KB} \approx 240 \text{ MB}
\]

Con số chưa gồm object overhead, queue node, serialization buffer và metadata. Khi traffic trở về 4.000 event/s và capacity là 8.000 event/s, drain rate là 4.000 event/s; thời gian drain lý thuyết là 30 giây. Nếu capacity chỉ bằng arrival rate 4.000 event/s, backlog không giảm.

Dùng open-loop để giữ arrival rate độc lập với response. Đo thời điểm worker sẵn sàng, throughput thực tăng, backlog bắt đầu giảm, event age và p99 trở lại SLO. Đối soát event ID/sequence, sink commit và idempotency để phát hiện missing/duplicate sau retry hoặc restart. Queue capacity phải tính theo memory budget thực, không chỉ payload size.

</details>

### Câu hỏi tự kiểm tra

1. **Steady-state test chứng minh điều gì?** Hệ thống duy trì được SLO ở tải mục tiêu trong thời gian đo.
2. **Burst test kiểm tra gì?** Khả năng hấp thụ spike, backpressure, queue và reject/drop policy.
3. **Recovery test đo gì?** Thời gian backlog, freshness, latency và resource trở về baseline.
4. **Khi nào backlog tăng?** Khi arrival rate lớn hơn completion rate.
5. **Khi nào backlog drain?** Khi completion capacity lớn hơn traffic mới tiếp tục đến.
6. **Open-loop khác closed-loop thế nào?** Open-loop giữ arrival schedule độc lập; closed-loop chờ response và có thể tự giảm tải.
7. **Coordinated omission là gì?** Benchmark bỏ qua request đáng lẽ được gửi trong lúc hệ thống đang chậm.
8. **Vì sao cần warm-up?** JIT, cache, connection và autoscaling có thể chưa ổn định lúc khởi động.
9. **Queue vô hạn có phải giải pháp burst?** Không; nó chuyển overload thành memory growth.
10. **Vì sao cần đối soát dữ liệu sau recovery?** Throughput/counter tổng không chứng minh không mất hoặc nhân đôi event.

## 27. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Steady-state** | Trạng thái tải ổn định với queue và resource bounded |
| **Burst/spike** | Tải tăng cao trong thời gian ngắn |
| **Soak test** | Giữ tải lâu để phát hiện suy giảm và leak |
| **Recovery test** | Kiểm tra hệ thống trở lại trạng thái đạt SLO sau burst/failure |
| **Arrival rate** | Tốc độ event đến |
| **Completion rate** | Tốc độ event hoàn tất |
| **Backlog** | Event đã đến nhưng chưa hoàn tất |
| **Drain rate** | Capacity dư dùng để giảm backlog |
| **Open-loop** | Load generator phát theo lịch độc lập với response |
| **Closed-loop** | Load generator gửi tiếp dựa trên response/concurrency |
| **Coordinated omission** | Sai lệch latency do generator giảm gửi khi hệ thống chậm |
| **Warm-up** | Giai đoạn ổn định JIT, cache và runtime |
| **Autoscaling delay** | Thời gian từ lúc cần scale tới khi capacity mới sẵn sàng |
| **Admission control** | Giới hạn công việc được nhận vào graph |
| **Backpressure** | Điều tiết upstream theo capacity downstream |
| **Freshness** | Độ mới của output so với event time/arrival |
| **Completeness** | Mức độ đầy đủ của dữ liệu đầu ra |

## 28. Kết luận

Đo hiệu năng dataflow phải bao gồm steady-state, burst, soak và recovery. Steady-state cho biết hệ thống duy trì SLO hay không; burst cho biết queue và backpressure phản ứng ra sao; recovery cho biết backlog và event age có trở lại baseline hay không. Arrival rate, completion rate, queue depth, latency distribution và resource phải được đo cùng nhau.

Hãy tính backlog từ phần arrival vượt capacity và tính drain time từ capacity dư sau khi vẫn phục vụ traffic bình thường. Dùng workload đại diện, load generator được kiểm soát, warm-up riêng và open-loop khi cần mô phỏng producer độc lập. Cuối cùng, đối soát dữ liệu sau retry/restart và chỉ kết luận hệ thống phục hồi khi freshness, correctness, latency và resource đều trở lại SLO.
