# Nhiều luồng hơn không tự bảo đảm hoàn thành nhanh hơn

## Mục tiêu học tập

Trong chương **Ngộ nhận thường gặp** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt concurrency, parallelism, thread và task.
2. Hiểu vì sao tăng số luồng có thể cải thiện khả năng đáp ứng nhưng không nhất thiết giảm thời gian hoàn thành.
3. Nhận biết chi phí tạo luồng, chuyển ngữ cảnh, đồng bộ và tranh chấp tài nguyên.
4. Giải thích ảnh hưởng của số CPU khả dụng, memory bandwidth, cache và I/O.
5. Hiểu giới hạn tăng tốc do phần công việc tuần tự và các điểm nghẽn dùng chung.
6. Phân biệt throughput, latency, response time và tail latency khi đánh giá hiệu năng.
7. Nhận biết oversubscription, queueing, lock contention, starvation và false sharing.
8. Chọn mức concurrency dựa trên đặc điểm workload và tài nguyên thực tế.
9. Thiết kế phép đo có kiểm soát để xác minh việc tăng số worker có thật sự cải thiện hệ thống.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. “Luồng” ở đây nói về đơn vị thực thi như OS thread, runtime thread hoặc worker; “task” là đơn vị công việc có thể được scheduler thực thi trên một hay nhiều worker. Cơ chế cụ thể phụ thuộc runtime, hệ điều hành, phần cứng và mô hình concurrency của ứng dụng.

## 1. Ngộ nhận: tăng số luồng thì chương trình sẽ chạy nhanh hơn

Một chương trình có một worker xử lý công việc. Người phát triển tăng lên 4, 8 hoặc 32 worker và kỳ vọng thời gian hoàn thành sẽ giảm tương ứng.

Kết quả có thể xảy ra:

- Throughput tăng vì nhiều công việc độc lập được xử lý cùng lúc.
- Latency của một số request giảm vì thời gian chờ được che lấp.
- Hiệu năng gần như không đổi vì công việc bị giới hạn bởi một tài nguyên dùng chung.
- Hiệu năng giảm vì chi phí scheduler, synchronization và context switching tăng.
- Hệ thống mất ổn định do queue, memory hoặc connection pool bị quá tải.

Số luồng chỉ là một tham số của hệ thống. Tốc độ còn phụ thuộc công việc có thể chạy song song tới đâu, tài nguyên nào đang giới hạn và chi phí phối hợp giữa các luồng.

**Nhiều luồng hơn tạo thêm khả năng thực thi đồng thời; nó không tự tạo thêm CPU, memory bandwidth, connection hoặc năng lực xử lý của dependency.**

## 2. Phân biệt concurrency và parallelism

Hai khái niệm thường bị nhầm:

- **Concurrency (đồng thời):** nhiều công việc có tiến trình thực thi chồng lấp theo thời gian; hệ thống có thể chuyển qua lại giữa chúng.
- **Parallelism (song song):** nhiều công việc thực sự được thực thi cùng một thời điểm trên các đơn vị xử lý khác nhau.

Một CPU core có thể luân phiên thực thi nhiều thread. Đây là concurrency dù tại một thời điểm core chỉ thực thi một luồng instruction. Trên máy nhiều core, các thread có thể thực thi song song.

~~~mermaid
flowchart TD
    A["Nhiều công việc"] --> B["Concurrency"]
    B --> C["Luân phiên / chồng lấp tiến trình"]
    B --> D["Parallelism khi có đơn vị xử lý đồng thời"]
    C --> E["Một core có thể phục vụ nhiều thread theo thời gian"]
    D --> F["Nhiều core có thể thực thi nhiều thread cùng lúc"]
~~~

Concurrency vẫn hữu ích khi một công việc phải chờ I/O. Trong lúc một thread chờ network, worker khác có thể sử dụng CPU. Nhưng nếu mọi công việc đều cần cùng một CPU core và không có thời gian chờ đáng kể, thêm thread không làm tăng năng lực tính toán của core đó.

## 3. Thread, worker và task không giống nhau

- **Thread:** đơn vị thực thi được runtime hoặc hệ điều hành lập lịch.
- **Worker:** thành phần nhận và thực hiện công việc; có thể gắn với một thread hoặc một execution context.
- **Task/job:** đơn vị công việc logic, thường được đưa vào queue hoặc scheduler.
- **Process:** đơn vị có address space và tài nguyên hệ điều hành riêng.

Một hệ thống có thể có hàng nghìn task nhưng chỉ dùng một nhóm worker hữu hạn. Task không nhất thiết tương ứng một OS thread.

### Vì sao cần phân biệt?

Tăng số task đang chờ không giống tăng số thread. Một task có thể nằm trong queue mà chưa tiêu thụ CPU. Tăng worker mới làm tăng số execution context có thể chạy công việc; nếu worker nhiều hơn tài nguyên cần thiết, chi phí quản lý có thể tăng.

