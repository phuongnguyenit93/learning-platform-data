# Lát thời gian, nhường quyền và chuyển ngữ cảnh

## 1. Vì sao CPU cần được chia sẻ theo thời gian?

Một máy tính có thể chạy nhiều chương trình và nhiều luồng thực thi trong khi số CPU core hữu hạn. Nếu một thread chiếm CPU liên tục cho tới khi tự kết thúc, những thread khác có thể phải chờ rất lâu, kể cả khi chúng cần phản hồi nhanh cho người dùng hoặc xử lý một sự kiện quan trọng. Hệ điều hành vì vậy cần **scheduler (bộ lập lịch)** để quyết định thread nào được chạy, chạy trong bao lâu và khi nào quyền sử dụng CPU được chuyển sang thread khác.

Một cách phổ biến để chia sẻ CPU là cấp cho thread đang chạy một khoảng thời gian gọi là **time slice** hoặc **quantum (lát thời gian)**. Khi hết khoảng được cấp, scheduler có thể tạm dừng thread đó và chọn thread khác. Ngoài việc hết lát thời gian, thread cũng có thể chủ động nhường CPU bằng `yield`, hoặc bị preempt khi một thread có ưu tiên cao hơn trở nên sẵn sàng.

Bài học thuộc chương **Lập lịch** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là cơ chế chia lát thời gian, voluntary yield, preemption, thời điểm chuyển ngữ cảnh và những đánh đổi giữa công bằng, độ phản hồi, throughput và chi phí scheduler.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Scheduler** | Thành phần quyết định thread nào được cấp CPU |
| **Time slice / quantum** | Khoảng thời gian CPU được cấp cho một thread theo chính sách lập lịch |
| **Yield** | Thread chủ động nhường cơ hội chạy cho scheduler |
| **Preemption** | Hệ điều hành tạm dừng thread đang chạy để cấp CPU cho thread khác |
| **Run queue** | Cấu trúc chứa các thread sẵn sàng chạy trên CPU hoặc nhóm CPU |
| **Context switch** | Chuyển CPU từ thread này sang thread khác, bảo toàn và khôi phục trạng thái cần thiết |
| **Scheduling latency** | Thời gian thread phải chờ từ khi sẵn sàng tới khi thực sự được chạy |
| **Starvation** | Thread liên tục không được cấp đủ CPU để tiến triển |
| **Priority inversion** | Thread ưu tiên cao bị trì hoãn bởi thread ưu tiên thấp thông qua tài nguyên/khóa dùng chung |

Trong nhiều hệ điều hành hiện đại, kernel lập lịch **OS thread**. Runtime có thể có scheduler riêng cho task/coroutine, nhưng các worker OS thread của runtime vẫn được kernel lập lịch. Bài này chủ yếu mô tả scheduler của hệ điều hành và liên hệ với runtime-managed task ở phần sau.

## 2. Thread ở trạng thái nào có thể được scheduler chọn?

Scheduler thường phân biệt các trạng thái cơ bản:

- **Running:** đang sử dụng CPU trên một core.
- **Ready/Runnable:** đã sẵn sàng chạy, không chờ I/O hoặc sự kiện, nhưng chưa được cấp CPU.
- **Waiting/Blocked:** đang chờ I/O, lock, timer, event hoặc điều kiện khác.
- **Terminated:** đã kết thúc và không còn được lập lịch.

~~~mermaid
stateDiagram-v2
    [*] --> Ready: Thread được tạo / đánh thức
    Ready --> Running: Scheduler dispatch
    Running --> Ready: Hết quantum / bị preempt / yield
    Running --> Waiting: Block trên I/O / lock / event
    Waiting --> Ready: Điều kiện chờ hoàn tất
    Running --> Terminated: Thread kết thúc
    Terminated --> [*]
~~~

Sơ đồ là mô hình khái niệm. Tên trạng thái, trạng thái trung gian và cách kernel quản lý run queue khác nhau giữa các hệ điều hành. Điểm quan trọng là **thread đang chờ không cạnh tranh CPU giống thread runnable**. Khi I/O hoàn tất, thread có thể chuyển từ waiting sang ready và chờ scheduler chọn.

## 3. Time slice (quantum) là gì?

### 3.1. Khái niệm

**Time slice** là khoảng CPU time mà scheduler dự kiến cấp cho một thread trước khi đánh giá lại việc phân phối CPU. Trong mô hình Round Robin đơn giản, các thread runnable lần lượt nhận một quantum. Khi thread dùng hết quantum mà chưa hoàn tất, nó bị đưa về cuối hàng đợi ready và thread tiếp theo được chạy.

