# Lập lịch quá mức, thiếu luồng phục vụ và chi phí quản lý

Tăng số luồng hoặc số worker thường được xem là cách đơn giản để xử lý nhiều công việc cùng lúc. Nhưng khi số đơn vị runnable vượt xa năng lực CPU, hệ thống phải tốn thêm thời gian chọn luồng, chuyển ngữ cảnh và khôi phục trạng thái. Trong một thread pool, tình trạng còn có thể nghiêm trọng hơn: mọi worker đều bị chặn trong khi task mới tiếp tục xếp hàng. Khi đó CPU có thể vẫn rảnh nhưng dịch vụ không tiến triển. Những hiện tượng này liên quan đến **lập lịch quá mức (oversubscription)**, **thiếu worker phục vụ (thread-pool starvation)** và **chi phí điều phối**.

Bài thuộc chương **Lập lịch** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung trong quá trình thực thi, không thuộc riêng một ngôn ngữ. Vì vậy, bài phân tích cách kernel scheduler và runtime scheduler phản ứng khi tải vượt năng lực, cách hàng đợi tích tụ và cách chi phí quản lý làm giảm thông lượng. Các ví dụ áp dụng cho hệ thống dùng OS thread, worker pool, event loop hoặc task scheduler.

Sau bài học, bạn có thể:

- Phân biệt oversubscription, CPU saturation, thread starvation và thread-pool starvation.
- Giải thích vì sao tăng số thread có thể làm hệ thống chậm hơn.
- Nhận diện context-switch overhead, cache disruption, lock contention và memory overhead.
- Dùng quan hệ giữa throughput, latency và số công việc đang tồn tại để hiểu hàng đợi.
- Phân biệt worker bị block với worker đang bận CPU.
- Thiết kế pool size, queue limit, backpressure và load shedding theo workload.
- Nhận diện nested parallelism, thread explosion, convoy và priority inversion.
- Chẩn đoán bottleneck bằng số liệu ở cả OS, runtime và dịch vụ phụ thuộc.

## 1. Khi nào lập lịch trở thành vấn đề?

Một hệ thống có tài nguyên xử lý hữu hạn nhưng số công việc có thể tăng nhanh. Nếu nhiều thread cùng sẵn sàng chạy, kernel phải chia thời gian CPU giữa chúng. Nếu nhiều task cùng chờ worker, runtime phải quản lý hàng đợi và quyết định task nào được chạy tiếp.

Một vài tình huống thường gặp:

- Ứng dụng tạo một OS thread cho mỗi yêu cầu, trong khi lượng yêu cầu đồng thời tăng lên hàng nghìn.
- Thread pool có ít worker nhưng các worker lại chờ mạng hoặc cơ sở dữ liệu quá lâu.
- Mỗi worker lại gọi thư viện có parallelism riêng, làm số thread thực tế tăng theo cấp số nhân.
- Một queue không giới hạn tiếp tục nhận task dù hệ thống xử lý không kịp.
- Các thread tranh một khóa toàn cục, nên thêm thread chỉ làm tăng số bên chờ.

Điểm chung là **số đơn vị công việc được tạo ra không tự động phản ánh năng lực xử lý thực tế**. Cần phân biệt công việc đang chạy, công việc sẵn sàng chờ CPU và công việc đang chờ một tài nguyên khác.

## 2. Phân biệt các hiện tượng dễ nhầm

Những thuật ngữ sau thường xuất hiện cùng nhau nhưng mô tả các vấn đề khác nhau.

| Hiện tượng | Bản chất | Dấu hiệu thường gặp |
|---|---|---|
| **Oversubscription** | Có quá nhiều thread runnable so với số CPU logic hoặc quota CPU thực tế | Run queue dài, context switch tăng, mỗi thread nhận ít thời gian chạy |
| **CPU saturation** | Năng lực CPU khả dụng đã được sử dụng gần hết | CPU cao, task chờ CPU, throughput khó tăng |
| **Thread starvation** | Một thread liên tục không có cơ hội chạy hoặc không thể tiến triển vì chính sách/tài nguyên | Task chờ lâu, một số luồng gần như không tiến triển |
| **Thread-pool starvation** | Tất cả worker trong pool bị chiếm hoặc block, khiến task mới không có worker để chạy | Queue task tăng, worker đều bận/chờ, CPU có thể thấp |
| **Queue overload** | Công việc đến nhanh hơn khả năng xử lý trong một khoảng đủ dài | Queue depth và queue age tăng, latency phình to |
| **Lock contention** | Nhiều thread tranh cùng khóa hoặc vùng đồng bộ | Thời gian chờ khóa tăng, CPU có thể thấp hoặc cao |

