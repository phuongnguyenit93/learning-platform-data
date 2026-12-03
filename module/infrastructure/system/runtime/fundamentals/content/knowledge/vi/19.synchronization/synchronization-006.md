# Chờ chủ động, chờ bị chặn và lựa chọn theo thời gian giữ tài nguyên

## Mục tiêu học tập

Trong chương **Đồng bộ hóa** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt chờ chủ động (busy waiting/spinning) với chờ bị chặn (blocking/parking).
2. Hiểu chi phí CPU, chuyển ngữ cảnh, đánh thức và độ trễ khi một công việc phải đợi tài nguyên.
3. Phân biệt thời gian giữ tài nguyên (hold time), thời gian chờ (wait time) và thời gian xử lý tổng thể.
4. Chọn spin, block hoặc cơ chế chờ thích ứng dựa trên thời gian giữ lock, mức tranh chấp và khả năng được chạy của owner.
5. Hiểu các rủi ro như starvation, priority inversion, oversubscription, lost wakeup và tiêu thụ CPU không cần thiết.
6. Đo lường và điều chỉnh chính sách chờ theo workload thực tế thay vì áp dụng một ngưỡng cố định cho mọi tình huống.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các ví dụ áp dụng cho thread, task, process, lock, semaphore và tài nguyên dùng chung. Chi tiết triển khai spin, park, wakeup, timeout và memory ordering phụ thuộc runtime, hệ điều hành, compiler và phần cứng.

## 1. Vì sao công việc phải chờ?

Khi nhiều công việc cùng cần một tài nguyên, hệ thống phải quy định ai được sử dụng trước và những bên còn lại làm gì trong lúc chờ.

Ví dụ:

- Hai thread cùng cập nhật một cấu trúc dữ liệu được bảo vệ bởi mutex.
- Nhiều worker cùng cần một slot trong connection pool.
- Một task chờ dữ liệu từ queue.
- Một process chờ thiết bị hoặc thao tác I/O hoàn tất.
- Một thread chờ một điều kiện trạng thái do thread khác thay đổi.

Trong lúc chưa thể tiếp tục, công việc có thể:

- **Chờ chủ động:** tiếp tục chạy và kiểm tra điều kiện lặp đi lặp lại.
- **Chờ bị chặn:** nhường CPU và chuyển sang trạng thái không runnable cho đến khi có sự kiện đánh thức hoặc timeout.

Hai cách này có chi phí khác nhau. Chờ chủ động tiêu thụ CPU để giảm độ trễ phản ứng; chờ bị chặn tiết kiệm CPU trong lúc chờ nhưng có chi phí đưa thread vào trạng thái ngủ và đánh thức nó trở lại.

Không có cách nào luôn tốt hơn. Quyết định phụ thuộc thời gian dự kiến phải chờ, thời gian owner giữ tài nguyên, số CPU khả dụng, mức tranh chấp, tải hệ thống và yêu cầu latency.

## 2. Chờ chủ động (busy waiting / spinning)

**Chờ chủ động** là cách một thread tiếp tục thực thi vòng lặp để kiểm tra xem điều kiện đã thỏa mãn hay tài nguyên đã sẵn sàng chưa.

Ví dụ khái niệm:

~~~text
while tài_nguyên_chưa_sẵn_sàng:
    kiểm_tra_lại()

sử_dụng_tài_nguyên()
~~~

Nếu điều kiện chỉ thay đổi sau khi thread khác hoàn thành một đoạn công việc ngắn, spin có thể giúp thread chờ nhận biết thay đổi nhanh mà không phải đi qua toàn bộ quy trình park/wakeup.

### Spin lock

Một spin lock là lock mà thread chưa lấy được quyền sẽ tiếp tục thử lấy lock trong một vòng lặp:

~~~text
while không_lấy_được_lock_atomic():
    pause_or_yield_hint()

critical_section()
unlock()
~~~

Trong triển khai đúng, thao tác lấy lock phải là atomic và có memory ordering phù hợp. Vòng lặp không được chỉ đọc/ghi một biến thường mà không có đồng bộ, vì như vậy có thể tạo data race hoặc không quan sát được cập nhật theo memory model.