Khi đọc cấu hình, hãy xác định con số đang được tăng là:

- Số task đồng thời được nhận.
- Số worker đang hoạt động.
- Số OS thread.
- Số process.
- Số request được phép xử lý cùng lúc.

Các giới hạn này tác động khác nhau tới hệ thống.

## 4. Giới hạn bởi số CPU khả dụng

Với workload CPU-bound, nhiều luồng chỉ có thể chạy song song khi có đơn vị xử lý phù hợp.

Nếu máy có 4 core khả dụng nhưng chương trình tạo 40 thread CPU-bound, hệ điều hành phải chia thời gian CPU giữa nhiều thread hơn. Chỉ một phần thread chạy tại một thời điểm; phần còn lại ở trạng thái runnable hoặc chờ.

Số CPU khả dụng có thể thấp hơn số core vật lý do:

- Container CPU quota hoặc CPU affinity.
- VM chỉ được cấp một số vCPU.
- Process bị giới hạn bởi scheduler hoặc job manager.
- Các process khác đang sử dụng CPU.
- CPU phải dành năng lực cho kernel và dịch vụ hệ thống.

Vì vậy, không nên chọn worker count chỉ dựa trên số core được quảng cáo của máy.

### Logical CPU và core vật lý

Một core có thể cung cấp nhiều hardware thread/logical CPU. Các logical CPU chia sẻ một phần tài nguyên của core, nên không phải lúc nào hai logical CPU cũng đạt hiệu năng bằng hai core vật lý độc lập.

Số logical CPU là thông tin hữu ích, nhưng cần benchmark trên workload thật để xác định mức song song có lợi.

## 5. Phần tuần tự giới hạn mức tăng tốc

Không phải toàn bộ công việc đều có thể chia cho nhiều luồng. Có phần tuần tự như:

- Khởi tạo và đọc cấu hình.
- Cập nhật một trạng thái dùng chung.
- Ghi kết quả theo thứ tự bắt buộc.
- Chờ một dependency duy nhất.
- Đoạn code phải giữ lock độc quyền.
- Tổng hợp kết quả sau khi các worker hoàn tất.

**Định luật Amdahl** mô tả giới hạn lý tưởng của việc tăng tốc khi một phần công việc không thể song song hóa.

\[
S(N)=\frac{1}{(1-P)+\frac{P}{N}}
\]

Trong đó:

- \(P\) là tỷ lệ công việc có thể song song hóa.
- \(1-P\) là tỷ lệ tuần tự.
- \(N\) là số đơn vị xử lý song song lý tưởng.
- \(S(N)\) là mức tăng tốc so với chạy trên một đơn vị xử lý.

Ví dụ, nếu 30% thời gian là tuần tự và 70% có thể song song hóa:

| Số đơn vị xử lý lý tưởng | Mức tăng tốc tối đa theo mô hình |
| ---: | ---: |
| 1 | 1,00x |
| 2 | 1,54x |
| 4 | 2,11x |
| 8 | 2,58x |
| 16 | 2,91x |
| 32 | 3,11x |

Ngay cả khi số đơn vị xử lý tăng rất lớn, phần tuần tự vẫn tồn tại. Công thức này là mô hình lý tưởng; chi phí thực tế của thread, scheduler, memory và synchronization có thể làm kết quả thấp hơn.

## 6. Chi phí tạo, quản lý và kết thúc thread

Thread thường cần:

- Stack hoặc vùng nhớ runtime tương ứng.
- Thread-local state.
- Scheduler metadata.
- Context của runtime và hệ điều hành.
- Tài nguyên đồng bộ.
- Chi phí khởi động, dừng và thu hồi.

Tạo một thread cho mỗi công việc nhỏ có thể làm chi phí quản lý lớn hơn phần công việc cần thực hiện.

### Thread pool

Thread pool tái sử dụng một nhóm worker thay vì liên tục tạo và hủy thread:

~~~mermaid
flowchart TD
    A["Request / task"] --> B["Bounded work queue"]
    B --> C["Worker pool"]
    C --> D["Worker 1"]
    C --> E["Worker 2"]
    C --> F["Worker N"]
    D --> G["Kết quả"]
    E --> G
    F --> G
~~~

Pool giảm chi phí tạo thread lặp lại và giúp giới hạn concurrency. Tuy nhiên, pool quá lớn vẫn gây oversubscription; pool quá nhỏ có thể làm queue chờ lâu.

## 7. Context switching và scheduler overhead

Khi CPU chuyển từ thread này sang thread khác, hệ thống có thể cần:

- Lưu và khôi phục trạng thái thực thi.
- Thay đổi address space hoặc scheduling state trong một số trường hợp.
- Cập nhật accounting và timer.
- Tác động tới cache và TLB.
- Thực hiện đồng bộ giữa scheduler và runtime.