Ví dụ, nếu quantum giả định là 10 ms:

~~~text
Core 0:
0 ms       10 ms      20 ms      30 ms      40 ms
| Thread A | Thread B | Thread C | Thread A |
~~~

Đây là minh họa Round Robin trên một core với các thread luôn runnable. Hệ điều hành thực tế có thể dùng quantum thay đổi theo ưu tiên, loại workload, chính sách scheduler hoặc trạng thái thread; không phải mọi thread đều nhận cùng một lát thời gian cố định.

### 3.2. Quantum không phải giới hạn thời gian sống của thread

Hết quantum không có nghĩa thread kết thúc. Thread thường chỉ mất quyền chạy tạm thời, giữ trạng thái để có thể tiếp tục khi scheduler chọn lại. Một thread có thể chạy qua nhiều quantum trước khi hoàn tất.

### 3.3. Quantum và CPU time

Quantum thường nói về thời gian được cấp trên CPU, không phải thời gian đồng hồ mà thread tồn tại. Nếu thread bị block trước khi hết quantum, nó nhường CPU sớm; thời gian chờ I/O không được tính như CPU time mà thread đang thực thi.

## 4. Round Robin: chia CPU luân phiên

### 4.1. Nguyên lý

Round Robin (RR) là mô hình lập lịch đơn giản:

1. Các thread runnable nằm trong hàng đợi.
2. Scheduler chọn thread ở đầu hàng đợi.
3. Thread chạy tối đa một quantum.
4. Nếu thread chưa hoàn tất và vẫn runnable, nó được đưa về cuối hàng đợi.
5. Scheduler chọn thread kế tiếp.

~~~mermaid
flowchart TD
    A["Run queue: A, B, C"] --> B["Chạy A trong tối đa một quantum"]
    B --> C{"A hoàn tất hoặc block?"}
    C -->|"Có"| D["Không đưa A về cuối hàng"]
    C -->|"Không"| E["Đưa A về cuối queue"]
    D --> F["Chọn thread runnable tiếp theo"]
    E --> F
    F --> G["Lặp lại"]
~~~

RR dễ hiểu và có thể tạo cơ hội CPU tương đối đều cho các thread cùng mức ưu tiên. Nhưng nó không tự giải quyết mọi yêu cầu: thread ưu tiên cao, deadline, affinity, nhiều core và blocking I/O cần chính sách bổ sung.

### 4.2. Ví dụ ba thread

Giả sử có ba thread CPU-bound A, B, C và quantum 4 ms. Không thread nào block hoặc kết thúc trong khoảng minh họa:

| Khoảng thời gian | Thread chạy |
|---|---|
| 0–4 ms | A |
| 4–8 ms | B |
| 8–12 ms | C |
| 12–16 ms | A |
| 16–20 ms | B |
| 20–24 ms | C |

Mỗi thread được quay lại CPU sau khi những thread khác có lượt. Nếu số thread runnable tăng, thời gian chờ tới lượt tiếp theo cũng tăng.

### 4.3. RR không đồng nghĩa scheduler thực tế chỉ có một queue

Scheduler hiện đại có thể có nhiều run queue theo core, priority class hoặc nhóm workload; có cơ chế cân bằng tải và affinity. Round Robin thường được dùng để giải thích nguyên lý chia thời gian, không phải mô tả đầy đủ mọi kernel.

## 5. Chọn quantum: quá ngắn hay quá dài đều có đánh đổi

### 5.1. Quantum quá ngắn

Nếu quantum rất ngắn:

- Thread có cơ hội được chạy lại thường xuyên hơn.
- Độ phản hồi của một số workload tương tác có thể tốt hơn.
- Scheduler có nhiều cơ hội phân phối CPU lại khi thread mới sẵn sàng.
- Nhưng số lần preemption/context switch có thể tăng.
- Kernel tốn thêm thời gian cập nhật trạng thái và chạy scheduler.
- Cache locality có thể giảm do các thread thay phiên nhau sử dụng core.

### 5.2. Quantum quá dài

Nếu quantum quá dài:

- Ít lần chuyển đổi hơn đối với các thread luôn runnable.
- Chi phí scheduler/context switch có thể giảm.
- Thread CPU-bound có thể chạy lâu trước khi nhường CPU.
- Thread tương tác hoặc vừa thức dậy có thể phải chờ lâu hơn.
- Độ trễ phản hồi và tail latency có thể tăng.