Lệnh gợi ý như pause hoặc processor relax trên một số kiến trúc có thể giảm áp lực vòng lặp và cải thiện hành vi phần cứng. Nó không biến spin thành thao tác ngủ và không thay thế atomic operation.

### Ưu điểm

- Có thể phản ứng nhanh khi lock được nhả ngay sau đó.
- Tránh một số chi phí park, scheduler handoff và wakeup.
- Có thể hữu ích trong critical section rất ngắn, ít tranh chấp và owner đang chạy trên CPU khác.
- Có thể phù hợp với một số môi trường có latency cực thấp hoặc không có cơ chế block thông thường.

### Chi phí và rủi ro

- Tiêu thụ CPU trong toàn bộ thời gian chờ.
- Tăng nhiệt, điện năng và áp lực lên pipeline/cache.
- Có thể làm owner chậm hơn vì waiter tranh CPU hoặc băng thông bộ nhớ.
- Khi lock được giữ lâu, vòng lặp lãng phí nhiều chu kỳ CPU.
- Với oversubscription, waiter có thể chiếm CPU mà owner cần để chạy và nhả lock.
- Nhiều waiter cùng spin có thể tạo contention trên cache line chứa lock.

Spin đặc biệt nguy hiểm khi thời gian giữ tài nguyên không có giới hạn hoặc owner có thể bị block, preempt hay chờ I/O.

## 3. Chờ bị chặn (blocking / parking)

**Chờ bị chặn** là cách thread thông báo rằng nó chưa thể tiếp tục và nhường CPU cho scheduler. Thread chỉ trở lại trạng thái runnable khi được đánh thức, điều kiện thay đổi hoặc timeout xảy ra.

~~~text
thử_lấy_tài_nguyên()
    nếu chưa lấy được:
        đăng_ký_chờ()
        park_thread()

    khi được đánh thức:
        kiểm_tra_lại_điều_kiện()
        thử_lấy_tài_nguyên()
~~~

Trong lúc thread bị park, scheduler có thể cấp CPU cho một công việc khác. Khi tài nguyên sẵn sàng, một thao tác unlock, signal, completion event hoặc timeout có thể khiến thread được đưa trở lại hàng đợi runnable.

### Ưu điểm

- Không đốt CPU liên tục trong lúc chờ.
- Phù hợp khi thời gian chờ có thể dài hoặc không dự đoán được.
- Giúp hệ thống phục vụ công việc khác trong lúc thread đang đợi.
- Giảm áp lực khi có nhiều waiter hoặc hệ thống bị oversubscription.

### Chi phí và rủi ro

- Park và wakeup có chi phí quản lý trạng thái, scheduler và có thể cả system call.
- Thread được đánh thức chưa chắc chạy ngay; nó còn phải chờ CPU.
- Có thể phát sinh context switch và cache locality kém.
- Nếu điều kiện thay đổi ngay sau khi thread park, cơ chế đồng bộ phải bảo đảm không mất tín hiệu đánh thức.
- Wakeup nhiều thread cùng lúc có thể tạo thundering herd và contention mới.

Blocking không nhất thiết đồng nghĩa mọi lần chờ đều phải đi qua kernel. Runtime có thể quản lý hàng đợi chờ trong user space rồi chỉ park bằng primitive của hệ điều hành khi cần.

## 4. So sánh spin và block

| Tiêu chí | Chờ chủ động (spin) | Chờ bị chặn (block/park) |
| --- | --- | --- |
| CPU trong lúc chờ | Tiếp tục chạy vòng lặp | Nhường CPU khi đã park |
| Độ trễ phản ứng | Có thể rất thấp nếu điều kiện sớm thay đổi và waiter được chạy | Có thêm chi phí wakeup và được scheduler cấp CPU |
| Chi phí khi chờ lâu | Cao vì tiêu thụ CPU liên tục | Thường thấp hơn về CPU |
| Số waiter lớn | Dễ gây contention và lãng phí CPU | Có thể quản lý nhiều waiter tốt hơn, nhưng wakeup cũng có chi phí |
| Owner bị preempt | Waiter có thể spin trong lúc owner không chạy | Waiter ngủ; scheduler có thể chạy owner hoặc công việc khác |
| Năng lượng | Thường tiêu thụ nhiều hơn khi chờ | Thường tiết kiệm hơn trong thời gian chờ dài |
| Trường hợp phù hợp | Chờ rất ngắn, owner đang chạy, ít contention | Chờ dài/không dự đoán, nhiều waiter hoặc CPU cần cho công việc khác |