Context switch không phải lúc nào cũng có chi phí giống nhau. Chi phí phụ thuộc hệ điều hành, kiến trúc, loại chuyển đổi và trạng thái cache.

Nếu số thread runnable quá lớn, scheduler có thể dành nhiều thời gian quản lý việc chuyển đổi thay vì thực thi công việc hữu ích.

### Dấu hiệu oversubscription

- Số thread runnable cao hơn nhiều số CPU khả dụng.
- Context switch tăng mạnh.
- CPU utilization cao nhưng throughput không tăng.
- Latency dao động hoặc tail latency tăng.
- Worker dành nhiều thời gian chờ CPU.

CPU utilization cao không tự chứng minh chương trình đang làm nhiều công việc hữu ích.

## 8. Synchronization và lock contention

Nhiều thread thường cần truy cập dữ liệu dùng chung. Để bảo đảm tính đúng đắn, chương trình có thể dùng mutex, lock, semaphore, atomic operation hoặc message passing.

Nếu nhiều thread tranh cùng một lock, tại một thời điểm chỉ một số thao tác được đi qua critical section. Những thread khác phải chờ.

~~~mermaid
flowchart TD
    A["Worker 1"] --> L["Shared lock"]
    B["Worker 2"] --> L
    C["Worker 3"] --> L
    D["Worker N"] --> L
    L --> E["Critical section tuần tự"]
    E --> F["Shared state"]
~~~

Tăng worker count có thể làm số thread tranh lock tăng nhưng throughput không tăng. Trong một số trường hợp, thời gian chờ lock và chi phí wakeup còn làm hệ thống chậm hơn.

### Các cách giảm contention

- Giảm thời gian giữ lock.
- Thu nhỏ vùng critical section.
- Giảm dữ liệu dùng chung.
- Dùng dữ liệu local theo worker rồi tổng hợp sau.
- Chia partition/shard state theo key.
- Dùng queue hoặc message passing khi phù hợp.
- Chọn thuật toán ít đồng bộ hơn.

Không bỏ lock chỉ để tăng tốc nếu điều đó làm mất tính đúng đắn. Hãy xác định invariant và chọn cơ chế phối hợp phù hợp.

## 9. False sharing và cache coherence

Hai thread có thể cập nhật hai biến khác nhau nhưng các biến nằm trên cùng cache line. Phần cứng cần duy trì tính nhất quán cache khi các core ghi vào cùng cache line.

Hiện tượng này được gọi là **false sharing**: dữ liệu logic độc lập nhưng việc đặt gần nhau khiến các core liên tục tranh quyền sở hữu cache line.

Hậu quả:

- Cache line bị chuyển qua lại giữa core.
- Memory traffic tăng.
- Throughput giảm khi tăng worker.
- Một counter tưởng như độc lập trở thành điểm nghẽn.

Giải pháp có thể gồm:

- Partition counter theo worker.
- Padding/alignment có chủ đích khi đo xác nhận false sharing.
- Tổng hợp local counters theo batch.
- Giảm ghi thường xuyên vào shared metadata.

Padding cũng làm tăng memory footprint; không áp dụng tùy tiện nếu chưa profile.

## 10. Memory bandwidth và cache locality

CPU có thể xử lý nhiều thread hơn nhưng dữ liệu cần đọc/ghi vẫn phải đi qua hệ thống cache và memory.

Nếu workload bị giới hạn bởi memory bandwidth:

- Thêm worker làm nhiều core cùng tranh băng thông.
- Cache miss và memory traffic tăng.
- Throughput có thể đạt trần rồi không tăng nữa.
- Latency truy cập memory có thể tăng.

### Cache locality

Một worker xử lý dữ liệu liên tục trong cùng vùng memory có thể tận dụng cache locality. Chia nhỏ dữ liệu cho quá nhiều worker hoặc để worker truy cập vùng dữ liệu rải rác có thể làm locality kém đi.

Khi chia workload, cần cân nhắc:

- Dữ liệu có nằm gần nhau không?
- Worker có tái sử dụng dữ liệu không?
- Có nhiều lần ghi shared state không?
- Phân vùng có cân bằng kích thước và thời gian xử lý không?

## 11. Workload CPU-bound và I/O-bound

Số worker phù hợp phụ thuộc loại công việc.

### CPU-bound

Phần lớn thời gian dùng CPU để tính toán, parse, mã hóa, nén hoặc biến đổi dữ liệu.

Đặc điểm:

- Tăng worker có lợi tới khi khai thác hết năng lực CPU hoặc một tài nguyên khác.
- Vượt quá mức đó thường tăng contention và scheduler overhead.
- Nên bắt đầu gần mức CPU khả dụng rồi benchmark để điều chỉnh.

### I/O-bound

Phần lớn thời gian chờ network, disk, database hoặc thiết bị.

