# Phân phối công việc, công bằng và tránh bỏ đói

## 1. Vì sao dataflow cần một bộ lập lịch?

Trong **Dataflow Programming**, công việc được mô tả bằng các nút xử lý và quan hệ phụ thuộc giữa chúng. Khi dữ liệu đến, một số nút trở nên sẵn sàng (*ready/enabled*); runtime phải quyết định nút nào được thực thi, trên worker nào và vào thời điểm nào. Đó là nhiệm vụ của **scheduler** (bộ lập lịch).

Ví dụ một pipeline xử lý đơn hàng có các nhánh kiểm tra giá, tồn kho, rủi ro và giao hàng. Một nút chỉ được đưa vào hàng đợi sẵn sàng khi các input cần thiết đã có. Nếu nhiều đơn hàng đến đồng thời, có thể hàng nghìn nút cùng sẵn sàng nhưng số worker và kết nối database có giới hạn. Scheduler cần phân phối công việc sao cho hệ thống dùng tài nguyên hiệu quả, độ trễ có thể dự đoán và một luồng ít tải không bị bỏ quên mãi.

Bài này thuộc chương **Lập lịch** của module **DATAFLOW_PROGRAMMING**. Ta tập trung vào ba vấn đề: phân phối firing/task sẵn sàng đến worker; chia cơ hội hoặc tài nguyên theo một chính sách công bằng; và tránh để công việc đủ điều kiện bị trì hoãn vô hạn. Scheduler quyết định khi nào và ở đâu một công việc được thực thi; hợp đồng dữ liệu, dependency, lỗi và backpressure vẫn phải được quản lý riêng.

Sau bài học, bạn cần có thể phân biệt task sẵn sàng với task đang chạy, chọn thuật toán lập lịch phù hợp, nhận diện starvation, thiết kế fairness theo tenant/actor/key, giới hạn hàng đợi và concurrency, đồng thời biết cách quan sát và kiểm thử hành vi scheduler.

## 2. Từ đồ thị phụ thuộc đến hàng đợi sẵn sàng

Một scheduler dataflow thường tham gia vào vòng đời của một nút như sau:

```mermaid
flowchart TD
    A[Input tokens / dependencies] --> B{Dependencies satisfied?}
    B -->|No| C[WAITING]
    B -->|Yes| D[READY queue]
    D --> E{Capacity and resource available?}
    E -->|No| F[QUEUED / THROTTLED]
    E -->|Yes| G[DISPATCH to worker]
    G --> H[RUNNING]
    H --> I{Execution result}
    I -->|Success| J[Publish outputs]
    I -->|Failure| K[Failure policy / retry]
    J --> A
    K --> L[Failed / retry queue]
```

Một task có thể trải qua các trạng thái:

| Trạng thái | Ý nghĩa | Scheduler có thể làm gì? |
|---|---|---|
| WAITING | Còn thiếu input hoặc dependency | Chờ sự kiện làm task ready |
| READY | Đã đủ điều kiện dữ liệu, chưa được worker nhận | Xếp hàng và chọn thứ tự |
| QUEUED / THROTTLED | Đang chờ capacity hoặc quota | Điều tiết admission/dispatch |
| RUNNING | Worker đang thực thi | Theo dõi thời gian và tài nguyên |
| COMPLETED | Thành công, output đã được công bố theo hợp đồng | Kích hoạt downstream |
| FAILED | Kết thúc lỗi | Áp dụng retry, dead-letter hoặc fail graph |
| CANCELLED | Công việc đã bị hủy theo yêu cầu | Dọn resource và pending state |

**READY** không có nghĩa là CPU đang rảnh, và **RUNNING** không có nghĩa kết quả đã được downstream commit. Việc tách trạng thái giúp phân biệt chờ dữ liệu, chờ scheduler, chờ tài nguyên và thực thi thực tế.

### 2.1. Scheduler và worker pool làm hai việc khác nhau

- **Scheduler** quyết định task nào được chọn tiếp theo.
- **Executor/worker pool** cung cấp thread hoặc process để thực thi task đã được dispatch.
- **Admission control** quyết định có nhận thêm công việc vào hệ thống hay phải từ chối/điều tiết.
- **Backpressure** truyền tín hiệu về khả năng tiếp nhận từ downstream để upstream giảm tốc hoặc giữ dữ liệu trong giới hạn.

Một hàng đợi FIFO không phải lúc nào cũng là một scheduler hoàn chỉnh. Nó chỉ quy định thứ tự lấy phần tử; còn fairness giữa tenant, giới hạn concurrency, ưu tiên, deadline và retry cần chính sách bổ sung.

### 2.2. Scheduler có thể làm việc ở nhiều cấp

Trong một hệ thống lớn có thể tồn tại nhiều bộ lập lịch:

1. Scheduler của graph chọn actor/firing đủ điều kiện.
2. Scheduler của runtime chọn worker hoặc executor.
3. Scheduler của hệ điều hành phân phối CPU time cho thread/process.
4. Scheduler của broker hoặc cluster phân phối partition cho consumer.

Các cấp này có mục tiêu khác nhau. Một graph scheduler chọn đúng actor nhưng thread pool bị bão hòa vẫn khiến task chờ lâu. Một broker phân phối partition đều nhưng một partition chứa key nóng vẫn có thể làm worker lệch tải.

## 3. Static scheduling và dynamic scheduling

### 3.1. Static scheduling