### 2.1. Oversubscription không đồng nghĩa có nhiều task đang chờ

Một runtime có thể có 100.000 task, nhưng chỉ 8 task runnable trên 8 worker; phần còn lại đang chờ I/O. Đây chưa chắc là oversubscription ở tầng OS. Ngược lại, 100 OS thread đều runnable trên máy có 4 CPU logic là một tình huống oversubscription rõ rệt.

Vì vậy, phải đếm đúng đơn vị ở đúng tầng:

- Task runnable trong runtime.
- OS thread runnable trong kernel.
- Worker đang chạy, đang chờ hoặc bị block.
- CPU logic và quota CPU thực tế.

### 2.2. CPU thấp không có nghĩa hệ thống còn xử lý tốt

Nếu toàn bộ worker bị block chờ một dịch vụ bên ngoài, CPU có thể thấp nhưng task vẫn không được xử lý. Đây thường là vấn đề pool starvation hoặc phụ thuộc bên ngoài, không phải thiếu CPU.

Ngược lại, CPU cao cùng run queue dài thường gợi ý CPU saturation hoặc oversubscription. Cùng một biểu hiện “request chậm” có thể xuất phát từ các nguyên nhân rất khác nhau.

## 3. Oversubscription ở tầng hệ điều hành

**Oversubscription** xảy ra khi số thread có thể chạy đồng thời lớn hơn năng lực xử lý CPU khả dụng. Ví dụ, 64 OS thread cùng runnable trên máy chỉ có 8 CPU logic.

Kernel vẫn có thể chạy các thread này bằng cách luân phiên cấp CPU. Tuy nhiên, càng nhiều thread cạnh tranh, mỗi thread càng có thể phải chờ lâu hơn và chi phí điều phối càng lớn.

### 3.1. Ví dụ run queue

~~~mermaid
flowchart TD
    A["64 OS thread runnable"] --> B["Kernel run queues"]
    B --> C["Scheduler"]
    C --> D["CPU 0"]
    C --> E["CPU 1"]
    C --> F["..."]
    C --> G["CPU 7"]
    B --> H["Các thread còn lại chờ lượt"]
~~~

Sơ đồ minh họa một máy có 8 CPU logic. Tại một thời điểm, số thread thực sự chạy CPU bị giới hạn bởi số CPU khả dụng; các thread còn lại phải chờ.

### 3.2. Tăng thread có thể giảm throughput

Khi số thread tăng từ ít lên vừa phải, hệ thống có thể tận dụng CPU tốt hơn, đặc biệt nếu trước đó một số thread thường chờ I/O. Nhưng sau một ngưỡng, lợi ích giảm dần:

- Nhiều thread runnable cùng tranh CPU.
- Context switch thường xuyên hơn.
- Cache CPU và TLB có thể bị xáo trộn.
- Dữ liệu dùng chung gây lock contention.
- Stack và metadata của thread làm tăng memory footprint.
- Scheduler phải quản lý nhiều trạng thái hơn.

Khi chi phí phụ vượt phần công việc hữu ích, thêm thread có thể làm throughput giảm và latency tăng.

### 3.3. Số CPU logic không phải lúc nào cũng là năng lực được cấp

Trong VM/container, tiến trình có thể nhìn thấy một số CPU logic nhưng bị giới hạn bằng CPU quota hoặc cpuset. Host cũng có thể đang chia sẻ CPU với workload khác.

Vì vậy, cấu hình pool chỉ dựa trên số CPU host hoặc số CPU được báo cáo trong môi trường không đầy đủ có thể tạo oversubscription ngoài dự kiến. Cần đo CPU throttling, affinity và năng lực CPU thực tế của workload.

## 4. Chi phí quản lý khi có quá nhiều thread