Không nên chỉ so sánh chi phí một vòng spin với một context switch. Cần so sánh **tổng chi phí của cả tình huống**: thời gian owner giữ lock, xác suất lock sớm được nhả, chi phí park/wakeup, thời gian chờ CPU sau wakeup và tác động lên các công việc khác.

## 5. Hold time khác wait time

Để chọn chính sách chờ, cần phân biệt:

- **Hold time:** khoảng thời gian một công việc giữ tài nguyên sau khi lấy được quyền.
- **Wait time:** khoảng thời gian một công việc phải chờ trước khi lấy được quyền.
- **Critical-section time:** thời gian thực hiện đoạn code cần được bảo vệ bởi lock; đây thường là một phần của hold time.
- **End-to-end latency:** thời gian từ lúc công việc bắt đầu đến lúc hoàn tất, gồm queueing, chờ tài nguyên, xử lý và I/O.

Ví dụ:

~~~text
Thread A:
    lấy lock
    cập nhật 3 trường trong bộ nhớ
    nhả lock

Thread B:
    bắt đầu chờ lock
    ...
    lấy được lock
~~~

Nếu đoạn cập nhật của A chỉ kéo dài vài trăm nanosecond hoặc vài microsecond trong điều kiện owner đang chạy, spin có thể có lợi. Nếu A giữ lock trong lúc đọc tệp, gọi RPC hoặc chờ một task khác, hold time có thể kéo dài không dự đoán được; spin thường không phù hợp.

### Hold time không phải lúc nào cũng bằng thời gian code bên trong lock

Owner có thể bị preempt giữa critical section, bị page fault, gặp cache miss, bị interrupt hoặc bị scheduler trì hoãn. Vì thế, thời gian thực tế lock bị giữ có thể dài hơn thời gian CPU cần để thực thi đoạn code đó.

Khi đánh giá spin, hãy quan tâm phân bố hold time trong điều kiện tải thật, không chỉ thời gian trung bình trong benchmark đơn giản.

## 6. Chọn theo thời gian giữ tài nguyên và thời gian chờ dự kiến

Một nguyên tắc thực tế:

- Nếu tài nguyên thường được nhả rất nhanh, owner đang chạy và waiter có CPU riêng, spin ngắn có thể tránh chi phí park/wakeup.
- Nếu hold time dài, biến động lớn hoặc owner có thể bị block/preempt, blocking thường phù hợp hơn.
- Nếu không biết trước thời gian chờ, cơ chế thích ứng có thể spin trong một khoảng ngắn rồi park.

| Tình huống | Hướng cân nhắc | Lý do |
| --- | --- | --- |
| Critical section rất ngắn, ít tranh chấp | Spin ngắn hoặc lock có fast path | Khả năng chờ kết thúc trước khi park có thể cao |
| Owner đang chạy trên CPU khác và sắp nhả lock | Spin ngắn | Waiter có thể nhận lock nhanh mà không cần wakeup |
| Owner bị preempt hoặc chạy trên cùng CPU với waiter | Block/park thường an toàn hơn | Spin có thể ngăn owner nhận CPU để tiếp tục |
| Hold time dài hoặc không dự đoán | Block/park | Tránh đốt CPU trong lúc chờ |
| Nhiều waiter cùng tranh một lock | Block/queue-based lock hoặc adaptive policy | Tránh tất cả waiter cùng spin trên một cache line |
| Hệ thống ít CPU hơn số worker runnable | Block/park thường có lợi hơn | Giảm cạnh tranh CPU và cho owner cơ hội chạy |
| Yêu cầu latency rất thấp, tải được kiểm soát | Thử nghiệm spin/adaptive spin | Có thể đánh đổi CPU và năng lượng để giảm tail latency |

Các mốc như vài microsecond không phải ngưỡng phổ quát. Một ngưỡng tốt trên CPU, OS và workload này có thể xấu trên nền tảng khác.

## 7. Adaptive spinning: spin trước, park sau

Nhiều cơ chế đồng bộ dùng chiến lược lai:

1. Thử lấy lock bằng fast path.
2. Nếu thất bại, spin trong một số vòng hoặc một khoảng thời gian giới hạn.
3. Nếu lock vẫn chưa sẵn sàng, đăng ký waiter và park.
4. Khi được đánh thức, thử lấy lock lại.

~~~mermaid
flowchart TD
    A["Thử lấy lock"] --> B{"Đã lấy được?"}
    B -->|Có| C["Vào critical section"]
    B -->|Không| D["Spin có giới hạn"]
    D --> E{"Lock đã được nhả?"}
    E -->|Có| A
    E -->|Không| F["Đăng ký waiter và park"]
    F --> G["Được đánh thức"]
    G --> A
~~~

Adaptive spinning tận dụng trường hợp lock thường được nhả nhanh, nhưng không spin vô hạn khi chờ kéo dài.

### Ngưỡng thích ứng dựa vào điều gì?

Một triển khai có thể xem xét:

- Lịch sử thời gian chờ/hold time gần đây.
- Số lần spin thành công và số lần phải park.
- Số CPU hiệu lực và mức oversubscription.
- Số waiter đang chờ.
- Owner có đang chạy hay không, nếu runtime có thông tin phù hợp.
- Tải hệ thống và mục tiêu latency/throughput.

Không phải runtime nào cũng quan sát được owner hoặc dùng mọi tín hiệu trên. Ngưỡng spin có thể cố định, thay đổi theo heuristic hoặc được điều chỉnh nội bộ.

## 8. Vì sao spin có thể làm owner chậm hơn?

Giả sử Thread A đang giữ lock và Thread B spin chờ. Nếu A và B chạy trên hai CPU logic khác nhau, B có thể tiêu thụ CPU riêng. Nhưng nếu cả hai tranh cùng một CPU hoặc hệ thống chỉ được cấp một CPU:

1. B chạy vòng lặp spin.
2. A cần CPU để hoàn thành critical section và nhả lock.
3. Scheduler có thể phải preempt B để chạy A.
4. Nếu B tiếp tục được ưu tiên hoặc có nhiều waiter spin, A có thể chậm được chạy.

Đây là lý do spin lock có thể hoạt động tốt trên hệ thống ít contention, nhưng trở nên rất tệ khi oversubscription.

### SMT và cache contention

Hai logical CPU có thể chia sẻ một physical core hoặc một số tài nguyên vi kiến trúc. Một waiter spin trên sibling SMT có thể làm giảm tài nguyên thực thi dành cho owner. Nhiều waiter cũng liên tục đọc cùng cache line chứa trạng thái lock, tạo lưu lượng coherence.

Một số spin lock dùng kỹ thuật queueing để mỗi waiter chờ trên vị trí riêng hoặc giảm số lần tranh chấp trên một cache line. Tuy nhiên, queue lock có thêm metadata và yêu cầu quản lý node/lifetime đúng cách.

## 9. Blocking, park và wakeup diễn ra như thế nào?

Một cơ chế chờ bị chặn thường cần phối hợp ba việc:

1. **Đăng ký điều kiện chờ:** hệ thống ghi nhận thread/task đang đợi điều kiện hoặc tài nguyên.
2. **Park:** chuyển thread sang trạng thái không runnable hoặc suspend task.
3. **Waking:** bên thay đổi trạng thái gửi tín hiệu, unlock hoặc completion để waiter có thể tiếp tục.

~~~mermaid
sequenceDiagram
    participant W as Waiter
    participant Q as Wait queue / runtime
    participant O as Owner
    W->>Q: Đăng ký chờ
    W->>Q: Park
    O->>O: Hoàn tất và nhả tài nguyên
    O->>Q: Signal / wake
    Q-->>W: Đưa waiter về runnable
    W->>W: Được scheduler cấp CPU
    W->>O: Thử lấy tài nguyên lại
~~~

Waking không có nghĩa waiter lập tức sở hữu lock. Nó chỉ có nghĩa waiter có thể được chạy lại. Một thread khác có thể lấy tài nguyên trước, nên waiter phải kiểm tra điều kiện và thử lại.

### Spurious wakeup và kiểm tra điều kiện

Một số primitive có thể đánh thức waiter dù điều kiện mong muốn chưa đúng, hoặc signal có thể đến khi trạng thái đã thay đổi tiếp. Vì vậy, chờ điều kiện thường phải nằm trong vòng lặp:

~~~text
lock(mutex)
while not predicate():
    wait(condition, mutex)
use_shared_state()
unlock(mutex)
~~~

wait thường nhả mutex một cách nguyên tử khi bắt đầu chờ và lấy lại mutex trước khi trả về, theo hợp đồng của primitive. Sau khi thức dậy, code kiểm tra predicate lại vì signal chỉ là lời báo rằng trạng thái có thể đã thay đổi.

Không nên viết logic “nhận một signal thì chắc chắn điều kiện đúng” nếu API không bảo đảm điều đó.

## 10. Lost wakeup: lỗi phối hợp giữa kiểm tra và park

**Lost wakeup** xảy ra khi waiter bỏ lỡ tín hiệu đánh thức do việc kiểm tra điều kiện, đăng ký chờ và chuyển sang park không được phối hợp đúng.

Một chuỗi lỗi khái niệm:

1. Waiter kiểm tra thấy điều kiện chưa sẵn sàng.
2. Trước khi waiter đăng ký chờ, owner thay đổi điều kiện và gửi signal.
3. Không có waiter nào được ghi nhận tại thời điểm signal.
4. Waiter đăng ký chờ rồi park.
5. Không còn signal mới; waiter có thể ngủ vô thời hạn dù điều kiện đã đúng.

~~~mermaid
sequenceDiagram
    participant W as Waiter
    participant O as Signaler
    W->>W: Kiểm tra predicate = false
    O->>O: Đặt predicate = true
    O->>W: Signal trước khi W đăng ký
    W->>W: Đăng ký chờ và park
    Note over W: Không còn signal mới; waiter bị kẹt
~~~

Cách tránh:

- Bảo vệ predicate và thao tác chờ bằng cùng mutex theo hợp đồng condition variable.
- Dùng primitive wait/compare-and-park nguyên tử như futex-style API hoặc cơ chế tương đương.
- Với atomic wait, dùng đúng quy tắc kiểm tra giá trị và đánh thức của API.
- Không tự tách kiểm tra điều kiện và đăng ký ngủ nếu không có giao thức loại bỏ khoảng trống giữa hai bước.

## 11. Condition variable, semaphore và atomic wait

Các primitive có ngữ nghĩa khác nhau:

| Primitive | Mục đích | Cách suy nghĩ |
| --- | --- | --- |
| **Mutex** | Bảo vệ critical section và invariant | Một owner tại một thời điểm theo chính sách lock |
| **Condition variable** | Chờ một predicate liên quan trạng thái được bảo vệ | Wait trong vòng lặp; signal/broadcast báo trạng thái có thể thay đổi |
| **Semaphore** | Quản lý số lượng permit/tài nguyên hoặc tín hiệu đếm | Wait giảm permit; post/release tăng permit |
| **Atomic wait/notify** | Chờ giá trị atomic thay đổi mà không phải spin liên tục | Runtime/OS có thể park cho đến khi giá trị khác hoặc được notify |
| **Event/future completion** | Chờ một sự kiện hoặc kết quả hoàn tất | Có thể chờ một lần hoặc nhiều waiter tùy API |

Không dùng condition variable như một bộ đếm sự kiện nếu không có predicate hoặc trạng thái đi kèm. Signal có thể không được lưu lại cho waiter đến sau; semaphore thường phù hợp hơn khi cần lưu số permit/tín hiệu theo ngữ nghĩa đếm.

Atomic wait/notify cũng cần kiểm tra lại giá trị sau khi thức dậy. Notify không nhất thiết đồng nghĩa điều kiện nghiệp vụ đã được thỏa mãn.

## 12. Fairness: ai được đánh thức hoặc lấy tài nguyên trước?

Một lock có thể không bảo đảm waiter được phục vụ theo FIFO. Sau khi lock được nhả, thread mới đến có thể thắng race và lấy lock trước thread đã chờ lâu.

Các chính sách có thể gặp:

- **Unfair/competitive:** ưu tiên fast path và throughput; waiter đang ngủ có thể phải chờ thêm.
- **FIFO/fair queue:** phục vụ theo thứ tự đã đăng ký hoặc gần với thứ tự đó.
- **Adaptive handoff:** owner chuyển quyền trực tiếp hoặc đánh thức waiter theo heuristic.
- **Priority-aware:** lựa chọn theo mức ưu tiên hoặc chính sách scheduler.