Đặc điểm:

- Nhiều operation có thể chờ đồng thời.
- Thêm worker có thể che lấp thời gian chờ và tăng throughput.
- Nếu không giới hạn, quá nhiều request có thể làm dependency quá tải.
- Async I/O hoặc event-driven execution có thể hỗ trợ nhiều operation đang chờ mà không cần một OS thread cho mỗi operation.

### Workload hỗn hợp

Một request có thể vừa chờ database vừa dùng CPU để serialize. Cần profile theo từng giai đoạn thay vì gán toàn bộ request là CPU-bound hoặc I/O-bound.

## 12. Nhiều worker có thể làm dependency bên ngoài quá tải

Giả sử một service có connection pool tối đa 20 kết nối. Tăng worker từ 20 lên 200 không tạo thêm 180 kết nối.

Các worker bổ sung có thể:

- Chờ connection pool.
- Tạo queue dài hơn.
- Gửi nhiều request tới database.
- Làm database đạt giới hạn CPU hoặc connection.
- Tăng retry và timeout.
- Làm latency của tất cả client tăng.

Tương tự với API rate limit, file descriptor, GPU queue, message broker hoặc thiết bị có giới hạn concurrency.

**Concurrency của ứng dụng phải phù hợp với capacity của dependency.** Tăng số worker ở tầng trước có thể chuyển bottleneck sang tầng sau.

## 13. Queueing và Little's Law

Khi nhiều worker nhận công việc nhanh hơn tốc độ hệ thống hoàn tất, queue sẽ tăng.

Trong một hệ thống ổn định, định luật Little mô tả quan hệ:

\[
L=\lambda W
\]

Trong đó:

- \(L\): số công việc trung bình trong hệ thống.
- \(\lambda\): throughput trung bình (công việc hoàn tất mỗi đơn vị thời gian).
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Nếu throughput không tăng nhưng số công việc đang chờ tăng, thời gian trung bình trong hệ thống cũng tăng.

### Ví dụ

Một service xử lý ổn định 100 request/giây. Nếu trung bình có 200 request đang ở trong hệ thống:

\[
W=\frac{L}{\lambda}=\frac{200}{100}=2\text{ giây}
\]

Nếu cho phép nhận thêm request nhưng năng lực xử lý vẫn là 100 request/giây, queue có thể dài hơn và latency tăng mà throughput không đổi.

Little's Law mô tả hệ thống ổn định với các đại lượng được đo trên cùng phạm vi; không dùng nó để kết luận trực tiếp khi queue đang tăng không giới hạn.

## 14. Throughput không giống latency

- **Throughput:** số công việc hoàn tất trong một đơn vị thời gian.
- **Latency:** thời gian một công việc cần để hoàn tất hoặc phản hồi.
- **Response time:** thời gian người gọi chờ nhận kết quả; thường được dùng gần nghĩa latency theo phạm vi đo.
- **Tail latency:** phần đuôi của phân bố, ví dụ p95 hoặc p99.

Tăng concurrency có thể làm throughput tăng nhưng latency của từng request cũng tăng do queueing và contention.

Ví dụ:

| Worker count | Throughput | p50 latency | p99 latency |
| ---: | ---: | ---: | ---: |
| 4 | 800 req/s | 20 ms | 90 ms |
| 8 | 1.000 req/s | 25 ms | 160 ms |
| 16 | 1.020 req/s | 48 ms | 420 ms |
| 32 | 1.010 req/s | 95 ms | 900 ms |

Các số liệu trên chỉ là ví dụ minh họa. Chúng cho thấy throughput có thể đạt trần trong khi latency tiếp tục tăng.

Không chọn worker count chỉ theo throughput nếu hệ thống có yêu cầu response time hoặc tail latency.

## 15. Oversubscription

**Oversubscription** xảy ra khi số execution context có thể chạy lớn hơn đáng kể năng lực thực thi sẵn có, khiến nhiều thread cạnh tranh CPU hoặc resource.

Ví dụ:

- 64 worker CPU-bound trên 4 CPU khả dụng.
- Nhiều thread pool độc lập cùng chạy trong một process.
- Nhiều service replica cùng tạo worker theo số core của host dù mỗi replica chỉ được cấp một phần CPU quota.
- Một request tạo thêm thread mới trong khi pool đã có nhiều worker.

Hậu quả:

- Scheduler overhead và context switching tăng.
- Cache locality giảm.
- Lock contention tăng.
- Memory dành cho stack và metadata tăng.
- Latency và tail latency khó dự đoán.

Oversubscription không phải lúc nào cũng xấu. I/O-bound workload có thể cần nhiều operation đang chờ hơn số CPU. Vấn đề là phân biệt số operation đang chờ với số thread runnable cùng tranh CPU.

## 16. Thread starvation và priority inversion

### Thread starvation