### 5.3. Bảng đánh đổi

| Quantum | Lợi ích thường gặp | Rủi ro thường gặp |
|---|---|---|
| Rất ngắn | Cơ hội được chạy lại thường xuyên, phản hồi có thể nhanh | Nhiều preemption, overhead và cache disruption |
| Vừa phải | Cân bằng giữa phản hồi và chi phí điều phối | Cần phù hợp workload và scheduler |
| Rất dài | Ít chuyển đổi hơn, phù hợp một số batch workload | Thread khác phải chờ lâu, tương tác kém |

Không có một quantum tối ưu cho mọi máy và mọi workload. Scheduler có thể dùng chính sách động thay vì một giá trị cố định.

## 6. Yield: thread chủ động nhường CPU

### 6.1. Yield là gì?

**Yield** là hành động thread tự nguyện báo rằng nó sẵn sàng nhường cơ hội chạy. Thread vẫn còn runnable, nhưng scheduler được trao cơ hội chọn thread khác.

~~~text
Thread A:
    xử lý một phần công việc
    yield()
    tiếp tục khi được scheduler chọn lại
~~~

Yield có thể hữu ích khi thread thực hiện công việc chia nhỏ, muốn cho thread khác có cơ hội chạy hoặc đang dùng cooperative scheduling. Tuy nhiên, yield không bảo đảm một thread cụ thể sẽ được chạy tiếp theo.

### 6.2. Yield khác block

| Hành động | Trạng thái sau hành động | Ý nghĩa |
|---|---|---|
| **Yield** | Thường vẫn ready/runnable | Chủ động nhường cơ hội CPU |
| **Sleep** | Waiting trong một khoảng thời gian | Không sẵn sàng chạy cho tới khi timer hết hoặc được đánh thức theo API |
| **Wait/block** | Waiting | Chờ một điều kiện như I/O, lock hoặc event |
| **Return/exit** | Terminated | Thread kết thúc |

Yield không có nghĩa thread đang chờ một sự kiện. Thread có thể được scheduler chọn lại ngay nếu không có thread runnable nào khác phù hợp.

### 6.3. Yield không phải cách thay thế synchronization

Chèn `yield()` giữa hai thao tác không tự bảo đảm thread khác đã nhìn thấy dữ liệu, không tạo quan hệ happens-before và không làm thao tác trở nên atomic. Nếu cần đồng bộ, phải dùng lock, atomic operation, condition variable hoặc primitive tương ứng.

## 7. Preemption: hệ điều hành chủ động thu hồi CPU

### 7.1. Preemption là gì?

**Preemption (nhường quyền cưỡng chế)** xảy ra khi kernel tạm dừng thread đang chạy dù thread đó chưa chủ động yield hoặc block. Scheduler có thể chọn thread khác vì:

- Quantum của thread hiện tại đã hết.
- Thread có ưu tiên cao hơn vừa trở nên runnable.
- Chính sách lập lịch yêu cầu chuyển sang thread khác.
- Kernel cần phân phối lại công việc giữa các core.
- Một điều kiện deadline hoặc real-time yêu cầu điều chỉnh lịch chạy.

Preemption giúp một thread CPU-bound không thể độc chiếm core vô hạn trong mô hình lập lịch preemptive thông thường.

### 7.2. Timer interrupt và điểm đánh giá scheduler

Một cơ chế phổ biến để kernel biết thời gian đã trôi qua là timer interrupt hoặc clock event. Khi timer event xảy ra, CPU chuyển vào kernel; kernel có thể cập nhật thời gian, kiểm tra quantum và quyết định có cần reschedule hay không.

Không nên hình dung mọi hệ điều hành đều ngắt CPU theo một nhịp cố định giống hệt nhau. Nhiều hệ thống dùng **tickless scheduling**, high-resolution timer hoặc chỉ lập lịch lại khi có sự kiện cần thiết. Việc preempt cũng có thể được kích hoạt bởi thread ưu tiên cao vừa được đánh thức, không chỉ bởi một timer tick định kỳ.

### 7.3. Preemption không phải lúc nào cũng tạo context switch

Kernel có thể kiểm tra scheduler và quyết định tiếp tục thread hiện tại nếu không có thread khác phù hợp hơn. Ngược lại, khi thread bị preempt và một thread khác được chọn, hệ thống phải chuyển ngữ cảnh thực thi.

Do đó:

- **Preemption** là quyết định thu hồi quyền chạy của thread hiện tại.
- **Rescheduling** là quyết định chọn thread tiếp theo.
- **Context switch** là thao tác chuyển từ thread này sang thread khác khi quyết định đó được thực hiện.

Ba khái niệm thường xuất hiện cùng nhau nhưng không đồng nghĩa.

## 8. Voluntary và involuntary context switch

Một context switch có thể xảy ra sau khi thread tự nguyện nhường CPU hoặc bị kernel preempt:

| Loại | Nguyên nhân điển hình | Trạng thái thread cũ |
|---|---|---|
| **Voluntary switch** | Yield, block trên I/O, chờ lock/event | Có thể vẫn ready sau yield, hoặc waiting sau block |
| **Involuntary switch** | Hết quantum, thread ưu tiên cao hơn, scheduler preempt | Thường trở về ready nếu vẫn có thể chạy |

Một system call hoặc interrupt không tự động đồng nghĩa context switch. Kernel có thể xử lý xong và quay lại cùng thread. Chỉ khi scheduler chọn thread khác thì mới có chuyển ngữ cảnh giữa các thread.

### 8.1. Chi phí của context switch

Khi đổi thread, hệ thống có thể phải:

- Lưu và khôi phục PC/IP, SP, registers và trạng thái kiến trúc.
- Cập nhật trạng thái scheduler và run queue.
- Chuyển address-space context nếu thread mới thuộc process khác.
- Chịu ảnh hưởng cache/TLB locality khi thread mới chạy.

Chi phí thay đổi theo kiến trúc, kernel, loại chuyển đổi và workload. Chuyển giữa hai thread cùng process thường không cần chuyển address space; chuyển giữa hai process có thể cần thêm công việc quản lý mapping.

## 9. Scheduler quyết định thread nào được chạy bằng cách nào?

Scheduler thường cân nhắc nhiều yếu tố:

- **Priority:** mức ưu tiên tương đối.
- **Fairness:** chia CPU theo chính sách giữa các thread/nhóm.
- **Runnable state:** thread có thực sự sẵn sàng không.
- **CPU affinity:** thread có được phép chạy trên core nào.
- **Scheduling class/policy:** normal, batch, interactive, real-time hoặc chính sách riêng.
- **Deadline/period:** với workload có ràng buộc thời gian.
- **Load balancing:** phân phối thread giữa các core.

Không có một thuật toán đơn giản duy nhất cho tất cả thread. Một OS có thể dùng nhiều scheduler class; thread real-time và thread thông thường có thể chịu quy tắc rất khác nhau.

### 9.1. Priority scheduling

Trong priority scheduling, thread ưu tiên cao hơn có thể được chọn trước thread ưu tiên thấp hơn. Điều này hữu ích khi một số công việc cần phản hồi nhanh hoặc có yêu cầu thời gian rõ ràng.

Nhưng nếu thread ưu tiên cao liên tục runnable, thread ưu tiên thấp có thể bị starvation. Một số scheduler dùng aging, dynamic priority hoặc fairness policy để giảm nguy cơ này.

### 9.2. Dynamic priority và fairness

Scheduler có thể điều chỉnh mức ưu tiên hiệu dụng dựa trên hành vi:

- Thread thường xuyên chờ I/O có thể được ưu tiên để phản hồi nhanh khi thức dậy.
- Thread CPU-bound có thể bị điều chỉnh để chia CPU công bằng.
- Nhóm workload có thể nhận quota hoặc weight riêng.
- Thread chạy lâu có thể bị chuyển vị trí trong thứ tự chọn.

Các chính sách này tùy OS; không nên giả định một thread luôn có cùng priority hiệu dụng trong mọi thời điểm.

## 10. Công bằng (fairness), starvation và response time

### 10.1. Fairness

**Fairness** là mức độ scheduler phân phối cơ hội CPU theo chính sách đã định. Công bằng không nhất thiết nghĩa là mọi thread nhận đúng số mili giây bằng nhau. Scheduler có thể cân nhắc weight, priority, quota, deadline hoặc nhóm người dùng.

Ví dụ, nếu hai nhóm được cấu hình weight 2:1, nhóm thứ nhất có thể nhận tỷ lệ CPU lớn hơn nhóm thứ hai khi cả hai luôn runnable. Điều đó có thể là công bằng theo chính sách, dù không chia đều.

### 10.2. Starvation