Một thread không chỉ là một luồng lệnh. Hệ điều hành và runtime cần quản lý stack, trạng thái, định danh, lịch chạy và các tài nguyên liên quan.

### 4.1. Context-switch overhead

Khi kernel chuyển CPU từ thread này sang thread khác, nó phải lưu và khôi phục trạng thái cần thiết. Nếu thread thường xuyên bị preempt hoặc đánh thức trong khi nhiều thread khác cũng runnable, số lần chuyển ngữ cảnh có thể tăng.

Context switch không phải lúc nào cũng xấu; đó là cơ chế cần thiết để đa nhiệm. Vấn đề xuất hiện khi tỷ lệ thời gian quản lý và chuyển đổi trở nên lớn so với công việc hữu ích.

### 4.2. Cache và TLB disruption

Thread chuyển qua lại có thể truy cập các tập dữ liệu khác nhau. Cache CPU có thể phải nạp lại dữ liệu, còn TLB có thể phải thay entry. Nếu các thread di chuyển giữa CPU hoặc liên tục tranh cùng dữ liệu, locality có thể suy giảm.

Điều này không có nghĩa mọi context switch đều làm cache mất hoàn toàn. Tác động phụ thuộc kiến trúc CPU, working set, affinity, lịch chạy và mức độ chia sẻ dữ liệu.

### 4.3. Bộ nhớ dành cho thread

Mỗi OS thread thường cần stack và metadata. Stack có thể được reserve theo kích thước cấu hình, commit hoặc làm resident theo cách phụ thuộc nền tảng. Nhiều thread vì vậy có thể làm tăng virtual address usage, commit hoặc RSS theo các mức khác nhau.

Một thread đang blocked vẫn có thể giữ stack, handle, thread-local state và tham chiếu tới nhiều đối tượng. Nếu thread bị giữ lâu, các đối tượng đó cũng có thể không được thu hồi.

### 4.4. Đồng bộ và contention

Nếu nhiều thread cùng truy cập một hàng đợi, bộ đếm, allocator hoặc khóa toàn cục, chúng có thể dành nhiều thời gian chờ nhau. Thêm thread trong trường hợp này thường làm số bên tranh chấp tăng nhanh hơn khả năng xử lý.

## 5. Thread-pool starvation: hết worker nhưng CPU có thể rảnh

**Thread-pool starvation** xảy ra khi tất cả worker trong một pool đều bị chiếm giữ, thường do chờ I/O, khóa hoặc một tác vụ khác, trong khi task mới tiếp tục nằm trong queue.

### 5.1. Ví dụ pool bốn worker

~~~text
Thread pool có 4 worker:

Worker 1 ── chờ dịch vụ cơ sở dữ liệu
Worker 2 ── chờ dịch vụ cơ sở dữ liệu
Worker 3 ── chờ khóa
Worker 4 ── chờ một tác vụ con

Queue:
Task A → Task B → Task C → Task D → ...

CPU có thể còn rảnh, nhưng không còn worker để chạy task mới.
~~~

Điều này khác CPU saturation. Worker đã tồn tại nhưng đang ở trạng thái không thể nhận công việc mới.

### 5.2. Blocking call trong worker

Nếu task chạy trên worker rồi gọi một API đồng bộ chờ mạng, file hoặc database, OS thread có thể bị block cho đến khi thao tác hoàn tất. Trong thời gian đó, worker không thể thực thi task khác.

Nếu pool có số worker cố định, nhiều thao tác chờ đồng thời có thể chiếm hết worker. Queue tăng dù CPU không bận.

### 5.3. Thread-pool starvation do chờ task con

Một dạng nguy hiểm là worker đang chạy task cha rồi đồng bộ chờ task con được xếp vào cùng pool:

~~~text
Pool có 2 worker:

Worker 1: chạy Parent A → submit Child A → chờ Child A
Worker 2: chạy Parent B → submit Child B → chờ Child B

Child A và Child B nằm trong queue.
Không còn worker rảnh để chạy chúng.
~~~

Đây là một dạng starvation có thể dẫn đến deadlock ở tầng pool. Task cha giữ worker trong lúc chờ chính pool đó thực thi task con. Cách xử lý phụ thuộc scheduler: dùng async continuation, cơ chế fork-join hỗ trợ helping, pool riêng hoặc tránh chờ đồng bộ trong worker.