Một thread hoặc task không được cấp đủ thời gian thực thi vì các worker khác chiếm tài nguyên hoặc scheduler/queue policy không công bằng.

Dấu hiệu:

- Task chờ lâu dù hệ thống vẫn có hoạt động.
- Một nhóm worker liên tục chiếm slot.
- Task priority thấp không tiến triển.
- Queue có item cũ nhưng worker liên tục lấy item mới.

### Priority inversion

Một công việc có priority cao phải chờ tài nguyên do công việc priority thấp đang giữ. Công việc priority trung bình có thể tiếp tục chạy và làm công việc giữ lock không có cơ hội hoàn tất sớm.

Tăng số worker không tự giải quyết priority inversion. Cần chính sách scheduling và synchronization phù hợp, chẳng hạn priority inheritance nếu nền tảng hỗ trợ.

## 17. Granularity: công việc quá nhỏ hoặc quá lớn

Việc chia nhỏ workload tạo ra nhiều task có chi phí:

- Enqueue/dequeue.
- Scheduling.
- Truyền context.
- Đồng bộ kết quả.
- Allocation metadata.

Nếu task chỉ làm vài microsecond nhưng chi phí dispatch và phối hợp lớn hơn, tăng số worker không giúp ích.

Ngược lại, task quá lớn có thể khiến một worker bận lâu trong khi worker khác nhàn rỗi, làm load imbalance tăng.

### Chọn kích thước task

- Gộp các thao tác nhỏ thành batch khi chi phí dispatch lớn.
- Chia công việc đủ nhỏ để phân phối đều.
- Tránh tạo hàng triệu task nếu có thể dùng streaming hoặc bounded queue.
- Đo thời gian xử lý thực tế và overhead scheduler.
- Cân nhắc work stealing nếu workload có kích thước không đồng đều và runtime hỗ trợ.

## 18. Workload mất cân bằng

Nếu một worker nhận task rất nặng còn worker khác nhận task nhẹ, tổng thời gian hoàn thành bị quyết định bởi worker chậm nhất hoặc dependency cuối cùng.

Thêm worker không giúp nếu thuật toán phân phối công việc vẫn dồn phần nặng vào một worker.

Các chiến lược có thể dùng:

- Chia partition theo lượng công việc ước lượng.
- Dynamic work queue.
- Work stealing.
- Chia batch theo kích thước giới hạn.
- Chia lại công việc khi một partition quá lớn.

Các chiến lược này có overhead riêng. Cần đo cả load balance và chi phí điều phối.

## 19. Shared mutable state và serialization

Một chương trình có thể có nhiều worker nhưng tất cả đều phải cập nhật một trạng thái chung:

- Counter toàn cục.
- Một cache duy nhất.
- Một file output.
- Một transaction hoặc database row.
- Một queue hoặc registry dùng chung.

Nếu mọi worker đều cần đi qua cùng một critical section, phần công việc đó bị tuần tự hóa.

Một số cách giảm:

- Gom kết quả local rồi merge theo batch.
- Partition state theo key.
- Dùng append-only log hoặc message passing.
- Tách read path và write path.
- Giảm số lần cập nhật shared state.

Không thay đổi semantics chỉ để bỏ lock. Cần xác định thứ tự và tính nhất quán mà nghiệp vụ yêu cầu.

## 20. Runtime và mô hình thực thi có thể giới hạn song song

Không phải runtime nào cũng ánh xạ thread/task giống nhau. Một số môi trường có:

- Một execution lane cho một nhóm task.
- Global lock hoặc critical runtime section.
- Scheduler riêng cho coroutine/fiber.
- Thread affinity.
- JIT hoặc garbage collector có phase phối hợp.
- Native extension với quy tắc đồng bộ riêng.

Một runtime có thể cho phép nhiều task đồng thời nhưng chỉ một số task thực thi code application song song tại một thời điểm. Ngược lại, một runtime có thể chạy nhiều thread song song nhưng một thư viện cụ thể lại serialize truy cập nội bộ.

Vì vậy, cần hiểu:

- Task được ánh xạ lên worker/thread thế nào?
- Runtime có giới hạn execution lane không?
- API hoặc library có lock nội bộ không?
- Callback có chạy trên thread gọi hay thread khác?
- Garbage collection hoặc runtime pause có ảnh hưởng workload không?

Không suy luận khả năng parallelism chỉ từ việc API cho phép tạo nhiều thread hoặc task.

## 21. Memory và stack cost khi tăng thread

Mỗi thread có thể cần stack và metadata riêng. Tăng số thread có thể làm:

- Virtual memory usage tăng.
- Memory commit hoặc resident memory tăng tùy hệ điều hành.
- Thread-local storage tăng.
- Scheduler metadata tăng.
- Cache footprint lớn hơn.
- Áp lực memory và page fault tăng.