**Starvation** xảy ra khi một thread liên tục không được cấp CPU đủ để tiến triển. Nguyên nhân có thể:

- Thread ưu tiên thấp luôn bị thread ưu tiên cao chiếm CPU.
- Một nhóm workload tiêu thụ hết quota.
- Scheduler hoặc ứng dụng tạo hàng đợi không công bằng.
- Thread bị giữ sau một chuỗi dependency/lock khiến nó không trở lại trạng thái runnable.

Starvation khác với thread blocked: thread blocked đang chờ điều kiện; thread starved có thể runnable nhưng không được cấp CPU đủ lâu.

### 10.3. Response time và scheduling latency

- **Response time:** thời gian từ khi yêu cầu/công việc xuất hiện tới khi có phản hồi theo định nghĩa workload.
- **Scheduling latency:** thời gian từ khi thread trở thành runnable tới khi được chạy.
- **Waiting time:** tổng thời gian thread ở trạng thái chờ CPU trong một khoảng đo hoặc suốt vòng đời công việc, theo định nghĩa thống kê.
- **Turnaround time:** thời gian từ khi công việc bắt đầu được nhận tới khi hoàn tất.

Một ứng dụng có thể có CPU throughput tốt nhưng response time xấu nếu thread tương tác phải chờ run queue dài. Vì vậy không nên chỉ nhìn CPU utilization hoặc số context switch.

## 11. Priority inversion: khi thread ưu tiên cao phải chờ thread ưu tiên thấp

### 11.1. Tình huống

Giả sử:

- Thread L có ưu tiên thấp và đang giữ mutex.
- Thread H có ưu tiên cao cần mutex đó nên bị block.
- Thread M có ưu tiên trung bình không cần mutex nhưng vẫn runnable.

Nếu scheduler cứ chạy M, L không có cơ hội chạy để nhả mutex; H tiếp tục chờ dù có ưu tiên cao nhất. Đây là **priority inversion**.

~~~mermaid
sequenceDiagram
    participant L as Low priority
    participant M as Medium priority
    participant H as High priority
    L->>L: Lock mutex
    H->>H: Cần mutex, bị block
    M->>M: Runnable, được CPU
    Note over L,H: H chờ L nhả mutex nhưng L không được chạy
    L->>L: Được chạy lại, unlock
    H->>H: Được đánh thức và tiếp tục
~~~

### 11.2. Priority inheritance

Một cách xử lý là **priority inheritance**: khi H bị block trên mutex do L giữ, hệ thống tạm nâng priority hiệu dụng của L lên đủ để nó có cơ hội chạy và nhả mutex. Sau khi nhả khóa, priority của L được khôi phục theo quy tắc scheduler.

Một kỹ thuật khác là **priority ceiling**, gắn mức ưu tiên trần với tài nguyên để hạn chế một số tình huống inversion. Các cơ chế này thường gặp trong hệ thống real-time hoặc mutex có protocol phù hợp; không phải mọi lock/API đều hỗ trợ.

### 11.3. Giảm nguy cơ inversion

- Giữ critical section ngắn.
- Tránh làm I/O hoặc thao tác chậm khi đang giữ mutex.
- Dùng mutex có priority inheritance nếu workload yêu cầu và OS hỗ trợ.
- Thiết kế thứ tự lock rõ ràng.
- Đo thời gian lock wait và scheduling delay.

## 12. CPU-bound và I/O-bound ảnh hưởng tới scheduling

### 12.1. CPU-bound thread

Thread CPU-bound thường liên tục thực hiện tính toán và ít block. Nếu có nhiều thread CPU-bound hơn số core khả dụng, chúng phải luân phiên hoặc chia sẻ CPU qua scheduler. Quantum và preemption quyết định mức độ thường xuyên chúng được đổi lượt.

### 12.2. I/O-bound thread

Thread I/O-bound thường có các giai đoạn chạy ngắn xen kẽ thời gian chờ. Khi gọi I/O blocking, nó có thể chuyển sang waiting, nhường CPU trước khi hết quantum. Khi I/O hoàn tất, nó trở lại ready.

Scheduler có thể ưu tiên thread vừa thức dậy để giảm response time, nhưng chính sách cụ thể tùy OS.

### 12.3. So sánh