## 6. Queue overload và quan hệ giữa tải, latency, concurrency

Một hàng đợi có thể hấp thụ biến động ngắn hạn, nhưng không thể giải quyết tình trạng công việc đến lâu dài nhanh hơn năng lực xử lý.

### 6.1. Throughput và arrival rate

Gọi:

- \(\lambda\): tốc độ công việc đến, ví dụ request/giây.
- \(\mu\): năng lực xử lý trung bình, ví dụ request/giây.
- \(L\): số công việc trung bình đang ở trong hệ thống.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Trong một hệ thống ổn định, định luật Little cho quan hệ:

\[
L = \lambda W
\]

Ví dụ, nếu hệ thống hoàn tất trung bình 200 request/giây và mỗi request ở trong hệ thống trung bình 0,25 giây, số request trung bình đang tồn tại xấp xỉ 50.

Đây là quan hệ giữa các giá trị trung bình trong một hệ thống ổn định; không phải công thức dự đoán chính xác latency trong mọi tình huống quá tải.

### 6.2. Khi arrival rate vượt năng lực xử lý

Nếu công việc đến liên tục nhanh hơn khả năng hoàn tất, queue sẽ tăng. Thời gian chờ tăng theo, và request mới có thể phải đợi lâu dù thời gian xử lý thực tế của từng request không đổi.

~~~mermaid
flowchart LR
    A["Arrival rate > service capacity"] --> B["Queue depth tăng"]
    B --> C["Queue age tăng"]
    C --> D["End-to-end latency tăng"]
    D --> E["Timeout / retry"]
    E --> F["Tải tăng thêm"]
    F --> B
~~~

Retry không có backoff có thể tạo vòng phản hồi tiêu cực: dịch vụ chậm làm client gửi lại, khiến tải tăng thêm và queue càng dài.

### 6.3. Queue không giới hạn che giấu quá tải

Một queue không giới hạn có thể làm thao tác submit luôn thành công trong thời gian đầu. Nhưng task chờ vẫn chiếm bộ nhớ, giữ tham chiếu tới dữ liệu và làm latency tăng. Cuối cùng, hệ thống có thể hết RAM hoặc hoàn tất công việc quá muộn để còn giá trị.

Queue limit và backpressure giúp đưa quá tải ra bề mặt sớm, để hệ thống có thể giảm tốc, từ chối hoặc trì hoãn nhận thêm công việc.

## 7. Blocking, worker starvation và event loop starvation

Các mô hình điều phối khác nhau có cách chịu ảnh hưởng khác nhau khi một đơn vị thực thi bị block.

| Mô hình | Khi một đơn vị bị block |
|---|---|
| Một OS thread cho mỗi công việc | Thread đó bị chiếm; các thread khác vẫn có thể chạy nếu còn tài nguyên |
| M:1 trên một OS thread | Blocking call có thể chặn toàn bộ đơn vị được multiplex trên thread đó |
| M:N trên worker pool | Một worker bị chiếm; nếu nhiều worker cùng block, pool có thể cạn |
| Event loop đơn luồng | Callback blocking có thể ngăn loop xử lý mọi sự kiện khác |
| Event loop nhiều worker | Một worker có thể bị chiếm; mức ảnh hưởng phụ thuộc số loop/worker và cách phân phối |

### 7.1. Event loop starvation

Event loop cần quay lại vòng lặp để nhận sự kiện, timer và I/O completion. Nếu một callback chạy CPU lâu hoặc gọi API blocking, loop không thể xử lý các sự kiện khác đúng hạn.

Biểu hiện:

- Event-loop lag tăng.
- Timer và timeout chạy muộn.
- Socket đã sẵn sàng nhưng callback bị trễ.
- Nhiều request trên cùng loop cùng tăng latency.

### 7.2. Worker starvation

Với pool, worker starvation thường biểu hiện bằng queue task tăng trong khi worker đều bận hoặc blocked. CPU có thể thấp nếu worker đang chờ I/O.

### 7.3. Không phải mọi blocking đều cần loại bỏ

Một số thao tác blocking là cần thiết hoặc thư viện chỉ cung cấp API đồng bộ. Vấn đề là đặt chúng ở đúng executor, giới hạn số lượng và bảo đảm pool phục vụ công việc khác không bị chiếm hết.