Stack reservation không đồng nghĩa toàn bộ vùng đó đã resident trong RAM, nhưng số thread lớn vẫn có thể làm tăng giới hạn memory hoặc chi phí quản lý.

Nếu memory pressure tăng, hệ thống có thể paging, GC nhiều hơn hoặc bị container memory limit kết thúc. Khi đó thêm thread làm throughput giảm mạnh.

## 22. Không nên tạo thread không giới hạn

Một server tạo một thread mới cho mỗi request có thể hoạt động ở tải thấp nhưng suy giảm khi số request tăng đột biến.

Các vấn đề:

- Số thread không có upper bound.
- Stack và metadata tích lũy.
- Scheduler quá tải.
- Dependency bị flood.
- Request mới không được admission control.
- Shutdown khó vì phải dừng quá nhiều execution context.

Nên sử dụng:

- Bounded thread pool.
- Bounded queue.
- Semaphore hoặc concurrency limit.
- Backpressure.
- Admission control.
- Timeout và cancellation.

Nếu queue đầy, hệ thống cần policy rõ: reject, shed load, delay hoặc persist. Không nên âm thầm nhận vô hạn.

## 23. Cách chọn mức concurrency

Không có công thức thread count đúng cho mọi ứng dụng. Có thể bắt đầu theo loại workload:

| Loại workload | Điểm bắt đầu | Điều cần theo dõi |
| --- | --- | --- |
| CPU-bound thuần | Gần số CPU khả dụng | CPU utilization, throughput, context switch |
| I/O-bound với thread blocking | Có thể cao hơn CPU count | Wait time, pool capacity, dependency limits |
| Async I/O | Số operation pending có thể lớn, worker CPU hữu hạn | Event loop utilization, queue, completion latency |
| Hỗn hợp CPU và I/O | Tách nhóm worker theo vai trò nếu cần | CPU queue, I/O wait, handoff overhead |
| Workload không đều | Pool hữu hạn và queue có kiểm soát | Load balance, task duration distribution |

Các con số ban đầu chỉ là điểm thử nghiệm. Hãy điều chỉnh theo số CPU thực sự được cấp, dependency capacity, memory budget và SLA.

### Tách worker theo loại công việc

Một pool CPU-bound không nên bị chiếm hết bởi các task blocking dài nếu có thể tránh. Một số hệ thống dùng pool riêng cho:

- CPU computation.
- Blocking I/O.
- Request orchestration.
- Background maintenance.

Tách pool có thể giảm starvation giữa các loại công việc nhưng cũng tạo thêm tổng số thread và queue. Cần đặt giới hạn chung cho toàn process.

## 24. Backpressure và admission control

Khi tốc độ công việc đến lớn hơn tốc độ xử lý, hệ thống phải chọn cách phản ứng.

- **Backpressure:** làm chậm nguồn phát hoặc điều chỉnh tốc độ nhận.
- **Admission control:** quyết định có nhận thêm công việc hay không.
- **Load shedding:** từ chối hoặc bỏ một phần công việc khi hệ thống quá tải.
- **Bounded queue:** giới hạn số công việc đang chờ.

Tăng worker có thể tạm thời giảm queue, nhưng nếu dependency đã bão hòa thì chỉ chuyển áp lực sang tầng khác.

~~~mermaid
flowchart TD
    A["Incoming work"] --> B["Admission control"]
    B -->|Trong giới hạn| C["Bounded queue"]
    B -->|Quá tải| D["Reject / shed / backpressure"]
    C --> E["Worker pool"]
    E --> F["Dependency / resource"]
    F --> G["Completed work"]
~~~

Một hệ thống khỏe cần giới hạn rõ và hành vi quá tải có thể dự đoán, thay vì nhận công việc vô hạn rồi để latency tăng không kiểm soát.

## 25. Đo hiệu năng trước và sau khi tăng worker

Để biết tăng worker có ích không, hãy dùng cùng workload và điều kiện:

1. Chọn một workload đại diện.
2. Ghi artifact, runtime, OS và CPU quota.
3. Cố định input, config và dependency.
4. Tách warm-up khỏi thời gian đo nếu phù hợp.
5. Thử một số mức worker count.
6. Lặp lại mỗi mức nhiều lần.
7. Ghi throughput, p50/p95/p99 latency và error rate.
8. Ghi CPU, memory, context switch và queue depth.
9. Ghi lock wait, pool utilization và dependency latency.
10. So sánh kết quả cùng với độ biến thiên.

### Bảng kết quả mẫu

| Worker count | Throughput | p95 latency | CPU | Queue depth | Error rate |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | ... | ... | ... | ... | ... |
| 4 | ... | ... | ... | ... | ... |
| 8 | ... | ... | ... | ... | ... |
| 16 | ... | ... | ... | ... | ... |

Không chỉ đo một con số. Nếu throughput tăng 3% nhưng p99 latency tăng gấp đôi và error rate tăng, thay đổi có thể không phù hợp với mục tiêu dịch vụ.