Với mô hình có rates biết trước như **Synchronous Dataflow (SDF)**, có thể tính repetition vector và xây lịch firing trước khi chạy. Một lịch tĩnh có thể được kiểm tra về khả năng thực thi, thứ tự firing và dung lượng buffer.

Ví dụ một chu kỳ có thể được lập thành:

```text
A, A, B, C, A, B, C
```

Ưu điểm:

- Giảm chi phí quyết định scheduler tại runtime.
- Có thể tính trước buffer cần thiết và vị trí firing.
- Dễ kiểm tra lịch cho graph có hành vi cố định.
- Phù hợp hệ thống nhúng, xử lý tín hiệu hoặc pipeline có chu kỳ rõ.

Giới hạn:

- Khó thích nghi khi tải hoặc thời gian thực thi thay đổi.
- Một task chậm có thể ảnh hưởng phần lịch phụ thuộc phía sau.
- Sự kiện đến bất ngờ hoặc rate phụ thuộc payload không phù hợp với giả định SDF cổ điển.
- Lịch tối ưu cho một cấu hình worker có thể không còn tốt khi tài nguyên thay đổi.

### 3.2. Dynamic scheduling

Trong dynamic scheduling, runtime quyết định task tiếp theo dựa trên trạng thái hiện tại: dependency đã đủ chưa, queue dài bao nhiêu, worker nào rảnh, deadline nào gần, tenant nào đang được cấp ít tài nguyên.

Ví dụ:

```text
Ready queue at T0: [A1, B1, C1, A2, B2]
Worker 1 takes A1
Worker 2 takes B1
Worker 3 takes C1
A2 and B2 remain queued
```

Ưu điểm là thích ứng với dữ liệu và tải thực tế. Đổi lại, runtime cần đồng bộ queue, xử lý race, giới hạn bộ nhớ và đo lường chính sách. Dynamic scheduling cũng có thể tạo hành vi khó tái lập nếu thứ tự task phụ thuộc thời điểm hoàn tất.

### 3.3. Hybrid scheduling

Nhiều hệ thống dùng lịch tĩnh trong một stage và lịch động ở ranh giới giữa các stage. Ví dụ, một worker chạy chuỗi phép biến đổi cố định cho mỗi batch, trong khi cluster scheduler phân phối các batch đến worker theo tải hiện tại.

| Đặc điểm | Static | Dynamic | Hybrid |
|---|---|---|---|
| Thời điểm chọn task | Trước khi chạy | Trong runtime | Một phần trước, một phần runtime |
| Thích ứng tải | Thấp | Cao | Theo từng stage |
| Chi phí scheduler runtime | Thấp | Có thể cao hơn | Trung bình |
| Phân tích buffer | Có thể tính trước với giả định cố định | Thường cần giới hạn và quan sát runtime | Kết hợp |
| Tính phù hợp | SDF, pipeline chu kỳ | Event stream, workload biến động | Hệ thống nhiều tầng |

## 4. Các chính sách phân phối công việc phổ biến

Không có một thuật toán tốt nhất cho mọi loại task. Chọn scheduler dựa trên mục tiêu: latency, throughput, deadline, fairness, locality hay thứ tự theo khóa.

### 4.1. FIFO / FCFS

**First-In, First-Out** hoặc **First-Come, First-Served** chọn task theo thứ tự đến. Ưu điểm là đơn giản, dễ giải thích và phù hợp khi mọi task có chi phí tương đương, cùng mức ưu tiên. Nhược điểm là một task dài ở đầu hàng đợi có thể làm các task ngắn phía sau phải chờ lâu (*head-of-line blocking*). FIFO cũng không bảo đảm fairness giữa tenant nếu một tenant đưa vào queue nhiều task hơn các tenant khác.

### 4.2. Shortest Job First (SJF) và Shortest Remaining Time

SJF ưu tiên task có thời gian xử lý dự đoán ngắn hơn; biến thể preemptive chọn task có thời gian còn lại ngắn nhất. SJF có thể giảm thời gian chờ trung bình trong một số mô hình, nhưng cần ước lượng thời gian xử lý; task dài có thể bị trì hoãn liên tục khi task ngắn cứ đến; và không phải runtime dataflow nào cũng có thể preempt một firing đang chạy an toàn.

Có thể dùng SJF trong workload batch có duration dự đoán tốt, nhưng nên kết hợp aging hoặc giới hạn thời gian chờ nếu task dài cũng cần bảo đảm tiến triển.

### 4.3. Priority scheduling

Mỗi task có mức ưu tiên; scheduler chọn task ưu tiên cao trước. Priority hữu ích khi deadline và tầm quan trọng khác nhau. Nhưng nếu task ưu tiên cao liên tục đến, task ưu tiên thấp có thể **starve** (bị bỏ đói). Một queue ưu tiên đơn thuần không có bảo đảm công bằng.

Cần định nghĩa ai được gán priority, priority có thay đổi theo deadline hoặc thời gian chờ không, có quota cho mỗi mức ưu tiên không, task ưu tiên cao có được preempt task đang chạy không và có cơ chế aging để task chờ lâu được nâng dần không.

### 4.4. Round Robin (RR)

Round Robin phân phối cơ hội theo vòng. Mỗi queue/tenant được chọn một lượt, rồi chuyển sang queue tiếp theo nếu vẫn còn việc.

```text
Tenant A: A1, A2, A3
Tenant B: B1, B2
Tenant C: C1

Round Robin: A1, B1, C1, A2, B2, A3
```