## 8. Nested parallelism và thread explosion

Một chương trình có thể dùng nhiều tầng thư viện, mỗi tầng tự tạo worker hoặc pool riêng. Khi các tầng không phối hợp, tổng số thread có thể lớn hơn nhiều so với dự tính.

Ví dụ:

~~~text
Ứng dụng tạo 8 worker
    Mỗi worker gọi thư viện tính toán song song
        Thư viện tạo 8 worker nội bộ

Số worker tính toán tiềm năng: 8 × 8 = 64
~~~

Nếu nhiều request đồng thời cùng kích hoạt cấu trúc đó, số thread có thể tăng nhanh hơn nữa.

### 8.1. Vì sao nested parallelism gây vấn đề?

- Các pool cạnh tranh cùng CPU.
- Nhiều tầng queue làm khó truy nguyên latency.
- Thread count và stack memory tăng.
- Một pool có thể chờ kết quả từ pool khác.
- Scheduler không biết ưu tiên tổng thể của công việc đầu-cuối.

### 8.2. Các cách kiểm soát

- Dùng một executor chung hoặc chia sẻ ngân sách worker khi phù hợp.
- Giới hạn parallelism ở tầng thư viện.
- Tránh tạo pool mới cho từng request.
- Dùng semaphore hoặc admission control để giới hạn số phép tính nặng đồng thời.
- Truyền cấu hình concurrency rõ ràng qua các thành phần.
- Đo tổng thread count của process, không chỉ pool của ứng dụng.

## 9. Convoy, lock contention và priority inversion

Lập lịch quá mức có thể làm các vấn đề đồng bộ trầm trọng hơn.

### 9.1. Lock convoy

**Lock convoy** xảy ra khi nhiều thread xếp hàng chờ cùng một khóa. Khi khóa được nhả, một thread được đánh thức nhưng có thể chưa chạy ngay; các thread khác tiếp tục chờ. Nếu thời gian giữ khóa dài hoặc có nhiều waiter, chi phí đánh thức/chuyển ngữ cảnh có thể đáng kể.

Nếu critical section bảo vệ dữ liệu dùng chung quá lớn, thêm thread thường không làm tăng throughput tương ứng vì phần công việc bị tuần tự hóa.

### 9.2. Priority inversion

**Priority inversion** xảy ra khi thread ưu tiên cao phải chờ tài nguyên do thread ưu tiên thấp giữ. Một thread ưu tiên trung bình có thể tiếp tục chiếm CPU, khiến thread ưu tiên thấp khó chạy để nhả khóa, làm thread ưu tiên cao chờ lâu.

Một số hệ điều hành và primitive đồng bộ hỗ trợ priority inheritance hoặc cơ chế tương tự. Nhưng không phải mọi runtime lock đều có bảo đảm này.

### 9.3. Starvation do chính sách ưu tiên

Nếu scheduler luôn chọn công việc ưu tiên cao trong khi công việc ưu tiên thấp liên tục xuất hiện, nhóm ưu tiên thấp có thể không bao giờ được chạy. Aging, quota, fairness hoặc giới hạn thời gian chạy có thể giảm rủi ro.

## 10. Chọn kích thước thread pool

Không có một con số worker tối ưu chung. Cần phân loại workload và đo tài nguyên thực tế.

### 10.1. CPU-bound

Với công việc chủ yếu tính toán CPU, số worker thường nên bắt đầu gần năng lực CPU khả dụng, rồi đo điều chỉnh. Nếu CPU quota thấp hơn số CPU logic nhìn thấy, cần tính theo quota thực tế.

Nếu worker nhiều hơn đáng kể so với CPU khả dụng, thêm worker thường chỉ làm tăng cạnh tranh. Một số workload có thể hưởng lợi từ worker dư nhỏ để che lấp thời gian chờ phụ, nhưng cần đo.

### 10.2. I/O-bound

Với công việc thường chờ I/O, số worker có thể lớn hơn số CPU vì worker bị block trong thời gian chờ. Một heuristic thường được dùng để ước lượng ban đầu là:

\[
N \approx C \times \left(1 + \frac{W}{S}\right)
\]