## 26. Đọc dấu hiệu để tìm bottleneck

| Quan sát | Điểm cần kiểm tra |
| --- | --- |
| CPU cao, throughput không tăng | CPU saturation, lock, context switch, memory bandwidth |
| CPU thấp, latency cao | I/O wait, queue wait, lock wait, dependency latency |
| Runnable thread tăng nhanh | Oversubscription hoặc worker count quá lớn |
| Queue depth tăng liên tục | Arrival rate vượt service capacity |
| Connection pool luôn đầy | Dependency hoặc pool capacity |
| Context switch tăng mạnh | Nhiều thread runnable hoặc blocking/wakeup liên tục |
| Memory tăng theo worker count | Stack, task metadata, buffers hoặc per-worker cache |
| Một core luôn bận, core khác nhàn | Serial bottleneck, affinity hoặc load imbalance |
| p99 tăng nhưng p50 ổn định | Contention, queueing, GC/pause hoặc dependency tail latency |
| Lock wait tăng theo worker count | Shared mutable state hoặc critical section quá lớn |

Đây là các dấu hiệu định hướng, không phải kết luận tự động. Cần profile hoặc trace để xác định cơ chế.

## 27. Ví dụ thực tế

### Ví dụ A — CPU-bound image processing

Một chương trình xử lý ảnh theo từng tile. Tăng worker từ 1 lên 4 cải thiện throughput vì có nhiều core khả dụng. Tăng tiếp lên 32 không cải thiện vì memory bandwidth và CPU đã gần bão hòa; context switch và cache traffic tăng.

Hướng xử lý là đo kích thước tile, locality và mức worker phù hợp, không tiếp tục tăng thread vô hạn.

### Ví dụ B — Web service chờ database

Service có 8 worker nhưng nhiều request chờ database. Tăng lên 64 làm số request chờ connection tăng, database connection pool luôn đầy và p99 latency tăng.

Vấn đề nằm ở dependency capacity hoặc query latency. Cần tối ưu query, pool và admission control trước khi tăng worker.

### Ví dụ C — Một lock bảo vệ cache toàn cục

Mỗi worker phải lấy cùng mutex trước khi đọc/cập nhật cache. Khi worker count tăng, lock wait tăng gần tương ứng. Chia cache theo partition hoặc dùng local state có thể giảm contention nếu semantics cho phép.

### Ví dụ D — Nhiều thread nhưng chỉ một execution lane

Runtime hoặc thư viện có một lock nội bộ bảo vệ đoạn code chính. Nhiều thread được tạo nhưng phần xử lý đó vẫn lần lượt đi qua lock. Profile cho thấy thời gian chờ đồng bộ tăng, còn throughput gần như không đổi.

Cần hiểu giới hạn runtime/library và cân nhắc thay đổi cách phân chia công việc hoặc API.

### Ví dụ E — Task quá nhỏ

Một chương trình tạo một task cho mỗi record nhỏ. Chi phí enqueue, schedule và merge kết quả lớn hơn chi phí xử lý record. Gộp record thành batch giúp giảm overhead và tăng throughput.

### Ví dụ F — I/O concurrency có giới hạn

Một worker tải file từ nhiều endpoint. Tăng số operation pending giúp che lấp thời gian network wait. Nhưng khi vượt rate limit của endpoint, retry và latency tăng. Mức concurrency tối ưu nằm dưới ngưỡng làm dependency quá tải.

## 28. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| “Nhiều thread luôn nhanh hơn một thread.” | Chỉ có lợi khi có công việc song song hoặc thời gian chờ có thể che lấp |
| “Concurrency nghĩa là chạy song song.” | Concurrency là nhiều tiến trình chồng lấp; parallelism cần execution capacity đồng thời |
| “Số thread nên bằng số core trong mọi trường hợp.” | CPU-bound và I/O-bound có đặc tính khác; quota và dependency cũng ảnh hưởng |
| “CPU utilization 100% nghĩa là hiệu quả.” | Có thể đang tiêu tốn thời gian cho lock, scheduler hoặc work vô ích |
| “Thêm worker sẽ làm queue ngắn lại.” | Nếu dependency là bottleneck, queue chỉ chuyển sang tầng khác |
| “Thread pool lớn giải quyết mọi vấn đề.” | Pool lớn vẫn gây oversubscription và memory pressure |
| “Task càng nhỏ càng dễ chạy song song.” | Task quá nhỏ có overhead dispatch và coordination lớn |
| “Hai biến khác nhau thì không có contention.” | Chúng có thể nằm cùng cache line và gây false sharing |
| “Tăng throughput luôn cải thiện trải nghiệm.” | Tail latency và error rate có thể xấu đi |
| “Thêm sleep có thể sửa concurrency.” | Sleep không bảo đảm synchronization hoặc invariant đúng |