RR tránh để một tenant có queue dài chiếm toàn bộ lượt dispatch khi các task có chi phí tương tự. Tuy nhiên, RR cơ bản chia **số lượt**, không chia chính xác CPU time. Nếu một task của A mất 10 giây còn task của B mất 10 mili giây, mỗi tenant một lượt vẫn không công bằng về thời gian tài nguyên.

### 4.5. Weighted Round Robin và Deficit Round Robin

**Weighted Round Robin (WRR)** cấp số lượt theo trọng số. Tenant có weight 2 có thể nhận hai lượt trong một vòng khi tenant weight 1 nhận một lượt.

**Deficit Round Robin (DRR)** phù hợp hơn khi task có kích thước/chi phí khác nhau. Mỗi queue nhận thêm một quantum theo trọng số; task chỉ được dispatch khi chi phí ước tính nằm trong deficit hiện tại. Phần deficit còn dư được giữ lại cho vòng sau.

| Tenant | Weight | Quantum mỗi vòng | Mục tiêu |
|---|---:|---:|---|
| A | 3 | 300 đơn vị | Có tỷ lệ phục vụ cao hơn |
| B | 2 | 200 đơn vị | Mức trung bình |
| C | 1 | 100 đơn vị | Vẫn có cơ hội tiến triển |

WRR/DRR giúp phân phối capacity theo hợp đồng giữa tenant, nhưng cần estimate chi phí hợp lý và giới hạn số task đang chạy. Trọng số là tỷ lệ mục tiêu trong điều kiện có đủ backlog, không phải cam kết latency tuyệt đối.

### 4.6. Work stealing

Trong mô hình **work stealing**, worker có thể lấy task từ queue của worker khác khi queue cục bộ của mình rỗng. Cách này hữu ích cho DAG có nhiều task độc lập hoặc workload phân rã đệ quy.

Ưu điểm:

- Giảm worker nhàn rỗi khi phân phối task ban đầu không đều.
- Có thể giữ task gần worker tạo ra nó để tăng locality.
- Hỗ trợ workload có kích thước nhánh khác nhau.

Giới hạn:

- Work stealing tự nó không bảo đảm fairness giữa tenant hoặc priority.
- Chuyển task có thể mất locality/cache và tăng contention.
- Một task bị block trên I/O có thể giữ worker lâu nếu pool không được thiết kế cho blocking.
- Task có affinity hoặc thứ tự theo key không thể tùy tiện chuyển worker nếu state không được chuyển giao an toàn.

Java **ForkJoinPool** là ví dụ quen thuộc của executor hỗ trợ work stealing cho task phù hợp. Nó không phải một hệ thống fairness đa tenant hoàn chỉnh; không nên suy rằng dùng ForkJoinPool tự động ngăn starvation.

## 5. Công bằng nghĩa là công bằng theo tiêu chí nào?

Công bằng (*fairness*) không chỉ có một định nghĩa. Một scheduler có thể công bằng theo số lượt nhưng không công bằng theo thời gian CPU; công bằng giữa tenant nhưng không công bằng giữa từng request trong một tenant.

| Tiêu chí | Câu hỏi | Ví dụ |
|---|---|---|
| Per-task fairness | Mỗi task có cơ hội được dispatch không? | Không để task cũ chờ mãi |
| Per-tenant fairness | Tenant nào cũng nhận được phần capacity hợp lý? | A không chiếm hết worker của B |
| Per-key fairness | Một key nóng có lấn át các key khác? | Account A không chặn account B |
| Resource fairness | CPU, memory, connection được chia thế nào? | Một nhánh không dùng hết connection pool |
| Deadline fairness | Task gần deadline có được ưu tiên hợp lý? | Request interactive trước batch dài |
| Priority fairness | Task thấp ưu tiên có cơ hội tiến triển không? | Aging hoặc quota |

### 5.1. Throughput và fairness có thể xung đột

Nếu luôn chọn task có thời gian xử lý ngắn nhất, throughput có thể tốt và thời gian chờ trung bình giảm, nhưng task dài dễ bị đẩy lùi. Nếu chia đều từng lượt cho tất cả tenant, worker có thể chuyển queue nhiều hơn và giảm locality. Nếu ưu tiên deadline gần nhất, batch có thể bị chậm.

Không nên tuyên bố một scheduler “công bằng” mà không nêu đơn vị được chia (task, byte, CPU time, request, tenant), cửa sổ đo fairness, điều kiện tải, giới hạn tài nguyên và thời gian task, cùng mức sai lệch có thể chấp nhận.

### 5.2. Fairness có trọng số

Nếu tenant A có weight 2 và tenant B có weight 1, mục tiêu có thể là A nhận xấp xỉ hai phần capacity so với B khi cả hai liên tục có việc. Tỷ lệ này chỉ có ý nghĩa khi đo cùng loại tài nguyên, ví dụ số đơn vị công việc đã xử lý hoặc CPU time. Đếm số task có thể gây sai lệch nếu task khác nhau rất nhiều về chi phí.

## 6. Starvation: khi task luôn bị trì hoãn

**Starvation** xảy ra khi một task đủ điều kiện chạy nhưng liên tục không được cấp cơ hội vì chính sách scheduler hoặc thiếu tài nguyên. Nó khác deadlock: trong starvation, hệ thống vẫn tiến triển và các task khác vẫn chạy.

Ví dụ priority queue:

```text
t0: Low-1 enters queue
t1: High-1 arrives -> selected
t2: High-2 arrives -> selected
t3: High-3 arrives -> selected
...
Low-1 remains READY indefinitely
```