| Đặc điểm | CPU-bound | I/O-bound |
|---|---|---|
| Mẫu chạy | Dùng CPU liên tục | Chạy ngắn rồi chờ I/O/sự kiện |
| Nhường CPU | Thường do quantum/preemption hoặc hoàn tất | Thường do block/yield |
| Ảnh hưởng quantum | Quyết định mức chia lượt CPU | Có thể block trước khi hết quantum |
| Bottleneck thường gặp | CPU/core, cache, tính toán | Storage, network, lock hoặc event wait |
| Tối ưu thường xem xét | Số worker, parallelism, locality | Async I/O, pool, queueing và latency |

Một workload thực tế có thể vừa CPU-bound vừa I/O-bound ở các giai đoạn khác nhau. Không nên chọn quantum hoặc số thread chỉ dựa trên nhãn chung của ứng dụng.

## 13. Lập lịch trên nhiều core

Trên hệ thống nhiều core, nhiều thread có thể chạy thật sự đồng thời. Scheduler cần quyết định không chỉ **thread nào tiếp theo**, mà còn **thread nào chạy trên core nào**.

### 13.1. Per-CPU run queue

Một số scheduler duy trì run queue riêng cho từng CPU/core. Điều này giúp giảm contention khi nhiều core cùng cập nhật hàng đợi, nhưng có thể làm tải phân bố không đều. Kernel có thể thực hiện load balancing hoặc work migration.

### 13.2. CPU affinity

**CPU affinity** giới hạn thread vào một nhóm core. Nó có thể cải thiện cache locality hoặc đáp ứng yêu cầu phần cứng, nhưng nếu affinity quá chặt, một core có thể quá tải trong khi core khác rảnh.

### 13.3. Migration và locality

Khi thread chuyển từ core này sang core khác, một phần cache locality có thể mất. Dữ liệu mà core cũ đã cache có thể không còn nằm gần core mới; thread cũng có thể chịu chi phí NUMA nếu vùng nhớ ở node khác.

Scheduler cân bằng tải phải đánh đổi giữa:

- Đưa thread tới core rảnh để tăng utilization.
- Giữ thread gần cache và dữ liệu đã dùng.
- Tôn trọng affinity và topology NUMA.
- Tránh di chuyển quá thường xuyên.

## 14. Runtime scheduler và kernel scheduler

Trong một số runtime, ứng dụng tạo task/coroutine/fiber nhẹ hơn OS thread. Runtime có thể có scheduler riêng để chọn task chạy trên một nhóm worker OS thread.

~~~mermaid
flowchart TD
    A["Task / coroutine ready"] --> B["Runtime scheduler"]
    B --> C["Worker OS thread"]
    C --> D["Kernel scheduler"]
    D --> E["CPU core"]
    E --> D
    D --> C
    C --> B
~~~

Hai tầng scheduler có trách nhiệm khác nhau:

- **Runtime scheduler:** chọn task nào chạy trên worker nào, xử lý await/yield, timer và event theo mô hình runtime.
- **Kernel scheduler:** chọn OS thread nào được chạy trên core nào.

Một task có thể đang ready trong runtime queue nhưng worker thread của nó chưa được kernel cấp CPU. Ngược lại, worker thread có thể đang chạy nhưng không có task ready và phải chờ event.

### 14.1. Cooperative scheduling trong runtime

Một số runtime chỉ chuyển task tại điểm yield/await hoặc khi task gọi API có khả năng suspend. Nếu task chạy CPU-bound quá lâu mà không nhường, các task khác trên cùng worker có thể bị trì hoãn.

### 14.2. Preemption của OS không tự động preempt task

Kernel có thể preempt worker OS thread, nhưng nếu worker đang chạy một task, task thường chỉ bị tạm dừng cùng worker và tiếp tục sau đó. Kernel không nhất thiết biết ranh giới task hoặc chuyển sang task khác trong runtime. Muốn preempt ở cấp task, runtime cần cơ chế riêng.

Điều này giải thích vì sao một runtime cooperative vẫn có thể bị kernel preempt ở cấp OS thread, nhưng một task dài có thể tiếp tục chiếm worker mỗi khi worker được cấp CPU trở lại.

## 15. Ví dụ timeline kết hợp quantum, yield và preemption

Giả sử một core có ba thread:

- A: CPU-bound, ưu tiên bình thường.
- B: xử lý request, ưu tiên bình thường.
- H: thread ưu tiên cao, ban đầu đang chờ I/O.

Quantum minh họa là 5 ms:

~~~text
0 ms       5 ms       8 ms       10 ms      15 ms
|    A     |    B     |    A     |    H     |    B     |
             ^                     ^
             |                     |
          B yield             H trở thành ready,
                              preempt thread hiện tại