## 29. Nguyên tắc thực hành

1. **Phân biệt concurrency và parallelism:** xác định công việc có thể chạy cùng lúc thật sự hay chỉ chồng lấp thời gian chờ.
2. **Xác định bottleneck trước:** CPU, lock, memory, I/O, queue hay dependency.
3. **Không tăng worker vô hạn:** dùng pool, queue và concurrency limit có giới hạn.
4. **Xem CPU khả dụng thực tế:** tính tới container quota, VM và CPU affinity.
5. **Giảm phần tuần tự:** Amdahl giới hạn lợi ích của việc thêm execution capacity.
6. **Giảm synchronization:** thu nhỏ critical section và shared mutable state.
7. **Chú ý cache và memory:** false sharing và bandwidth có thể giới hạn scaling.
8. **Chọn granularity phù hợp:** tránh task quá nhỏ hoặc quá lớn.
9. **Phù hợp với dependency:** giới hạn concurrency theo connection pool, rate limit và capacity bên ngoài.
10. **Theo dõi queue và backpressure:** không nhận công việc nhanh hơn khả năng hoàn tất vô hạn.
11. **Đo cả throughput và latency:** đặc biệt p95/p99 và error rate.
12. **Quan sát scheduler và resource:** context switch, runnable threads, memory, lock wait và CPU utilization.
13. **Benchmark có kiểm soát:** cùng artifact, input, config và workload; lặp lại nhiều lần.
14. **Tách nhóm worker khi cần:** CPU-bound và blocking I/O có thể cần pool riêng, nhưng phải có giới hạn tổng.
15. **Đo lại sau thay đổi:** chỉ giữ cấu hình mới khi kết quả end-to-end đáp ứng mục tiêu.

## 30. Bài tập tự kiểm tra

**Câu 1.** Concurrency khác parallelism như thế nào?

**Gợi ý trả lời:** Concurrency là nhiều công việc có tiến trình chồng lấp; parallelism là nhiều công việc thực thi thật sự cùng lúc trên các đơn vị xử lý khác nhau.

**Câu 2.** Vì sao CPU-bound workload không luôn nhanh hơn khi tăng thread vượt số CPU khả dụng?

**Gợi ý trả lời:** Các thread phải tranh CPU, làm tăng scheduling/context switching và contention trong khi năng lực tính toán không tăng tương ứng.

**Câu 3.** Amdahl's Law giải thích giới hạn nào?

**Gợi ý trả lời:** Phần công việc tuần tự giới hạn mức tăng tốc tổng thể dù phần còn lại được song song hóa.

**Câu 4.** Vì sao thread pool quá lớn có thể làm latency tăng?

**Gợi ý trả lời:** Oversubscription, queueing, lock contention, context switching và memory overhead có thể tăng.

**Câu 5.** False sharing là gì?

**Gợi ý trả lời:** Hai thread cập nhật dữ liệu logic khác nhau nhưng dữ liệu nằm cùng cache line, khiến cache coherence tạo tranh chấp.

**Câu 6.** Khi CPU thấp nhưng request latency cao, nên kiểm tra gì?

**Gợi ý trả lời:** Queue wait, I/O, lock wait, connection pool và latency của dependency.

**Câu 7.** Vì sao throughput tăng nhưng p99 latency cũng tăng?

**Gợi ý trả lời:** Hệ thống có thể xử lý nhiều việc hơn tổng thể nhưng một số request phải chờ queue hoặc contention lâu hơn.

**Câu 8.** Vì sao không nên tạo thread cho mỗi request không giới hạn?

**Gợi ý trả lời:** Số thread, stack, metadata và dependency usage có thể tăng không kiểm soát, dẫn tới resource exhaustion và scheduler overhead.

**Câu 9.** Cần đo gì trước khi quyết định tăng worker count?

**Gợi ý trả lời:** Workload, throughput, p50/p95/p99 latency, CPU, memory, queue depth, context switch, lock wait và dependency utilization.

## 31. Ghi nhớ

Nhiều luồng chỉ giúp khi workload có phần việc đủ độc lập hoặc có thời gian chờ có thể chồng lấp. Với CPU-bound workload, số CPU khả dụng và phần tuần tự giới hạn mức tăng tốc. Với workload I/O-bound, thêm worker có thể tăng concurrency nhưng cũng có thể làm queue, connection pool hoặc dependency quá tải.

Chi phí thread, context switching, synchronization, cache coherence, memory bandwidth và task scheduling có thể làm hiệu năng giảm khi worker count quá lớn. Hãy xác định bottleneck, giới hạn concurrency, dùng backpressure và đo cả throughput lẫn latency, đặc biệt tail latency. **Chọn số worker bằng phép đo trên workload và môi trường thực tế; đừng dùng số luồng như một mục tiêu tối ưu tự thân.**