Một số nguyên nhân:

- Task ưu tiên thấp bị task ưu tiên cao liên tục vượt qua.
- Tenant có backlog lớn luôn được chọn vì scheduler dùng FIFO toàn cục.
- Một key nóng giữ phần lớn partition/worker.
- Scheduler chọn task ngắn liên tục, task dài không được phục vụ.
- Worker bị block hoặc giữ connection lâu, làm task khác không có tài nguyên.
- Retry queue được ưu tiên quá cao, khiến task mới không có cơ hội.
- Một nhánh upstream liên tục tạo việc cho nhánh khác nhưng downstream thiếu capacity.

### 6.1. Starvation, deadlock và overload

| Hiện tượng | Hệ thống còn tiến triển? | Dấu hiệu |
|---|---|---|
| Deadlock | Không có firing liên quan nào tiến triển | Các task phụ thuộc chờ lẫn nhau |
| Starvation | Có task khác chạy, một nhóm task chờ quá lâu | READY age của một queue tăng liên tục |
| Overload | Nhu cầu vượt capacity trong thời gian kéo dài | Queue, latency và rejection tăng |
| Head-of-line blocking | Task đầu queue chậm làm các task sau chờ | Một queue có task lâu ở đầu |
| Resource leak | Capacity mất dần do resource không được giải phóng | In-flight/connection không giảm |

Một hệ thống quá tải có thể dẫn đến starvation, nhưng hai khái niệm không đồng nhất. Nếu tổng lượng công việc đến luôn vượt năng lực xử lý, không scheduler nào có thể bảo đảm mọi task hoàn thành đúng hạn mà không từ chối, giảm tải hoặc tăng capacity.

## 7. Các kỹ thuật tránh bỏ đói

### 7.1. Aging: tăng ưu tiên theo thời gian chờ

Aging nâng mức ưu tiên của task khi nó chờ lâu. Một công thức minh họa:

\[
priority_{effective}=priority_{base}+\alpha \times waitingTime
\]

Trong đó \(\alpha\) là tốc độ tăng ưu tiên. Khi thời gian chờ đủ lớn, task ưu tiên thấp có thể vượt task mới ưu tiên cao.

Công thức chỉ là mô hình khái niệm; hệ thống thật cần tránh tràn số, xác định đơn vị thời gian, giới hạn ưu tiên và xử lý deadline. Aging không thể bảo đảm hoàn tất nếu worker không có capacity hoặc task không bao giờ trở nên executable.

### 7.2. Round Robin giữa các queue

Thay vì một FIFO toàn cục, tạo một queue cho mỗi tenant hoặc nhóm công việc. Mỗi lượt lấy một task từ queue tiếp theo còn dữ liệu. Điều này ngăn tenant có nhiều task chiếm toàn bộ lượt dispatch. Nếu task có chi phí khác nhau, kết hợp WRR/DRR hoặc giới hạn thời gian thực thi.

### 7.3. Quota và admission control

Giới hạn số task in-flight, số connection và tốc độ nhận của mỗi tenant. Một tenant gửi lượng việc quá lớn sẽ bị điều tiết hoặc từ chối sớm thay vì chiếm hết bộ nhớ.

Quota có thể theo:

- Số request/giây.
- Số task đang chạy.
- Số token/byte đang giữ trong queue.
- CPU time hoặc chi phí ước tính.
- Số connection đến một dependency.

Quota cần phối hợp với fairness: giới hạn quá thấp có thể khiến tài nguyên rỗi trong khi tenant khác có backlog; giới hạn quá cao có thể cho một tenant chiếm hết capacity.

### 7.4. Aging kết hợp priority và deadline

Một task có deadline gần có thể được ưu tiên, nhưng task không có deadline hoặc có deadline xa cũng cần cơ hội. Một policy có thể kết hợp base priority theo loại công việc, aging theo thời gian chờ, deadline urgency, tenant weight và giới hạn quota/concurrency.

Không nên cộng các giá trị tùy tiện rồi gọi đó là fairness. Cần mô tả rõ trade-off, giới hạn và thứ tự ưu tiên khi hai chính sách xung đột.

### 7.5. Giới hạn thời gian chiếm worker

Task CPU dài có thể được chia thành các bước nhỏ có checkpoint/yield nếu thuật toán cho phép. Task I/O cần timeout và API bất đồng bộ để không giữ thread chờ lâu. Preemption chỉ an toàn nếu actor có thể dừng ở một điểm nhất quán; không thể tùy tiện ngắt một firing đang cập nhật state.

## 8. Công bằng khi dataflow có thứ tự theo khóa

Một pipeline có thể yêu cầu các sự kiện của cùng một key được xử lý tuần tự, trong khi các key khác chạy song song.

Ví dụ:

```text
Account A: A1 -> A2 -> A3   (preserve order)
Account B: B1 -> B2         (preserve order)
Account C: C1               (independent)
```

Scheduler có thể phân phối queue theo key, nhưng phải giữ invariant:

- Không chạy đồng thời hai firing của cùng key nếu state của key không thread-safe hoặc nghiệp vụ yêu cầu thứ tự.
- Cho phép key khác chạy song song.
- Không để một key nóng chiếm mọi worker.
- Khi key chuyển partition/worker, chuyển state và đảm bảo fencing để worker cũ không tiếp tục ghi.
- Dùng sequence/version để phát hiện sự kiện thiếu hoặc đến sai thứ tự.