~~~

Diễn giải:

1. A được cấp CPU.
2. Hết quantum, scheduler chọn B.
3. B hoàn thành một đoạn ngắn và gọi yield; scheduler có thể chọn A.
4. Hết một khoảng sau đó, sự kiện I/O làm H trở thành ready với ưu tiên cao hơn.
5. Kernel preempt thread đang chạy và cấp CPU cho H.
6. Khi H block hoặc hoàn tất, scheduler chọn thread phù hợp tiếp theo.

Đây là ví dụ giả định để minh họa tương tác. Scheduler thực tế có thể quyết định khác dựa trên priority, fairness, CPU affinity, thời điểm event và chính sách cụ thể.

## 16. Đo lường và chẩn đoán scheduling

Khi một chương trình chậm hoặc phản hồi không ổn định, cần tách thời gian thực thi khỏi thời gian chờ CPU và thời gian chờ tài nguyên.

| Chỉ số | Câu hỏi trả lời |
|---|---|
| **CPU utilization** | Core có bận hay đang rảnh? |
| **Runnable queue length** | Có bao nhiêu thread đang chờ CPU? |
| **Scheduling latency** | Thread ready phải chờ bao lâu mới chạy? |
| **Context switches** | Tần suất đổi thread có cao bất thường không? |
| **Voluntary/involuntary switches** | Thread chủ động block/yield hay bị preempt nhiều? |
| **CPU time per thread** | Thread nào thực sự tiêu thụ CPU? |
| **Lock wait time** | Thread chờ lock bao lâu? |
| **Wake-up latency** | Từ khi event hoàn tất tới khi thread được chạy mất bao lâu? |
| **p95/p99 response time** | Các request chậm ở đuôi phân phối có tăng không? |

### 16.1. Công cụ quan sát

Trên Linux, các công cụ thường dùng gồm:

~~~bash
vmstat 1
pidstat -w -p <PID> 1
pidstat -u -t -p <PID> 1
perf sched record -- <command>
perf sched timehist
~~~

Các lệnh trên là ví dụ Linux. Tùy kernel, quyền và phiên bản công cụ, trường dữ liệu và khả năng phân tích có thể khác nhau. Trên Windows có thể dùng Performance Monitor hoặc Windows Performance Recorder/Analyzer để quan sát CPU scheduling, thread state và context switch.

### 16.2. Dấu hiệu và nguyên nhân có thể

| Dấu hiệu | Nguyên nhân có thể |
|---|---|
| CPU gần 100%, run queue dài | Nhiều thread CPU-bound tranh CPU |
| CPU thấp nhưng response time cao | Thread block trên I/O/lock hoặc chờ event |
| Involuntary switches tăng mạnh | Preemption nhiều, oversubscription hoặc cạnh tranh CPU |
| Voluntary switches tăng | Nhiều block/yield, lock wait hoặc I/O |
| Một thread ưu tiên cao vẫn chậm | Priority inversion, affinity hoặc dependency |
| Một core bận, core khác rảnh | Affinity hoặc load balancing không phù hợp |
| Throughput tốt nhưng p99 xấu | Một số thread/request bị chờ lâu hoặc có pause/lock contention |

Không nên tối ưu chỉ để giảm số context switch. Cần xác định mục tiêu: throughput, response time, deadline hay công bằng giữa nhóm công việc.

## 17. Chọn và điều chỉnh chính sách lập lịch

### 17.1. Interactive workload

Ứng dụng tương tác thường cần phản hồi nhanh khi có input hoặc event. Scheduler có thể ưu tiên thread vừa thức dậy hoặc dùng chính sách phù hợp để giảm thời gian chờ. Nhưng ưu tiên quá mức cho một nhóm có thể làm workload khác bị starvation.

### 17.2. Batch workload

Batch workload thường ưu tiên throughput tổng thể hơn phản hồi tức thời. Quantum dài hơn hoặc chính sách ít preemption có thể giảm overhead, nhưng vẫn cần tránh để một job chiếm CPU vô hạn hoặc làm các công việc khác không tiến triển.

### 17.3. Real-time workload

Real-time workload quan tâm tới deadline và khả năng dự đoán thời gian đáp ứng. **Hard real-time** có thể coi việc trễ deadline là thất bại hệ thống; **soft real-time** chấp nhận một tỷ lệ trễ nhưng chất lượng suy giảm.