Trong đó:

- \(N\): số worker ước lượng.
- \(C\): số CPU khả dụng cho workload.
- \(W\): thời gian chờ trung bình của một công việc.
- \(S\): thời gian CPU trung bình của công việc.

Đây chỉ là **heuristic khởi đầu**, không phải định luật hay giá trị tối ưu. Nó giả định workload và thời gian chờ tương đối ổn định. Nếu tăng worker làm dịch vụ phụ thuộc quá tải, latency có thể xấu đi.

### 10.3. Tách pool theo loại công việc

Một pool duy nhất có thể bị một nhóm tác vụ chiếm hết. Có thể cân nhắc tách:

- CPU pool cho tính toán.
- Blocking I/O pool cho API đồng bộ chờ lâu.
- Pool riêng cho tác vụ nền hoặc tác vụ có giới hạn tài nguyên đặc biệt.

Tách pool giúp cô lập sự cố nhưng cũng tạo thêm queue, worker và chính sách. Nếu chia quá nhiều pool nhỏ, một pool có thể rỗng trong khi pool khác quá tải. Cần thiết kế theo ranh giới tài nguyên và mức ưu tiên thực tế.

## 11. Backpressure, admission control và load shedding

Khi tải đến vượt năng lực, hệ thống cần có cách kiểm soát lượng công việc được nhận.

### 11.1. Backpressure

Backpressure làm chậm producer hoặc truyền tín hiệu rằng consumer không theo kịp. Ví dụ:

- Queue có giới hạn và producer phải chờ khi đầy.
- Consumer yêu cầu producer giảm tốc.
- Stream chỉ phát thêm dữ liệu khi downstream sẵn sàng.
- Semaphore giới hạn số tác vụ đang thực thi đồng thời.

Backpressure giúp giữ queue và bộ nhớ trong giới hạn, nhưng cần tránh làm nghẽn các luồng điều phối hoặc tạo deadlock vòng.

### 11.2. Admission control

Admission control quyết định có nhận công việc mới hay không dựa trên tài nguyên và mức tải hiện tại. Hệ thống có thể:

- Chỉ nhận khi còn slot.
- Giới hạn request đồng thời theo tenant hoặc loại công việc.
- Từ chối sớm nếu deadline không còn khả thi.
- Dành quota cho tác vụ quan trọng.

### 11.3. Load shedding

Load shedding chủ động loại bỏ hoặc từ chối một phần công việc khi quá tải để bảo vệ hệ thống và duy trì chất lượng cho phần công việc còn lại.

Ví dụ:

- Từ chối request mới với mã quá tải có thể retry sau.
- Bỏ tác vụ nền có thể chạy lại.
- Giảm chất lượng xử lý hoặc bỏ bước không thiết yếu.
- Giới hạn retry và dùng exponential backoff có jitter.

Load shedding cần dựa trên mức quan trọng của công việc và hợp đồng với client. Không nên âm thầm bỏ công việc đã được xác nhận nhận xử lý nếu không có cơ chế khôi phục.

## 12. Hàng đợi: giới hạn, tuổi task và công bằng

Queue depth đơn lẻ không đủ để đánh giá tình trạng. Một queue có 100 task nhưng mỗi task chờ 1 ms khác hoàn toàn queue có 100 task đã chờ 30 giây.

### 12.1. Queue age

Theo dõi tuổi của task lâu nhất hoặc phân vị thời gian chờ giúp phát hiện công việc bị bỏ đói. Một hệ thống có throughput ổn định vẫn có thể có một nhóm task chờ rất lâu do priority hoặc head-of-line blocking.

### 12.2. Head-of-line blocking

Nếu task đầu queue cần một tài nguyên đang bận, các task sau dù có thể chạy ngay vẫn bị giữ lại trong hàng đợi FIFO. Một số hệ thống dùng queue theo loại tài nguyên, priority queue hoặc nhiều partition để giảm vấn đề, nhưng có thể làm thứ tự hoàn tất khác thứ tự nhận.

### 12.3. Fairness theo tenant

Một client gửi nhiều công việc có thể chiếm hết worker và queue. Có thể dùng quota, weighted fair queueing hoặc giới hạn đồng thời theo tenant để tránh một nguồn tải lấn át các nguồn khác.