### 8.1. Key nóng và công bằng phân vùng

Nếu hash accountId vào 8 partition, một tài khoản có lượng event lớn có thể chiếm phần lớn công việc của một partition. Các partition khác rỗi nhưng partition nóng vẫn backlog.

Các giải pháp phụ thuộc nghiệp vụ:

- Tăng partition count nếu phân phối hash tổng thể đang không đủ.
- Tách key nóng thành sub-key chỉ khi có thể tổng hợp kết quả mà không phá thứ tự/state.
- Ưu tiên giới hạn nguồn tạo tải cho key đó.
- Dùng worker riêng cho key nóng nếu cần isolation.
- Tách read-heavy và write-ordered path.

Không được chia một key thành nhiều sub-key tùy tiện nếu các phép cập nhật phụ thuộc thứ tự. Với số dư tài khoản hoặc state machine đơn hàng, giữ đúng thứ tự có thể quan trọng hơn throughput.

## 9. Backpressure và scheduler fairness

Backpressure là cơ chế điều tiết khi downstream không thể tiếp nhận thêm dữ liệu. Fair scheduling quyết định **ai nhận phần capacity đang có**. Hai cơ chế bổ sung nhau.

```mermaid
flowchart LR
    P1[Producer A] --> Q1[Queue A]
    P2[Producer B] --> Q2[Queue B]
    P3[Producer C] --> Q3[Queue C]
    Q1 --> S[Fair scheduler]
    Q2 --> S
    Q3 --> S
    S --> W[Bounded worker pool]
    W --> D[Downstream demand]
    D -. Capacity / demand feedback .-> S
```

Nếu downstream demand bằng 0 hoặc worker pool đã đầy, scheduler phải giảm dispatch. Fairness không có nghĩa cứ luân phiên dispatch dù không có capacity; nó có nghĩa khi capacity trở lại, chính sách không để một queue liên tục bị bỏ qua.

### 9.1. Buffer hữu hạn là điều kiện quan trọng

Nếu mọi queue không giới hạn, scheduler công bằng vẫn có thể dẫn đến hết bộ nhớ khi tốc độ đến lớn hơn tốc độ xử lý. Cần đặt giới hạn theo số task hoặc byte, và xác định hành vi khi đầy:

- Block producer nếu giao thức cho phép.
- Trả tín hiệu backpressure.
- Từ chối task mới với lỗi/quota rõ ràng.
- Persist vào queue bền vững.
- Drop/sample chỉ với dữ liệu được phép mất.

Không drop âm thầm các sự kiện có ý nghĩa giao dịch hoặc audit.

### 9.2. Fairness giữa các subscriber khác tốc độ

Một publisher broadcast sang nhiều subscriber có thể có một subscriber chậm. Nếu buffer riêng cho subscriber đó đầy, hệ thống cần policy: làm chậm nguồn chung, giới hạn/drop nhánh đó, tách nhánh qua broker hoặc hủy subscription theo hợp đồng. Nếu mọi nhánh đều chia sẻ một queue không giới hạn, subscriber chậm có thể làm cạn bộ nhớ toàn pipeline.

## 10. Java 17: dispatcher Round Robin theo tenant

Ví dụ sau minh họa một hàng đợi công bằng theo lượt giữa các tenant. Mỗi tenant có một FIFO riêng; scheduler lấy một task từ tenant kế tiếp rồi đưa tenant đó về cuối vòng nếu vẫn còn việc.

Đây là **dispatcher tuần tự minh họa**, chưa phải executor đa luồng hoàn chỉnh. Nó làm rõ chính sách lựa chọn task; việc thực thi task thật cần thêm worker pool, giới hạn in-flight, xử lý lỗi và backpressure.

```java
import java.util.ArrayDeque;
import java.util.LinkedHashMap;
import java.util.Map;

public class FairRoundRobinDemo {
    static final class FairTaskQueue {
        private final int maxQueuedPerTenant;
        private final Map<String, ArrayDeque<String>> queues =
            new LinkedHashMap<>();
        private final ArrayDeque<String> activeTenants =
            new ArrayDeque<>();

        FairTaskQueue(int maxQueuedPerTenant) {
            if (maxQueuedPerTenant <= 0) {
                throw new IllegalArgumentException("Capacity must be positive");
            }
            this.maxQueuedPerTenant = maxQueuedPerTenant;
        }

        // Returns false when this tenant has reached its queue limit.
        synchronized boolean submit(String tenant, String taskId) {
            ArrayDeque<String> queue =
                queues.computeIfAbsent(tenant, ignored -> new ArrayDeque<>());

            if (queue.size() >= maxQueuedPerTenant) {
                return false;
            }

            boolean wasEmpty = queue.isEmpty();
            queue.addLast(taskId);

            if (wasEmpty) {
                activeTenants.addLast(tenant);
            }
            return true;
        }

        // Returns null when no task is waiting.
        synchronized String next() {
            String tenant = activeTenants.pollFirst();
            if (tenant == null) {
                return null;
            }

            ArrayDeque<String> queue = queues.get(tenant);
            String task = queue.removeFirst();

            if (!queue.isEmpty()) {
                activeTenants.addLast(tenant);
            } else {
                queues.remove(tenant);
            }

            return tenant + ":" + task;
        }

        synchronized boolean isEmpty() {
            return activeTenants.isEmpty();
        }
    }

    public static void main(String[] args) {
        FairTaskQueue scheduler = new FairTaskQueue(10);

        scheduler.submit("A", "A1");
        scheduler.submit("A", "A2");
        scheduler.submit("A", "A3");
        scheduler.submit("B", "B1");
        scheduler.submit("B", "B2");
        scheduler.submit("C", "C1");

        while (!scheduler.isEmpty()) {
            System.out.println(scheduler.next());
        }
    }
}
```