Fairness có thể giảm starvation nhưng cũng có chi phí: thread được đánh thức có thể chưa chạy, lock handoff làm giảm cơ hội cho thread đang ở CPU, và FIFO có thể gây head-of-line blocking khi waiter đầu hàng đợi bị trì hoãn.

Nếu hệ thống cần bounded waiting hoặc SLA cho từng loại công việc, hãy chọn primitive và chính sách có bảo đảm phù hợp, thay vì giả định mọi mutex đều công bằng.

## 13. Priority inversion và owner không được chạy

Một vấn đề quan trọng khi chọn spin hay block là trạng thái của owner:

1. Thread L (ưu tiên thấp) giữ lock.
2. Thread H (ưu tiên cao) chờ lock.
3. Thread M (ưu tiên trung bình) liên tục được scheduler chạy.
4. L không có CPU để hoàn tất và nhả lock; H tiếp tục chờ.

Đây là priority inversion. Nếu H spin trong lúc L không được chạy, H còn tiêu thụ CPU và có thể làm tình hình xấu hơn.

Một số hệ thống hỗ trợ **priority inheritance**: tạm nâng ưu tiên của owner để nó có cơ hội chạy và nhả lock. Kỹ thuật này phụ thuộc scheduler và primitive lock; không phải lock nào cũng hỗ trợ.

Khi owner có thể bị preempt lâu hoặc có ưu tiên thấp hơn waiter, spin thường không có lợi. Cần xét scheduler, priority policy và thời gian owner có thể tiếp tục chạy.

## 14. Chờ chủ động không phải lúc nào cũng là chờ một lock

Busy waiting có thể dùng để chờ:

- Một bit trạng thái của thiết bị.
- Một thanh ghi thay đổi.
- Một atomic flag.
- Một slot trong ring buffer.
- Một completion counter.
- Một điều kiện trong vòng lặp điều khiển thời gian thực.

Trong một số môi trường nhúng hoặc driver, chờ chủ động ngắn có thể cần thiết vì không thể sleep trong ngữ cảnh hiện tại hoặc độ trễ đánh thức không chấp nhận được.

Nhưng nếu điều kiện chỉ có thể thay đổi khi một thread khác được chạy, spin trên cùng CPU hoặc trong critical section có thể ngăn chính bên tạo tiến triển thực hiện công việc đó. Cần hiểu ai làm thay đổi predicate và tài nguyên CPU của bên đó.

### Polling định kỳ và interrupt/event

Polling kiểm tra trạng thái theo chu kỳ; interrupt hoặc event báo khi trạng thái thay đổi. Polling có thể đơn giản và phản ứng nhanh nếu chu kỳ ngắn, nhưng tiêu thụ CPU và có thể bỏ lỡ hiệu quả năng lượng. Interrupt/event giảm polling nhưng có chi phí xử lý và độ trễ dispatch.

Lựa chọn phụ thuộc thiết bị, tần suất sự kiện, deadline và khả năng hỗ trợ của OS/driver.

## 15. Thời gian chờ, phân vị và contention

Thời gian chờ thường có phân bố lệch: nhiều lần lấy lock rất nhanh, nhưng một số ít lần chờ rất lâu. Trung bình có thể che giấu tail latency.

Nên đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Hold time p50/p95/p99** | Thời gian tài nguyên được giữ ở các phân vị |
| **Wait time p50/p95/p99** | Thời gian waiter chờ để lấy tài nguyên |
| **Spin duration** | Tổng thời gian hoặc số vòng spin trước khi lấy được lock/park |
| **Spin success rate** | Tỷ lệ waiter lấy được lock trong giai đoạn spin |
| **Park count / wake count** | Số lần thread phải ngủ và được đánh thức |
| **Wake-to-run latency** | Khoảng từ lúc được đánh thức đến lúc thực sự chạy |
| **Contention rate** | Tần suất có nhiều bên cùng tranh tài nguyên |
| **CPU time while waiting** | CPU bị tiêu thụ trong lúc chờ |
| **Throughput và tail latency** | Tác động cuối cùng lên năng lực và trải nghiệm xử lý |