## 13. Đo lường để phân biệt bottleneck

Muốn chẩn đoán đúng, cần quan sát cả OS scheduler và runtime scheduler.

| Chỉ số | Tầng | Dấu hiệu cần chú ý |
|---|---|---|
| CPU utilization theo core | OS/host | CPU bão hòa hay chỉ một số core bận |
| Runnable thread count | OS | Số thread chờ CPU |
| Run queue latency | OS | Thread chờ bao lâu mới được cấp CPU |
| Context switches | OS | Tần suất chuyển ngữ cảnh |
| Thread count và stack footprint | OS/process | Tăng thread bất thường hoặc tốn bộ nhớ |
| Worker active/blocked/idle | Runtime | Pool đang xử lý hay bị chiếm bởi thao tác chờ |
| Queue depth và queue age | Runtime | Công việc tích tụ và chờ lâu |
| Task scheduling delay | Runtime | Thời gian task chờ trước khi worker bắt đầu |
| Lock wait/hold time | Runtime/application | Tranh chấp và critical section quá dài |
| I/O latency và dependency saturation | Dịch vụ phụ thuộc | Worker bị chờ do hệ thống bên ngoài |
| CPU throttling/quota events | Container/host | Workload bị giới hạn CPU |

### 13.1. Ma trận chẩn đoán nhanh

| CPU | Run queue | Pool queue | Worker state | Khả năng chính |
|---|---|---|---|---|
| Cao | Dài | Tăng | Đang chạy CPU | CPU saturation/oversubscription |
| Thấp | Ngắn | Tăng | Đa số blocked | Thread-pool starvation hoặc dependency chậm |
| Thấp | Ngắn | Tăng | Đa số idle | Scheduler/executor không dispatch, queue partition hoặc tín hiệu đánh thức lỗi |
| Cao | Ngắn/vừa | Tăng | Có worker chạy dài | Task CPU dài, pool nhỏ hoặc một số worker bị chiếm |
| Thấp | Ngắn | Không tăng | Task latency cao | Chờ I/O, lock, quota, network hoặc xử lý ngoài pool |

Ma trận chỉ định hướng. Cần xác minh bằng trace, thread dump, log và số liệu theo thời gian; một snapshot đơn lẻ có thể bỏ lỡ nguyên nhân.

### 13.2. Đo theo phân vị

Latency trung bình có thể che giấu một nhóm task chờ rất lâu. Nên quan sát p50, p95, p99 và queue age, đồng thời phân tách:

- Thời gian chờ queue runtime.
- Thời gian chờ CPU ở OS.
- Thời gian thực thi CPU.
- Thời gian block I/O/lock.
- Thời gian chờ dịch vụ phụ thuộc.

Nếu queue delay tăng nhưng execution time ổn định, vấn đề thường nằm ở năng lực dispatch hoặc worker capacity. Nếu execution time tăng, cần xem CPU, lock, cache và phụ thuộc bên ngoài.

## 14. Ví dụ tổng hợp: dịch vụ xử lý ảnh bị quá tải

Một dịch vụ nhận ảnh qua mạng. Mỗi yêu cầu cần đọc ảnh, giải mã, biến đổi CPU và lưu kết quả.

Ban đầu, hệ thống dùng 8 worker cho CPU và một pool riêng cho I/O. Khi lượng request tăng, mỗi worker CPU gọi thư viện xử lý ảnh có parallelism nội bộ 8 thread. Nếu cả 8 worker cùng xử lý, số thread tính toán tiềm năng có thể lên tới 64, chưa kể thread I/O và các thread hệ thống.

### 14.1. Các triệu chứng

- CPU gần bão hòa.
- Context switch tăng.
- Throughput không tăng tương ứng với số worker.
- p99 latency tăng mạnh.
- Queue task và số thread cùng tăng.
- Một số request timeout rồi retry, làm tải tăng thêm.

### 14.2. Điều tra

1. Đếm tổng OS thread, không chỉ số worker của ứng dụng.
2. Profile để xác định thư viện xử lý ảnh có tạo thread nội bộ không.
3. So sánh CPU time hữu ích với context switch và lock wait.
4. Đo queue delay tách khỏi thời gian xử lý ảnh.
5. Kiểm tra retry và arrival rate khi latency tăng.