Lưu thành **FairRoundRobinDemo.java**, biên dịch bằng **javac FairRoundRobinDemo.java** và chạy **java FairRoundRobinDemo** với Java 17 trở lên.

Kết quả:

```text
A:A1
B:B1
C:C1
A:A2
B:B2
A:A3
```

### 10.1. Phân tích giới hạn của ví dụ

- Mỗi tenant có tối đa **maxQueuedPerTenant** task đang chờ. **submit** trả **false** khi queue tenant đầy để caller có thể áp dụng backpressure hoặc từ chối.
- Một tenant có nhiều task sẽ được đưa lại cuối vòng sau mỗi lượt, vì vậy không chiếm hết các lượt dispatch.
- Khi queue tenant rỗng, tenant được bỏ khỏi vòng; nếu có task mới sau đó, tenant được thêm lại.
- Tất cả thao tác được **synchronized** để cấu trúc queue nhất quán trong ví dụ. Lock này đơn giản nhưng có thể trở thành bottleneck ở throughput cao.
- Scheduler chia lượt task, không chia CPU time. Một task chạy lâu vẫn có thể giữ worker lâu sau khi được dispatch.
- Mã không có retry, deadline, cancellation, tenant weight hoặc nhiều worker. Đó là các phần cần bổ sung cho một runtime production.

### 10.2. Mở rộng sang weighted scheduling

Có thể lưu **weight** cho từng tenant và đưa tenant vào vòng nhiều lượt theo weight. Tuy nhiên, lặp tenant nhiều lần sẽ tạo thêm entry hoặc cần bộ đếm quota theo vòng. Với task có cost khác nhau, DRR thường biểu đạt mục tiêu phân phối tài nguyên tốt hơn việc chỉ lặp số lượt.

Khi mở rộng, hãy giữ một invariant: mỗi queue đang có task phải có một đại diện trong cấu trúc scheduler đúng một lần (hoặc một trạng thái quota được định nghĩa rõ). Tránh thêm tenant trùng vào vòng khiến một queue nhận nhiều lượt hơn dự kiến.

## 11. Java và executor: chọn worker pool phù hợp

Java cung cấp các abstraction để thực thi task, nhưng bản thân **ExecutorService** không định nghĩa fairness đa tenant.

| API | Hành vi chính | Phù hợp |
|---|---|---|
| **Executors.newFixedThreadPool(n)** | Pool cố định, queue mặc định không giới hạn | Ví dụ đơn giản; cần cân nhắc backlog |
| **ThreadPoolExecutor** | Cấu hình core/max threads, queue và rejection policy | Server cần giới hạn tài nguyên rõ |
| **ForkJoinPool** | Work stealing cho task chia nhỏ phù hợp | CPU-bound fork/join |
| **CompletableFuture** | Kết hợp các stage bất đồng bộ | DAG task có dependency |
| **Flow** | Giao thức publisher/subscriber có demand | Stream có backpressure |

Một số nguyên tắc:

- CPU-bound task thường cần pool gắn với số core và mức song song mong muốn.
- I/O-bound task nên dùng API bất đồng bộ hoặc pool được thiết kế riêng cho blocking.
- Tránh chạy blocking I/O dài trong common **ForkJoinPool** nếu điều đó có thể chiếm worker cho các stage khác.
- Chọn bounded queue và rejection policy phù hợp; fixed thread pool mặc định không có giới hạn queue.
- Tách pool theo dependency hoặc workload để một nhánh chậm không làm nghẽn mọi nhánh.

### 11.1. CompletableFuture không tự bảo đảm fairness

**CompletableFuture.supplyAsync** mặc định thường dùng common pool nếu không truyền executor. Việc tạo nhiều future không đồng nghĩa hệ thống đã có giới hạn in-flight, fair queue hoặc tenant quota. Với dịch vụ thật, truyền executor được cấu hình rõ và đặt admission control trước khi tạo quá nhiều task.

**thenApply/thenCompose** có thể chạy tiếp trên thread hoàn tất stage trước nếu dùng biến thể không async; điều này ảnh hưởng thread nào thực hiện callback. Dùng **thenApplyAsync** với executor cụ thể khi cần chuyển stage sang pool khác, nhưng không biến việc thêm Async thành giải pháp fairness tự động.

## 12. Ưu tiên, deadline và aging trong thực tế

Một hệ thống tương tác thường có nhiều loại công việc:

| Workload | Đặc tính | Chính sách gợi ý |
|---|---|---|
| Request tương tác | Cần latency thấp | Deadline/priority cao, giới hạn quota |
| Giao dịch ghi | Cần thứ tự và độ bền | Per-key ordering, idempotency, không drop |
| Batch analytics | Có thể chạy chậm hơn | Pool riêng, quota thấp hơn |
| Retry | Cần tránh khuếch đại lỗi | Retry budget, backoff, giới hạn concurrency |
| Background cleanup | Có thể trì hoãn | Priority thấp nhưng có aging |
| Reconciliation | Cần hoàn thành theo chu kỳ | Deadline theo batch, capacity dành riêng |