Nếu spin success rate thấp và spin duration cao, hệ thống có thể đang đốt CPU trước khi cuối cùng vẫn phải park. Nếu wake-to-run latency cao, vấn đề có thể nằm ở scheduler hoặc oversubscription chứ không phải bản thân lock.

## 16. Benchmark và lựa chọn chính sách

Để so sánh spin, block và adaptive wait:

1. Dùng cùng critical section và cùng dữ liệu.
2. Thử cả tải ít contention lẫn tải cao.
3. Thay đổi số worker so với số CPU hiệu lực.
4. Mô phỏng owner chạy liên tục, bị preempt và giữ tài nguyên lâu.
5. Đo hold time, wait time, spin duration, park/wakeup và CPU time.
6. Đo throughput cùng latency p95/p99.
7. Lặp lại trên phần cứng và cấu hình triển khai thật.
8. Kiểm tra năng lượng/nhiệt nếu thiết bị có giới hạn điện năng.

Không nên chỉ benchmark một vòng lock/unlock trên một thread. Benchmark đó không thể hiện contention, scheduler, wakeup hoặc hành vi khi owner bị trì hoãn.

### Ví dụ lựa chọn

| Tình huống | Hướng ban đầu để thử | Điều cần xác nhận |
| --- | --- | --- |
| Lock bảo vệ vài thao tác trên dữ liệu trong RAM, ít tranh chấp | Mutex có fast path hoặc adaptive spin | Spin có giảm p99 mà không làm CPU tăng đáng kể không? |
| Lock giữ qua truy vấn mạng hoặc I/O | Blocking lock hoặc thiết kế lại để không giữ lock khi chờ | Owner có giữ tài nguyên trong suốt thời gian I/O không? |
| Nhiều worker hơn CPU được cấp | Blocking/parking, giới hạn concurrency | Waiter có đang làm owner thiếu CPU không? |
| Driver cần chờ bit thiết bị trong deadline ngắn | Poll/spin có giới hạn nếu API và ngữ cảnh cho phép | Có deadline, timeout và cách thoát an toàn không? |
| Tải biến động, thời gian chờ không ổn định | Adaptive wait hoặc primitive blocking được tối ưu | Ngưỡng thích ứng có hoạt động tốt qua các mức tải không? |

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| Spin vô hạn | Có thể tiêu thụ CPU vô hạn khi owner không tiến triển | Dùng spin có giới hạn rồi park; thêm timeout khi phù hợp |
| Spin trên cùng CPU với owner | Waiter có thể ngăn owner được chạy | Dùng block/park hoặc scheduler-aware policy |
| Chờ trong lúc giữ lock khác | Tạo vòng chờ và deadlock | Rút ngắn critical section, quy định thứ tự lock |
| Kiểm tra predicate rồi park không nguyên tử | Có thể lost wakeup | Dùng mutex/condition protocol hoặc atomic wait đúng API |
| Giả định wakeup đồng nghĩa điều kiện đúng | Spurious wakeup hoặc waiter khác có thể thắng | Kiểm tra predicate trong vòng lặp |
| Đánh thức tất cả waiter không cần thiết | Tạo thundering herd và contention | Chỉ signal số waiter cần thiết nếu semantics cho phép |
| Không giới hạn thời gian chờ | Task có thể giữ tài nguyên hoặc chờ vô hạn | Deadline, timeout, cancellation và cleanup |
| Chỉ đo thời gian trung bình | Tail latency và starvation bị che khuất | Theo dõi p95/p99, fairness và thời gian chờ cực đại |

## 18. Nguyên tắc thực hành