### 14.3. Hướng điều chỉnh

- Giới hạn parallelism nội bộ của thư viện hoặc phối hợp với pool ứng dụng.
- Đặt giới hạn số tác vụ CPU-bound đang chạy.
- Dùng queue có giới hạn và từ chối/backpressure khi quá tải.
- Giảm retry đồng bộ; dùng backoff và giới hạn số lần thử.
- Đo lại throughput và p99 sau mỗi thay đổi.

Nếu sau khi giảm thread count mà CPU utilization giảm nhẹ nhưng throughput tăng và p99 giảm, đó là dấu hiệu trước đó hệ thống đã tốn quá nhiều tài nguyên cho điều phối. Tuy nhiên, kết luận cuối cần dựa trên phép đo lặp lại với workload đại diện.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Càng nhiều thread càng xử lý được nhiều việc.” | Thread dư có thể làm tăng cạnh tranh CPU, context switch và memory footprint. |
| “Oversubscription luôn đồng nghĩa CPU 100%.” | Thread có thể bị giới hạn quota hoặc bị chờ; cần xem runnable count và CPU thực tế. |
| “CPU thấp nghĩa pool còn khả năng nhận task.” | Tất cả worker có thể đang block và pool đã starvation. |
| “Tăng worker luôn sửa được queue tăng.” | Nếu dependency chậm hoặc CPU đã bão hòa, tăng worker có thể làm tình trạng nặng hơn. |
| “Queue không giới hạn giúp hệ thống chịu tải tốt.” | Nó có thể chỉ trì hoãn biểu hiện quá tải và làm latency/bộ nhớ tăng vô hạn. |
| “Task cha chờ task con trong cùng pool luôn an toàn.” | Có thể chiếm hết worker và khiến task con không bao giờ được chạy. |
| “Một pool lớn giải quyết mọi loại công việc.” | CPU-bound, blocking I/O và tác vụ nền có thể cần ngân sách worker khác nhau. |
| “Context switch càng nhiều càng chứng minh scheduler tốt.” | Chuyển ngữ cảnh cần thiết, nhưng quá nhiều có thể làm giảm thời gian hữu ích. |
| “Thêm thread sẽ giảm thời gian chờ khóa.” | Nếu khóa là bottleneck, thêm thread có thể làm contention tăng. |
| “Queue depth thấp nghĩa latency tốt.” | Task có thể bị block trong worker hoặc chờ dịch vụ ngoài queue. |

## 16. Ghi nhớ và áp dụng

Khi hệ thống chậm trong lúc số thread hoặc task tăng, hãy trả lời sáu câu hỏi:

1. **Đang quá tải ở tầng nào?** CPU, OS run queue, runtime worker pool, queue hay dịch vụ phụ thuộc?
2. **Đơn vị nào đang chờ?** OS thread runnable, worker blocked, task trong queue hay coroutine chờ I/O?
3. **Chi phí nào tăng?** Context switch, lock contention, cache disruption, stack memory hay queue management?
4. **Tải đến có vượt năng lực xử lý không?** So sánh arrival rate, completion rate, queue depth, queue age và latency.
5. **Có tầng parallelism lồng nhau không?** Kiểm tra thread pool của ứng dụng và thư viện phụ thuộc.
6. **Cơ chế bảo vệ tải là gì?** Pool limit, queue bound, backpressure, admission control, timeout và load shedding có được thiết kế không?

**Oversubscription** làm nhiều thread runnable cạnh tranh một lượng CPU hữu hạn. **Thread-pool starvation** làm task không có worker dù CPU có thể còn rảnh. **Queue overload** xảy ra khi công việc đến nhanh hơn khả năng hoàn tất. Ba hiện tượng cần được phân biệt trước khi thay đổi số worker.

Trong **RUNTIME_FUNDAMENTALS**, lập lịch hiệu quả không chỉ là chọn số thread lớn hay nhỏ. Hệ thống cần cân bằng năng lực CPU, worker, queue, thời gian chờ và tài nguyên phụ thuộc; đồng thời giới hạn lượng công việc được nhận để duy trì latency và footprint có kiểm soát. Các nguyên lý này áp dụng cho chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