Priority nên là thuộc tính do hệ thống tin cậy gán dựa trên loại request, SLA hoặc deadline đã xác thực. Nếu client tự đặt priority tùy ý, mọi request có thể tự khai là khẩn cấp và phá vỡ chính sách.

### 12.1. Aging và deadline có thể mâu thuẫn

Một task cũ có thể đã chờ lâu nhưng deadline của task mới lại gần hơn. Scheduler cần quy tắc phân xử: deadline cứng, aging có trần, quota theo priority hoặc dành một phần capacity cho background work.

Không có thuật toán nào vừa bảo đảm deadline cho mọi task khi tải vượt capacity vừa bảo đảm mọi task đều hoàn thành. Cần từ chối sớm hoặc giảm admission khi hệ thống không thể đáp ứng.

### 12.2. Retry queue không được lấn át queue mới

Nếu retry luôn có priority cao hơn task mới, một dependency lỗi có thể khiến hàng đợi retry tăng nhanh và chiếm hết worker. Dùng exponential backoff có jitter, retry budget, circuit breaker và quota riêng cho retry. Khi dependency phục hồi, tránh để một đợt retry đồng loạt tạo thêm tải đột biến.

## 13. Quan sát fairness và starvation

Không thể đánh giá fairness chỉ bằng tổng throughput. Cần đo theo queue/tenant và theo khoảng thời gian.

| Metric gợi ý | Ý nghĩa |
|---|---|
| scheduler_ready_tasks{queue} | Số task đang chờ |
| scheduler_oldest_ready_seconds{queue} | Tuổi của task chờ lâu nhất |
| scheduler_dispatch_total{queue} | Số task đã được dispatch |
| scheduler_wait_seconds{queue} | Thời gian chờ trước khi chạy |
| scheduler_running_tasks{pool} | Số task đang chạy |
| scheduler_rejected_total{queue,reason} | Task bị từ chối do quota/capacity |
| scheduler_queue_bytes{queue} | Dung lượng queue theo byte |
| scheduler_task_duration_seconds{stage} | Thời gian thực thi |
| scheduler_retry_total{stage} | Số lần retry |
| scheduler_deadline_missed_total{class} | Số task trễ deadline |

Các metric cần dùng label có cardinality được kiểm soát. Không gắn requestId, userId hoặc accountId làm label phổ biến; dùng log/tracing có kiểm soát để tra một task cụ thể.

### 13.1. Dấu hiệu của starvation

- Một queue có task chờ lâu nhất tăng liên tục trong khi các queue khác vẫn được dispatch.
- Một nhóm priority thấp có wait time tăng dù throughput toàn hệ thống cao.
- Tenant có backlog nhưng share dispatch thấp hơn nhiều so với weight trong thời gian dài.
- Một partition/key nóng có lag tăng trong khi các partition khác rảnh.
- Retry queue được xử lý nhiều hơn task mới trong thời gian dependency vẫn lỗi.

Để phân biệt starvation với overload, so sánh tổng arrival rate với service rate. Nếu toàn hệ thống nhận nhiều việc hơn năng lực xử lý, queue của mọi nhóm có thể tăng; nếu một queue bị bỏ qua dù các queue khác được phục vụ, vấn đề có thể nằm ở fairness hoặc policy.

### 13.2. Đo fairness theo share tài nguyên

Với tenant có weight \(w_i\), một mục tiêu đơn giản trong giai đoạn mọi tenant đều có backlog là:

\[
share_i \approx \frac{w_i}{\sum_j w_j}
\]

Share nên đo theo đơn vị tài nguyên phù hợp (CPU time, byte xử lý, token hoặc cost estimate), không nhất thiết theo số task. So sánh theo cửa sổ đủ dài để giảm nhiễu do task ngắn/dài và queue rỗng.

## 14. Kiểm thử scheduler

| Kịch bản | Thiết lập | Điều cần chứng minh |
|---|---|---|
| Một queue | Chỉ một tenant có task | Task được xử lý theo FIFO của queue |
| Nhiều queue | A nhiều task, B/C ít task | RR không để A chiếm mọi lượt |
| Queue rỗng rồi có task mới | Tenant rời vòng rồi submit lại | Tenant được thêm lại đúng một lần |
| Queue đầy | Submit vượt capacity | Caller nhận tín hiệu từ chối/backpressure |
| Task dài và ngắn | Duration khác nhau | Phân biệt fairness theo lượt với fairness theo thời gian |
| Priority liên tục | High task đến liên tục, Low task chờ | Aging/quota cho Low cơ hội |
| Retry storm | Dependency lỗi, nhiều retry | Retry không chiếm toàn bộ pool |
| Hot key | Một key có backlog lớn | Key khác vẫn có cơ hội nếu policy cho phép |
| Worker saturation | Tất cả worker đang chạy | Ready queue bị giới hạn, không tăng vô hạn |
| Cancellation | Task bị hủy khi queued/running | Queue và resource được dọn theo hợp đồng |
| Shutdown | Có task đang chờ và đang chạy | Drain hoặc từ chối rõ ràng, không mất trạng thái âm thầm |
| Work stealing | Queue cục bộ lệch tải | Worker rỗi có thể hỗ trợ mà không phá key affinity |

### 14.1. Kiểm tra fairness cần nhiều hơn một lần chạy

Một lần chạy với vài task không đủ chứng minh fairness. Nên kiểm thử với:

- Nhiều tenant có backlog liên tục.
- Task có duration/cost khác nhau.
- Tenant xuất hiện và biến mất theo thời gian.
- Queue đầy và producer bị điều tiết.
- Một dependency chậm hoặc lỗi.
- Tải tăng vượt capacity và sau đó giảm xuống.

Đo wait time phân vị (p50/p95/p99), share dispatch, oldest-ready age và rejection. Nếu scheduler có weight, so sánh share tài nguyên thực tế với mục tiêu trong điều kiện workload đáp ứng giả định.

## 15. Các lỗi thiết kế thường gặp

**Một FIFO toàn cục cho mọi tenant.** Tenant gửi nhiều task có thể chiếm hầu hết vị trí queue. Dùng queue theo nhóm và chính sách chia lượt/cost.

**Priority không có aging hoặc quota.** Task ưu tiên thấp có thể chờ vô hạn khi việc ưu tiên cao liên tục đến.

**Đếm task thay cho tài nguyên.** Mỗi tenant một task không công bằng nếu task có cost rất khác nhau.

**Dùng work stealing như giải pháp fairness.** Work stealing cân bằng worker, không tự định nghĩa quota giữa tenant hoặc priority.

**Queue không giới hạn.** Scheduler vẫn có thể công bằng trong cách lấy task nhưng hệ thống hết bộ nhớ trước khi xử lý kịp.

**Retry có priority tuyệt đối.** Retry storm có thể chặn task mới và làm dependency yếu hơn.

**Giữ worker cho I/O blocking lâu.** Worker pool bị cạn khiến task sẵn sàng khác không thể chạy.

**Chia key làm mất thứ tự.** Tăng parallelism bằng cách chia một stateful key có thể làm sai kết quả nghiệp vụ.

**Không đo oldest-ready age.** Throughput cao che giấu một nhóm task bị bỏ đói.

**Coi cancellation là preemption.** Hủy task đang chạy có thể không dừng công việc hoặc rollback side effect.

## 16. Bài thực hành: xây scheduler công bằng cho pipeline đa tenant

### Yêu cầu

Một pipeline nhận task từ ba tenant A, B và C. Mỗi tenant có queue riêng; hệ thống có hai worker và giới hạn tối đa 100 task chờ cho mỗi tenant. Tenant A có weight 2, B có weight 1, C có weight 1. Task có trường estimatedCost, deadline và key.

### Các bước triển khai

1. Tạo queue hữu hạn riêng cho mỗi tenant.
2. Triển khai Round Robin cơ bản và xác nhận một task mỗi queue trong mỗi lượt.
3. Thêm weight để A có share dispatch lớn hơn B/C khi cả ba đều có backlog.
4. Thử DRR nếu estimatedCost khác nhau đáng kể.
5. Giữ thứ tự cho cùng key, cho phép các key khác nhau chạy song song.
6. Thêm aging hoặc quota để task priority thấp không bị bỏ đói.
7. Thêm retry budget và queue riêng cho retry.
8. Đo wait time, oldest-ready age, dispatch share và rejection.
9. Kiểm thử tải vượt capacity, cancellation và graceful shutdown.

### Tiêu chí nghiệm thu

- Queue có giới hạn và submit vượt giới hạn được xử lý rõ ràng.
- Mọi tenant có backlog liên tục đều nhận được cơ hội dispatch theo policy.
- Weight được đo theo đơn vị tài nguyên đã định nghĩa.
- Task cùng key giữ đúng thứ tự nếu hợp đồng yêu cầu.
- Retry không lấn át hoàn toàn task mới.
- Worker rỗi có thể nhận task phù hợp mà không vi phạm affinity.
- Có metric nhận diện queue bị starvation hoặc overload.
- Hủy và shutdown không làm mất trạng thái task âm thầm.

## 17. Checklist trước khi đưa scheduler vào production

1. **Readiness:** điều kiện nào làm task trở nên READY; dependency và token đã đủ chưa?
2. **Policy:** FIFO, priority, RR, WRR/DRR, work stealing hay lịch tĩnh; vì sao phù hợp?
3. **Fairness unit:** chia theo task, tenant, key, CPU time, byte hay cost?
4. **Starvation:** task ưu tiên thấp và queue nhỏ có cơ chế aging/quota không?
5. **Capacity:** worker, queue, buffer, connection và in-flight có giới hạn không?
6. **Backpressure:** producer phản ứng ra sao khi downstream hoặc worker pool đầy?
7. **Ordering:** có yêu cầu tuần tự theo key/partition; scheduler giữ invariant thế nào?
8. **Blocking:** task CPU-bound và I/O-bound có pool phù hợp không?
9. **Retry/deadline:** retry budget, backoff, deadline và queue ưu tiên đã rõ chưa?
10. **Cancellation:** queued/running task được hủy và cleanup thế nào?
11. **Observability:** có oldest-ready age, wait time, dispatch share, rejection và task duration không?
12. **Recovery:** task đã dispatch nhưng worker chết được phục hồi/idempotent ra sao?

Phân phối công việc hiệu quả không chỉ là làm cho worker luôn bận. Scheduler cần chọn đúng task sẵn sàng, chia cơ hội theo một đơn vị fairness có ý nghĩa và giữ queue trong giới hạn tài nguyên. Khi kết hợp policy phù hợp với backpressure, quota, aging và quan sát oldest-ready age, pipeline dataflow có thể tận dụng song song mà vẫn tránh để một tenant, key hoặc nhóm ưu tiên chiếm hết cơ hội thực thi.