Scheduler real-time có thể dùng fixed priority, deadline-based scheduling hoặc chính sách chuyên biệt. Việc đáp ứng deadline còn phụ thuộc thời gian thực thi xấu nhất, blocking, interrupt latency, priority inversion và tài nguyên hệ thống; chỉ tăng priority không đủ bảo đảm real-time.

### 17.4. Không tự thay đổi priority hoặc affinity tùy tiện

Đặt priority quá cao có thể làm thread khác không tiến triển; pin thread vào một core có thể gây mất cân bằng tải. Trước khi thay đổi, cần:

1. Xác định thread đang chờ CPU hay chờ tài nguyên.
2. Đo run queue, scheduling latency và lock wait.
3. Xác định yêu cầu thực tế về fairness, latency hoặc deadline.
4. Thay đổi từng yếu tố trong môi trường thử nghiệm.
5. Kiểm tra cả throughput, tail latency và starvation của workload khác.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Time slice là thời gian sống của thread.” | Hết quantum chỉ làm thread mất lượt CPU; thread có thể chạy lại nhiều lần. |
| “Mọi thread luôn nhận quantum bằng nhau.” | Scheduler có thể thay đổi theo priority, class, weight và workload. |
| “Yield bảo đảm thread khác được chạy.” | Yield chỉ nhường cơ hội; scheduler vẫn chọn theo chính sách. |
| “Yield giống sleep.” | Yield thường vẫn runnable; sleep chuyển sang waiting trong thời gian chờ. |
| “Hết quantum luôn tạo context switch.” | Kernel có thể chọn tiếp thread hiện tại nếu không có ứng viên khác phù hợp. |
| “Mọi interrupt đều preempt thread.” | Handler có thể kết thúc rồi quay lại cùng thread; scheduler mới quyết định đổi hay không. |
| “Preemption và context switch là một.” | Preemption thu hồi quyền chạy; context switch chuyển sang thread khác. |
| “Quantum càng ngắn càng tốt.” | Quantum ngắn tăng cơ hội phản hồi nhưng có thể tăng overhead và cache disruption. |
| “Quantum càng dài càng nhanh.” | Quantum dài giảm chuyển đổi nhưng có thể tăng response time của thread khác. |
| “CPU utilization cao nghĩa là scheduler tốt.” | Cần xét throughput, latency, fairness, run queue và deadline. |
| “Thread blocked là thread bị starvation.” | Blocked đang chờ điều kiện; starvation là không được cấp CPU/tài nguyên đủ để tiến triển. |
| “OS preempt worker là preempt task.” | Kernel preempt OS thread; runtime có thể không chuyển task cho tới điểm scheduling riêng. |
| “Tăng priority luôn giải quyết chậm trễ.” | Có thể gây starvation hoặc priority inversion nếu dependency không được xử lý. |

## 19. Tổng hợp: lát thời gian, yield và preemption

~~~mermaid
flowchart TD
    A["Thread đang chạy"] --> B{"Điều gì xảy ra?"}
    B -->|"Quantum hết"| C["Kernel đánh giá reschedule"]
    B -->|"Thread gọi yield"| D["Tự nguyện nhường CPU"]
    B -->|"Block I/O / lock"| E["Chuyển sang waiting"]
    B -->|"Thread ưu tiên cao ready"| F["Có thể preempt"]
    C --> G{"Chọn thread khác?"}
    D --> G
    F --> G
    G -->|"Có"| H["Context switch"]
    G -->|"Không"| I["Tiếp tục thread hiện tại"]
    E --> J["Chờ sự kiện"]
    J --> K["Ready queue"]
    H --> L["Thread mới chạy"]
    K --> G
~~~

**Time slice** quy định khoảng CPU được cấp trước khi scheduler đánh giá lại; **yield** là cách thread chủ động nhường cơ hội; **preemption** là khi kernel thu hồi quyền chạy để phân phối CPU theo chính sách. Khi thread khác được chọn, hệ thống thực hiện context switch; nếu không có thread phù hợp, thread hiện tại có thể tiếp tục.

Khi phân tích scheduling, hãy tách **thời gian CPU thực sự chạy**, **thời gian chờ trong run queue**, **thời gian block trên tài nguyên** và **chi phí chuyển ngữ cảnh**. Chọn quantum, priority, affinity hoặc mô hình runtime theo mục tiêu cụ thể về fairness, throughput, response time và deadline sẽ giúp hệ thống đa nhiệm phản hồi tốt mà không tạo overhead điều phối không cần thiết, độc lập với ngôn ngữ lập trình.