1. **Đo hold time trước:** thời gian tài nguyên bị giữ là đầu vào quan trọng để chọn spin hay block.
2. **Xét khả năng chạy của owner:** spin chỉ hữu ích khi owner có thể tiếp tục và nhả tài nguyên sớm.
3. **Giới hạn spin:** dùng số vòng hoặc thời gian tối đa, sau đó chuyển sang park nếu điều kiện chưa đổi.
4. **Không giữ lock qua I/O:** thiết kế lại để không giữ tài nguyên đồng bộ trong lúc chờ mạng, đĩa hoặc dịch vụ khác.
5. **Dùng primitive đúng ngữ nghĩa:** mutex bảo vệ critical section, condition variable chờ predicate, semaphore đếm permit, atomic wait chờ giá trị.
6. **Chống lost wakeup:** phối hợp kiểm tra predicate, đăng ký chờ và park theo một giao thức nguyên tử.
7. **Kiểm tra lại sau wakeup:** được đánh thức không có nghĩa đã lấy được tài nguyên.
8. **Xem xét fairness và priority:** bảo đảm waiter quan trọng không bị bỏ đói hoặc làm owner không được chạy.
9. **Đo cả CPU lẫn latency:** giảm wait time nhưng tăng CPU hoặc làm task khác chậm hơn chưa chắc là cải thiện.
10. **Benchmark trên workload thật:** contention, số CPU hiệu lực, scheduler và phần cứng làm thay đổi kết quả.

## 19. Bài tập tự kiểm tra

**Câu 1.** Chờ chủ động khác chờ bị chặn ở điểm nào?

**Gợi ý trả lời:** Spin tiếp tục chạy để kiểm tra điều kiện và tiêu thụ CPU; blocking/parking nhường CPU cho công việc khác rồi chờ được đánh thức.

**Câu 2.** Vì sao spin có thể phù hợp khi critical section rất ngắn?

**Gợi ý trả lời:** Nếu owner sắp nhả lock và đang chạy, waiter có thể lấy lock ngay mà tránh chi phí park/wakeup.

**Câu 3.** Vì sao spin có thể làm hệ thống chậm hơn khi oversubscription?

**Gợi ý trả lời:** Waiter tiêu thụ CPU mà owner cần để chạy và nhả lock; nhiều worker runnable còn làm tăng context switching và contention.

**Câu 4.** Hold time và wait time khác nhau như thế nào?

**Gợi ý trả lời:** Hold time là thời gian owner giữ tài nguyên; wait time là thời gian waiter chờ trước khi lấy được quyền.

**Câu 5.** Adaptive spinning hoạt động theo ý tưởng nào?

**Gợi ý trả lời:** Thử spin trong giới hạn ngắn để bắt trường hợp lock sắp được nhả; nếu chưa sẵn sàng thì park để tiết kiệm CPU.

**Câu 6.** Vì sao condition variable thường phải được dùng trong vòng lặp kiểm tra predicate?

**Gợi ý trả lời:** Có thể có spurious wakeup, tín hiệu không bảo đảm điều kiện còn đúng, hoặc waiter khác đã lấy tài nguyên trước.

**Câu 7.** Lost wakeup có thể xảy ra khi nào?

**Gợi ý trả lời:** Khi waiter kiểm tra điều kiện, signal xảy ra trước khi waiter đăng ký/park, rồi waiter ngủ mà không còn tín hiệu mới.

**Câu 8.** Nếu owner giữ lock trong lúc chờ RPC, nên ưu tiên spin hay block?

**Gợi ý trả lời:** Thường không nên spin vì hold time có thể dài và không dự đoán. Tốt hơn là tránh giữ lock qua RPC; nếu vẫn phải chờ, blocking phù hợp hơn.

**Câu 9.** Wakeup có nghĩa waiter đã sở hữu lock không?

**Gợi ý trả lời:** Không. Wakeup chỉ đưa waiter về trạng thái có thể chạy; waiter phải được scheduler cấp CPU và thử lấy tài nguyên lại.

## 20. Ghi nhớ

**Chờ chủ động** dùng CPU để kiểm tra điều kiện liên tục; **chờ bị chặn** nhường CPU và đợi được đánh thức. Spin có thể giảm độ trễ khi tài nguyên sắp được nhả, owner đang chạy và contention thấp. Blocking phù hợp hơn khi thời gian chờ dài, biến động hoặc có nhiều waiter. Cơ chế thích ứng có thể spin ngắn rồi park.

Hãy phân biệt **hold time** với **wait time**, xét liệu owner có thể tiếp tục chạy hay không, và đo cả CPU time, wakeup latency, throughput lẫn p95/p99. Không spin vô hạn, không giữ lock qua I/O, và luôn dùng giao thức wait/notify bảo đảm không mất tín hiệu. **Chính sách chờ tốt là chính sách phù hợp với thời gian giữ tài nguyên và trạng thái scheduler của workload thực tế.**
