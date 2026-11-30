# Lập lịch ưu tiên, có quyền ngắt và chuyển đổi luồng

Một máy tính có thể có hàng trăm luồng đang tồn tại nhưng chỉ có một số lõi CPU hữu hạn. Tại mỗi thời điểm, hệ điều hành phải quyết định luồng nào được chạy, luồng nào phải chờ và khi nào cần chuyển CPU sang luồng khác. Quyết định này ảnh hưởng trực tiếp đến độ phản hồi của giao diện, thời gian hoàn thành tác vụ, mức công bằng giữa các ứng dụng và khả năng đáp ứng deadline.

**Lập lịch ưu tiên (priority scheduling)** chọn luồng dựa trên mức ưu tiên mà hệ điều hành gán cho nó. Trong hệ thống **có quyền ngắt (preemptive)**, scheduler có thể tạm dừng luồng đang chạy để cấp CPU cho luồng có ưu tiên cao hơn hoặc để thực hiện chính sách chia sẻ CPU. Khi chuyển từ luồng này sang luồng khác, kernel thực hiện **chuyển đổi ngữ cảnh (context switch)**: lưu trạng thái thực thi của luồng cũ và khôi phục trạng thái của luồng mới.

Ba khái niệm này gắn chặt với nhau nhưng không đồng nghĩa. Ưu tiên quyết định thứ tự cạnh tranh CPU; preemption quyết định scheduler có thể lấy CPU khỏi luồng đang chạy vào thời điểm nào; context switch là công việc kỹ thuật cần làm để CPU tiếp tục thực thi một luồng khác. Bài học đi từ hàng đợi sẵn sàng và thuật toán ưu tiên đến starvation, priority inversion, lập lịch thời gian thực và cách quan sát hành vi trên Linux.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của scheduler, dispatcher, ready queue và trạng thái luồng.
2. Phân biệt lập lịch ưu tiên có quyền ngắt với không có quyền ngắt.
3. Tính thứ tự chạy, thời gian chờ và turnaround time trong một ví dụ lập lịch ưu tiên.
4. Mô tả các nguyên nhân dẫn đến preemption và phân biệt preemption với xử lý ngắt phần cứng.
5. Giải thích context switch gồm những công việc nào và vì sao nó có chi phí.
6. Nhận diện starvation, aging và priority inversion; mô tả priority inheritance.
7. Phân biệt chính sách lập lịch thông thường với chính sách thời gian thực.
8. Đọc các thông tin priority, policy và trạng thái luồng trên Linux.
9. Giải thích vì sao đặt priority cao cho mọi luồng không làm toàn hệ thống nhanh hơn.

## 1. Vì sao cần lập lịch luồng?

### 1.1. CPU là tài nguyên có giới hạn

Một tiến trình có thể có nhiều luồng, nhưng số luồng runnable thường lớn hơn số lõi CPU. Scheduler cần chọn một luồng trên mỗi CPU logic để thực thi. Những luồng còn lại có thể chờ trong hàng đợi sẵn sàng, chờ I/O hoặc chờ một sự kiện đồng bộ.

Ví dụ một máy có bốn lõi CPU và hai mươi luồng runnable. Tại một thời điểm, tối đa bốn luồng có thể thực thi trên bốn CPU logic đó; các luồng khác phải chờ hoặc được scheduler phân phối ở các khoảng thời gian tiếp theo.

**Lập lịch (scheduling)** là quyết định luồng nào được chạy và trong bao lâu. **Dispatching** là quá trình chuyển CPU sang luồng đã được chọn. Trong thực tế, kernel thường kết hợp các bước này trong scheduler và mã chuyển ngữ cảnh.

### 1.2. Mục tiêu của scheduler

Không có một chính sách lập lịch duy nhất tối ưu cho mọi hệ thống. Các mục tiêu thường gặp:

- **Response time:** thời gian từ khi có yêu cầu đến khi luồng bắt đầu phản hồi.
- **Turnaround time:** tổng thời gian từ khi tác vụ được đưa vào hệ thống đến khi hoàn thành.
- **Waiting time:** tổng thời gian luồng ở trạng thái sẵn sàng nhưng chưa được chạy.
- **Throughput:** số tác vụ hoàn thành trong một đơn vị thời gian.
- **Fairness:** phân phối CPU hợp lý giữa các luồng cạnh tranh.
- **Deadline:** hoàn thành công việc trước một mốc thời gian xác định.
- **Predictability:** độ biến thiên thời gian phản hồi thấp và có thể dự đoán.
- **CPU utilization:** giữ CPU bận với công việc hữu ích, hạn chế thời gian rỗi không cần thiết.

Các mục tiêu có thể xung đột. Ưu tiên một luồng tương tác có thể cải thiện response time của giao diện nhưng làm luồng nền chờ lâu hơn. Chính sách thời gian thực có thể ưu tiên deadline thay vì fairness tổng thể.

### 1.3. Trạng thái của một luồng

Một mô hình đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready
    Ready --> Running
    Running --> Ready: bị preempt / hết quantum
    Running --> Blocked: chờ I/O hoặc sự kiện
    Blocked --> Ready: sự kiện hoàn tất
    Running --> Terminated: kết thúc
    Terminated --> [*]
~~~

- **New:** luồng vừa được tạo, chưa sẵn sàng chạy.
- **Ready:** có thể chạy nhưng đang chờ CPU.
- **Running:** đang thực thi trên một CPU.
- **Blocked/Waiting:** đang chờ I/O, khóa, timer hoặc sự kiện.
- **Terminated:** đã kết thúc.

Tên trạng thái và chi tiết triển khai thay đổi theo hệ điều hành. Một luồng đang blocked không tranh CPU; khi sự kiện hoàn tất, nó chuyển về ready và có thể được scheduler chọn.

## 2. Priority scheduling là gì?

### 2.1. Mức ưu tiên quyết định thứ tự cạnh tranh

Trong lập lịch ưu tiên, mỗi luồng có một mức ưu tiên. Khi CPU cần chọn luồng tiếp theo, scheduler xét các luồng runnable và thường chọn luồng có ưu tiên cao nhất theo chính sách hiện hành.

Một số hệ thống dùng số nhỏ biểu thị ưu tiên cao; hệ thống khác dùng số lớn biểu thị ưu tiên cao. Vì vậy, khi đọc tài liệu hoặc công cụ, cần kiểm tra quy ước của hệ điều hành thay vì giả định con số càng lớn thì càng ưu tiên.

Ví dụ minh họa trong bài này quy ước:

- Priority 1: cao nhất.
- Priority 2: trung bình.
- Priority 3: thấp hơn.

~~~text
Ready queue theo mức ưu tiên (ví dụ minh họa)

Ưu tiên cao     P1: [Thread H] [Thread K]
                P2: [Thread M]
Ưu tiên thấp    P3: [Thread L] [Thread N]

Nếu CPU rảnh, scheduler chọn một luồng ở mức ưu tiên cao nhất
có thể chạy theo chính sách hiện hành.
~~~

Một số scheduler có hàng đợi riêng cho từng mức ưu tiên; một số dùng cây, heap hoặc cấu trúc khác. Hình trên mô tả ý tưởng, không khẳng định cấu trúc dữ liệu nội bộ của một hệ điều hành cụ thể.

### 2.2. Ưu tiên tĩnh và ưu tiên động

- **Static priority:** mức ưu tiên được cấu hình hoặc gán khi tạo luồng và ít thay đổi trong lúc chạy.
- **Dynamic priority:** scheduler có thể điều chỉnh mức ưu tiên hiệu dụng dựa trên hành vi, thời gian chờ, tương tác I/O, deadline hoặc chính sách hệ thống.

Ưu tiên động giúp hệ điều hành phản ứng với workload. Ví dụ, một luồng tương tác vừa thức dậy sau khi chờ I/O có thể được tăng cơ hội chạy để phản hồi nhanh. Một luồng dùng CPU liên tục có thể nhận cách phân phối khác tùy scheduler.

Cần phân biệt **base priority** với **effective/current priority**. Một luồng có mức ưu tiên cơ sở thấp có thể tạm thời được nâng ưu tiên do priority inheritance khi đang giữ khóa mà luồng ưu tiên cao cần.

### 2.3. Priority không phải mức sử dụng CPU

Ưu tiên cao không có nghĩa luồng luôn chạy hoặc được cấp CPU tuyệt đối. Luồng chỉ có thể chạy khi:

- Nó đang ở trạng thái runnable.
- Có CPU phù hợp và không bị ràng buộc bởi affinity hoặc giới hạn tài nguyên.
- Chính sách scheduler cho phép nó được chọn.
- Các luồng ưu tiên cao hơn hoặc điều kiện deadline không chiếm CPU theo cách ngăn nó chạy.

Một luồng ưu tiên cao đang blocked chờ mạng không thể sử dụng CPU. Ngược lại, một luồng ưu tiên thấp có thể chạy khi không có luồng ưu tiên cao nào sẵn sàng.

## 3. Lập lịch có quyền ngắt và không có quyền ngắt

### 3.1. Non-preemptive scheduling

Trong chính sách **không có quyền ngắt (non-preemptive)**, khi một luồng được cấp CPU, nó tiếp tục chạy cho đến khi:

- Tự kết thúc.
- Chủ động nhường CPU (yield).
- Chuyển sang trạng thái blocked để chờ sự kiện.
- Gặp một điểm mà chính sách cho phép scheduler chọn luồng khác.

Một luồng ưu tiên cao vừa trở nên runnable có thể phải chờ luồng hiện tại nhường CPU hoặc bị block. Điều này làm thời gian phản hồi khó dự đoán nếu luồng đang chạy dài.

~~~text
Non-preemptive priority (minh họa)

Thời gian:  0               6       9       11
            |---------------|-------|-------->
CPU:                A              B       C
                    B và C đã đến nhưng phải đợi A kết thúc
~~~

Ưu điểm là ít lần chuyển ngữ cảnh do ưu tiên mới xuất hiện; luồng đang chạy có thể hoàn thành đoạn công việc liên tục. Nhược điểm là một tác vụ dài có thể chặn tác vụ quan trọng vừa đến.

### 3.2. Preemptive scheduling

Trong chính sách **có quyền ngắt (preemptive)**, scheduler có thể tạm dừng luồng đang chạy để cấp CPU cho luồng khác. Một trường hợp phổ biến là luồng có ưu tiên cao hơn chuyển sang ready trong khi luồng ưu tiên thấp đang chạy.

~~~text
Preemptive priority (minh họa)

Thời gian:  0       2       5       7       11
            |-------|-------|-------|-------->
CPU:        A       B       C       A
                    ^       ^
                    |       |
              B đến và   C đến; B vẫn
              preempt A  có ưu tiên cao hơn
~~~

Preemption có thể cải thiện response time cho tác vụ quan trọng. Đổi lại, nó tạo thêm context switch, có thể làm giảm cache locality và khiến luồng bị ngắt nhiều lần khó hoàn thành đoạn công việc.

### 3.3. Những sự kiện có thể dẫn đến preemption

Một luồng đang chạy có thể bị scheduler thay thế khi:

1. Một luồng có ưu tiên cao hơn chuyển sang trạng thái ready.
2. Quantum/time slice của luồng hiện tại hết trong chính sách chia thời gian.
3. Luồng hiện tại block vì chờ I/O, khóa hoặc sự kiện.
4. Luồng chủ động gọi yield hoặc nhường CPU.
5. Một sự kiện đánh thức luồng khác và scheduler quyết định reschedule.
6. Scheduler cân bằng tải hoặc chuyển luồng sang CPU khác theo chính sách đa lõi.

Không phải mọi sự kiện đều bắt buộc gây context switch ngay lập tức. Kernel có thể hoãn reschedule đến điểm an toàn hoặc thời điểm cho phép preemption, tùy trạng thái kernel và kiến trúc.

### 3.4. Preemption khác interrupt

**Interrupt (ngắt phần cứng)** là tín hiệu từ thiết bị hoặc bộ điều khiển khiến CPU chuyển sang xử lý một sự kiện bất đồng bộ. **Preemption** là quyết định lập lịch tạm dừng một luồng để chạy luồng khác.

Một interrupt timer có thể làm kernel kiểm tra xem có cần reschedule hay không. Nhưng interrupt handler không đồng nghĩa với một context switch giữa hai luồng người dùng. Interrupt có thể được xử lý rồi CPU quay lại luồng cũ nếu không có lý do lập lịch khác.

Trên hệ thống có interrupt, một số công việc được thực hiện trong interrupt context hoặc deferred work; scheduler quyết định luồng nào chạy sau đó. Không nên dùng hai từ interrupt và preemption thay thế cho nhau.

## 4. Time slice và Round Robin trong cùng mức ưu tiên

### 4.1. Quantum/time slice

**Time slice (quantum)** là khoảng thời gian CPU được cấp cho một luồng trước khi scheduler có thể đánh giá lại việc phân phối CPU. Một số chính sách dùng quantum rõ ràng; một số scheduler hiện đại dùng thời gian chạy mục tiêu hoặc cơ chế chia sẻ có trọng số thay vì một quantum cố định đơn giản.

Quantum ngắn có thể:

- Cải thiện độ phản hồi khi nhiều luồng cùng mức ưu tiên.
- Giúp các luồng có cơ hội chạy thường xuyên hơn.
- Tăng số lần chuyển ngữ cảnh và overhead.

Quantum dài có thể:

- Giảm overhead chuyển đổi.
- Tăng thời gian một luồng chạy liên tục.
- Làm luồng khác phải chờ lâu hơn.

Không có một giá trị quantum tối ưu cho mọi workload. Hệ điều hành thường tự điều chỉnh hoặc áp dụng chính sách theo loại scheduler.

### 4.2. Round Robin

**Round Robin (RR)** chia CPU luân phiên giữa các luồng cùng mức ưu tiên. Khi một luồng dùng hết quantum mà vẫn runnable, nó được đưa về cuối hàng đợi của mức đó để luồng kế tiếp có cơ hội chạy.

~~~text
Cùng một mức ưu tiên, quantum = 4 ms

CPU: | Thread A | Thread B | Thread C | Thread A | ...
       0-4 ms     4-8 ms     8-12 ms    12-16 ms
~~~

Round Robin giúp tránh một luồng cùng mức ưu tiên chiếm CPU vô hạn nếu các luồng đều runnable. Tuy nhiên, RR không tự giải quyết starvation giữa các mức ưu tiên khác nhau: một luồng mức thấp vẫn có thể không được chạy nếu mức cao liên tục có việc.

### 4.3. Kết hợp priority và Round Robin

Một chính sách có thể chọn mức ưu tiên cao nhất trước, sau đó dùng RR bên trong mức đó:

1. Tìm mức ưu tiên cao nhất đang có luồng ready.
2. Chọn luồng đầu hàng đợi của mức đó.
3. Cho chạy trong quantum hoặc đến khi block/yield/bị preempt.
4. Nếu hết quantum mà vẫn runnable, chuyển luồng xuống cuối hàng đợi cùng mức.
5. Lặp lại khi scheduler cần chọn luồng tiếp theo.

Đây là mô hình dễ hiểu cho hệ thống priority-based RR. Scheduler thực tế có thể thêm fairness, boost, deadline và các quy tắc khác.

## 5. Ví dụ tính lịch ưu tiên có quyền ngắt

Giả sử ba luồng đến theo bảng dưới đây. Số priority nhỏ hơn biểu thị ưu tiên cao hơn trong ví dụ:

| Luồng | Arrival time | CPU burst | Priority |
| --- | ---: | ---: | ---: |
| A | 0 | 6 ms | 3 |
| B | 2 | 3 ms | 1 |
| C | 3 | 2 ms | 2 |

Giả sử chỉ có một CPU, bỏ qua chi phí context switch và dùng preemptive priority scheduling.

### 5.1. Xây dựng lịch chạy

- Tại \(t=0\), chỉ A sẵn sàng nên A bắt đầu chạy.
- Tại \(t=2\), B đến với priority 1 cao hơn A (priority 3), nên A bị preempt và B chạy.
- Tại \(t=3\), C đến với priority 2. B vẫn có ưu tiên cao hơn C nên tiếp tục chạy.
- Tại \(t=5\), B hoàn thành. C có ưu tiên cao hơn A nên chạy từ 5 đến 7.
- Tại \(t=7\), C hoàn thành; A chạy phần CPU còn lại đến \(t=11\).

~~~text
Thời gian (ms)
0       2           5       7           11
|--- A ---|---- B ----|-- C --|---- A ----|
          ^           ^       ^
       B đến        B xong   C xong
       A bị ngắt    C chạy   A tiếp tục
~~~

### 5.2. Tính thời gian hoàn thành và chờ

Công thức:

\[
Turnaround = Completion - Arrival
\]

\[
Waiting = Turnaround - CPU\ Burst
\]

| Luồng | Completion | Turnaround | CPU burst | Waiting |
| --- | ---: | ---: | ---: | ---: |
| A | 11 ms | \(11-0=11\) ms | 6 ms | \(11-6=5\) ms |
| B | 5 ms | \(5-2=3\) ms | 3 ms | \(3-3=0\) ms |
| C | 7 ms | \(7-3=4\) ms | 2 ms | \(4-2=2\) ms |

Thời gian chờ trung bình:

\[
\frac{5+0+2}{3}=\frac{7}{3}\approx 2{,}33\ \text{ms}
\]

B được phản hồi ngay khi đến vì có ưu tiên cao nhất. A phải chờ trong lúc B và C chạy. Đây là đánh đổi điển hình của lập lịch ưu tiên: cải thiện thời gian phản hồi của luồng quan trọng có thể làm tăng thời gian chờ của luồng ưu tiên thấp.

### 5.3. Nếu dùng non-preemptive priority

Nếu A không bị preempt, nó chạy hết burst từ 0 đến 6. Sau đó B chạy từ 6 đến 9, rồi C từ 9 đến 11. B đến lúc 2 nhưng phải đợi A hoàn thành.

~~~text
Non-preemptive:
0           6       9       11
|----- A -----|-- B --|-- C --|
              B và C chờ A kết thúc
~~~

B có priority cao nhất nhưng không thể giành CPU ngay. Ví dụ này cho thấy khác biệt cốt lõi giữa chính sách ưu tiên có quyền ngắt và không có quyền ngắt.

## 6. Chi phí chuyển đổi ngữ cảnh (context switch)

### 6.1. Kernel phải lưu và khôi phục những gì?

Khi CPU ngừng thực thi luồng A và chuyển sang luồng B, kernel cần bảo đảm A có thể tiếp tục đúng vị trí sau này và B tiếp tục từ trạng thái đã lưu.

Thông tin thường liên quan:

- General-purpose registers.
- Instruction pointer/program counter.
- Stack pointer.
- Trạng thái flags và một số thanh ghi kiến trúc.
- Trạng thái floating-point/SIMD khi cần.
- Thông tin scheduling và trạng thái luồng.
- Không gian địa chỉ hoặc thông tin bảo vệ bộ nhớ nếu chuyển sang tiến trình khác.

Trình tự chính xác phụ thuộc kiến trúc CPU, ABI và kernel. Một số trạng thái được lưu bằng phần cứng khi vào kernel; một số do mã kernel quản lý.

### 6.2. Chuyển luồng trong cùng tiến trình và khác tiến trình

Khi chuyển giữa hai luồng cùng tiến trình:

- Hai luồng chia sẻ không gian địa chỉ, code, heap và nhiều tài nguyên tiến trình.
- Mỗi luồng vẫn có register state và stack riêng.
- Kernel cần đổi trạng thái thực thi nhưng thường không phải đổi sang một address space hoàn toàn khác.

Khi chuyển giữa hai tiến trình:

- Không gian địa chỉ có thể thay đổi.
- Kernel phải bảo đảm TLB và mapping tương ứng đúng tiến trình.
- Có thể phát sinh chi phí liên quan đến page table, TLB và cache locality.

CPU hiện đại có ASID/PCID hoặc cơ chế tương tự để giảm việc xóa TLB không cần thiết, nhưng không loại bỏ mọi chi phí khi đổi tiến trình.

### 6.3. Vì sao context switch có overhead?

Context switch không thực hiện công việc nghiệp vụ của ứng dụng nhưng cần CPU để lưu/khôi phục trạng thái và chạy kernel scheduler. Sau chuyển đổi, luồng mới có thể không có dữ liệu trong cache gần CPU; TLB hoặc cache line cần được nạp lại.

Chi phí có thể gồm:

- Thời gian thực thi mã kernel.
- Cache miss do working set khác nhau.
- TLB miss hoặc invalidation liên quan.
- Đồng bộ giữa các CPU.
- Mất locality khi luồng chuyển sang CPU khác.
- Chi phí lịch trình và wakeup.

Không có một con số context switch cố định áp dụng cho mọi máy. Chi phí phụ thuộc CPU, kernel, trạng thái cache/TLB, việc đổi address space, thiết bị và tải hệ thống.

### 6.4. Context switch khác mode switch

**Mode switch** là chuyển giữa user mode và kernel mode, ví dụ khi ứng dụng gọi system call. **Context switch** là chuyển thực thi từ một luồng sang luồng khác.

Một system call có thể vào kernel rồi quay lại cùng luồng mà không chuyển sang luồng khác. Ngược lại, một context switch thường cần vào kernel để scheduler chọn luồng mới. Hai khái niệm liên quan nhưng không giống nhau.

## 7. Starvation và aging

### 7.1. Starvation là gì?

**Starvation (đói CPU)** xảy ra khi một luồng runnable phải chờ quá lâu hoặc không bao giờ được chạy vì các luồng khác liên tục được ưu tiên hơn.

Ví dụ, scheduler luôn chọn luồng priority 1 trước priority 2. Nếu luôn có ít nhất một luồng priority 1 runnable, luồng priority 2 có thể không bao giờ được cấp CPU. Luồng mức thấp vẫn tồn tại, không bị kết thúc, nhưng không có tiến triển.

Starvation khác với deadlock:

- Starvation: luồng có thể chạy nếu được scheduler cấp CPU nhưng liên tục bị bỏ qua.
- Deadlock: các luồng chờ lẫn nhau hoặc chờ tài nguyên theo chu trình, không thể tự tiến triển.

### 7.2. Aging giảm starvation

**Aging** là kỹ thuật tăng dần ưu tiên hiệu dụng của luồng khi nó chờ lâu. Một luồng ưu tiên thấp sau khi chờ đủ lâu có thể được nâng lên để cuối cùng có cơ hội chạy.

~~~text
Ban đầu:
Thread A: priority 1
Thread B: priority 3, chờ lâu

Sau một khoảng chờ:
Thread B được aging lên priority 2

Sau thời gian tiếp theo:
Thread B có thể được nâng tiếp theo chính sách
~~~

Aging giúp cân bằng fairness và ưu tiên. Tuy nhiên, scheduler phải đặt giới hạn để aging không phá vỡ các bảo đảm thời gian thực hoặc khiến luồng quan trọng mất ưu tiên cần thiết.

### 7.3. Những cách giảm starvation khác

- Dùng Round Robin trong cùng mức ưu tiên.
- Giới hạn thời gian CPU liên tục của một nhóm.
- Điều chỉnh ưu tiên động theo thời gian chờ và mức sử dụng CPU.
- Dùng quota hoặc nhóm điều khiển tài nguyên.
- Thiết kế workload để tránh liên tục tạo luồng ưu tiên cao không giới hạn.

## 8. Priority inversion và priority inheritance

### 8.1. Priority inversion là gì?

**Priority inversion (đảo ngược ưu tiên)** xảy ra khi một luồng ưu tiên cao bị chặn bởi luồng ưu tiên thấp đang giữ tài nguyên mà luồng cao cần. Trong thời gian đó, một luồng ưu tiên trung bình có thể chiếm CPU, khiến luồng thấp không chạy để nhả khóa. Kết quả là luồng ưu tiên cao bị trì hoãn bởi luồng có ưu tiên thấp hơn một cách gián tiếp.

Ví dụ ba luồng:

- **L:** ưu tiên thấp, đang giữ mutex M.
- **H:** ưu tiên cao, cần mutex M nên bị block chờ L.
- **M:** ưu tiên trung bình, không cần mutex M nhưng vẫn runnable.

~~~text
1. L chạy và khóa mutex M.
2. H thức dậy, cần M, bị block chờ L nhả khóa.
3. M trở thành runnable và preempt L.
4. L không được CPU nên không thể nhả M.
5. H tiếp tục phải chờ dù H có ưu tiên cao nhất.
~~~

Đây là priority inversion: luồng trung bình làm trì hoãn luồng thấp đang giữ khóa, từ đó gián tiếp trì hoãn luồng cao.

### 8.2. Priority inheritance

**Priority inheritance** cho phép luồng đang giữ mutex tạm thời kế thừa mức ưu tiên của luồng ưu tiên cao đang chờ mutex đó.

Trong ví dụ trên:

1. L giữ mutex M.
2. H cần M và bị block.
3. Kernel/runtime nâng effective priority của L lên mức phù hợp với H.
4. L được scheduler ưu tiên chạy, hoàn tất vùng tới hạn và nhả M.
5. H nhận mutex và tiếp tục.
6. Khi L nhả mutex, ưu tiên của L được khôi phục theo quy tắc hệ thống.

Priority inheritance giúp giảm thời gian đảo ngược ưu tiên. Nó không loại bỏ mọi loại chờ và phải được hỗ trợ bởi mutex/runtime hoặc kernel. Với mutex thông thường, không nên giả định priority inheritance tự động bật.

### 8.3. Priority ceiling

Một cơ chế khác là **priority ceiling protocol**. Mỗi mutex hoặc tài nguyên được gán một ceiling dựa trên mức ưu tiên cao nhất của các luồng có thể sử dụng nó. Khi luồng khóa tài nguyên, effective priority của nó có thể được nâng theo quy tắc ceiling.

Priority ceiling được dùng trong một số hệ thống thời gian thực để giới hạn blocking và giảm khả năng deadlock theo mô hình đã xác định. Cấu hình sai ceiling hoặc dùng sai giao thức vẫn có thể tạo lỗi.

### 8.4. Cách hạn chế priority inversion trong thiết kế

- Giữ vùng tới hạn ngắn; không thực hiện I/O hoặc chờ lâu khi đang giữ mutex.
- Dùng mutex hỗ trợ priority inheritance khi yêu cầu hệ thống cần điều đó.
- Thiết kế thứ tự khóa nhất quán để giảm deadlock.
- Tránh giữ khóa qua callback hoặc lời gọi không kiểm soát thời gian.
- Đo thời gian chờ khóa và thời gian giữ khóa.
- Với hệ thống hard real-time, phân tích worst-case blocking thay vì chỉ đo trung bình.

## 9. Lập lịch thời gian thực

### 9.1. Ưu tiên cao không tự tạo ra bảo đảm deadline

Hệ thống thời gian thực quan tâm thời điểm hoàn thành, không chỉ tốc độ trung bình. Một tác vụ có thể hoàn thành rất nhanh trong đa số lần nhưng thỉnh thoảng trễ deadline; với hệ thống điều khiển, sự trễ hiếm hoi đó có thể nghiêm trọng.

- **Soft real-time:** trễ deadline làm giảm chất lượng nhưng chưa chắc gây hỏng hệ thống.
- **Hard real-time:** deadline là ràng buộc nghiêm ngặt; trễ deadline được xem là thất bại hệ thống theo yêu cầu thiết kế.

Để bảo đảm deadline, cần phân tích worst-case execution time (WCET), blocking, interrupt latency, scheduling overhead và tải cạnh tranh. Chỉ đặt priority cao không đủ.

### 9.2. Fixed-priority scheduling

Trong lập lịch ưu tiên cố định, mỗi tác vụ được gán một mức ưu tiên không đổi hoặc gần như cố định. Scheduler chọn tác vụ runnable có ưu tiên cao nhất.

Một thuật toán kinh điển là **Rate Monotonic Scheduling (RMS)**: tác vụ có chu kỳ ngắn hơn được gán ưu tiên cao hơn. RMS thường được phân tích cho tập tác vụ tuần hoàn với các giả định như deadline bằng period và chi phí thực thi bị chặn.

RMS dễ triển khai và phân tích trong một số mô hình, nhưng cần kiểm tra điều kiện khả thi; không thể chỉ nhìn chu kỳ rồi kết luận mọi tác vụ sẽ đáp ứng deadline.

### 9.3. Earliest Deadline First (EDF)

**EDF** chọn tác vụ có absolute deadline gần nhất trong số các tác vụ sẵn sàng. Ưu tiên hiệu dụng thay đổi theo deadline, nên đây là một chiến lược dynamic priority.

Trong mô hình một CPU lý tưởng với giả định chuẩn về tác vụ độc lập và preemption, EDF có thể đạt mức sử dụng CPU tối đa cho tập tác vụ phù hợp. Trong hệ thống thực tế, overhead, blocking, tài nguyên chia sẻ, interrupt và đa lõi làm phân tích phức tạp hơn.

### 9.4. Deadline, period và runtime

Một tác vụ thời gian thực thường được mô tả bằng:

- **Period (T):** khoảng thời gian giữa các lần phát hành tác vụ.
- **Deadline (D):** thời điểm phải hoàn thành tính từ mốc phát hành hoặc theo lịch tuyệt đối.
- **Execution time (C):** lượng CPU cần dùng trong một lần thực hiện.
- **Release time:** thời điểm tác vụ trở nên sẵn sàng.
- **Jitter:** biến thiên thời điểm phát hành hoặc thời gian phản hồi.

Một kiểm tra đơn giản là \(C \leq D\), nhưng điều này chưa đủ khi có nhiều tác vụ cạnh tranh. Cần tính tổng tải CPU, blocking, deadline tương đối và quy tắc lập lịch.

## 10. Chính sách lập lịch trên Linux

Linux có nhiều scheduler class. Chính sách được chọn ảnh hưởng cách scheduler xử lý luồng và cách diễn giải priority.

### 10.1. SCHED_OTHER

SCHED_OTHER (còn gọi SCHED_NORMAL) là chính sách thông thường cho nhiều tiến trình/luồng người dùng. Nó hướng tới chia sẻ CPU công bằng, không phải một hàng đợi fixed-priority đơn giản.

Giá trị nice ảnh hưởng trọng số chia sẻ CPU giữa các luồng thuộc nhóm lập lịch thông thường:

- Nice thường nằm trong khoảng -20 đến +19.
- Giá trị thấp hơn thường có trọng số cao hơn.
- Nice không giống realtime priority và không bảo đảm một luồng luôn preempt mọi luồng nice cao hơn.

Các kernel Linux hiện đại có thể dùng scheduler công bằng với thuật toán nội bộ thay đổi theo phiên bản; không nên suy ra toàn bộ hành vi từ một mô hình quantum cố định.

### 10.2. SCHED_FIFO

SCHED_FIFO thuộc nhóm real-time fixed priority:

- Luồng runnable có RT priority cao hơn được chọn trước luồng RT priority thấp hơn.
- Luồng đang chạy thường tiếp tục cho đến khi block, yield, kết thúc hoặc bị luồng RT priority cao hơn preempt.
- Các luồng cùng priority FIFO được xử lý theo hàng đợi; luồng không tự bị đưa xuống cuối chỉ vì đã chạy một khoảng thời gian như RR.

Một luồng SCHED_FIFO chạy vòng lặp không block/yield có thể chiếm CPU và làm các luồng thông thường không tiến triển. Vì vậy, dùng chính sách này cần thiết kế cẩn thận.

### 10.3. SCHED_RR

SCHED_RR tương tự SCHED_FIFO nhưng các luồng cùng RT priority được chia time quantum. Khi hết quantum, luồng runnable được đưa về cuối hàng đợi cùng mức ưu tiên.

SCHED_RR giúp chia CPU giữa các luồng realtime có cùng priority; luồng RT priority cao hơn vẫn có thể preempt luồng priority thấp hơn.

### 10.4. SCHED_DEADLINE

SCHED_DEADLINE cho phép khai báo các tham số như runtime, deadline và period theo mô hình deadline scheduling của Linux. Scheduler dùng cơ chế dựa trên deadline và admission control để kiểm tra khả năng nhận tác vụ theo giới hạn hệ thống.

Không nên cấu hình tùy tiện runtime/deadline/period. Tham số sai có thể làm hệ thống không đáp ứng yêu cầu hoặc khiến thao tác đặt policy thất bại. Cần đọc tài liệu kernel phù hợp phiên bản và phân tích tải.

### 10.5. So sánh khái quát

| Policy Linux | Cách phân phối | Phù hợp với |
| --- | --- | --- |
| SCHED_OTHER | Chia sẻ CPU công bằng theo trọng số | Ứng dụng thông thường |
| SCHED_BATCH | Hành vi hướng batch, ít nhạy với tương tác | Tác vụ nền thiên về CPU |
| SCHED_IDLE | Ưu tiên rất thấp | Công việc nền có thể trì hoãn |
| SCHED_FIFO | Fixed RT priority, không quantum RR trong cùng mức | Tác vụ thời gian thực đã phân tích |
| SCHED_RR | Fixed RT priority, RR giữa luồng cùng mức | Tác vụ RT cần chia sẻ CPU cùng priority |
| SCHED_DEADLINE | Dựa trên runtime/deadline/period | Workload có deadline được mô hình hóa |

Chi tiết policy, giới hạn và hành vi phụ thuộc kernel, cấu hình và quyền của tiến trình. Các policy realtime có thể cần quyền như CAP_SYS_NICE hoặc giới hạn RLIMIT_RTPRIO phù hợp.

## 11. Priority trên Windows và khác biệt giữa hệ điều hành

Windows dùng các process priority class và thread priority level để xác định base priority của luồng. Scheduler có thể áp dụng dynamic boost cho một số luồng để cải thiện responsiveness, ví dụ sau khi chờ I/O hoặc sự kiện tương tác.

Một số khái niệm Windows:

- Process priority class: nhóm ưu tiên của tiến trình.
- Thread priority: mức ưu tiên tương đối của luồng trong tiến trình.
- Base priority: ưu tiên cơ sở được tính từ process class và thread priority.
- Dynamic boost: điều chỉnh tạm thời theo chính sách scheduler.
- Realtime priority class: nhóm ưu tiên rất cao, cần thận trọng vì có thể ảnh hưởng hệ thống.

Windows và Linux không dùng cùng thang số hoặc cùng semantics. Không thể lấy giá trị nice của Linux rồi quy đổi trực tiếp sang priority level Windows. Cần dùng API và tài liệu của đúng hệ điều hành.

## 12. Lập lịch trên hệ thống đa lõi

### 12.1. Một luồng chạy trên một CPU tại một thời điểm

Một luồng phần mềm thông thường không chạy đồng thời trên hai lõi CPU. Trên hệ thống nhiều lõi, nhiều luồng có thể chạy song song, mỗi luồng trên một CPU logic. Scheduler quyết định vị trí chạy và có thể chuyển luồng giữa các CPU.

### 12.2. CPU affinity

**CPU affinity** giới hạn tập CPU mà một luồng được phép chạy. Affinity có thể giúp:

- Giữ locality của cache.
- Hạn chế luồng chạy trên CPU không phù hợp.
- Phân vùng workload.
- Hỗ trợ phân tích hiệu năng hoặc yêu cầu thiết bị.

Nhưng affinity quá chặt có thể gây mất cân bằng: một CPU bận trong khi CPU khác rảnh nhưng luồng không được phép chạy ở đó.

### 12.3. Load balancing và migration

Scheduler có thể di chuyển luồng runnable giữa các CPU để cân bằng tải. Việc di chuyển giúp tận dụng lõi rảnh nhưng có thể làm mất cache locality và khiến luồng phải nạp lại dữ liệu.

Trên hệ thống NUMA, vị trí CPU và vị trí RAM cũng quan trọng. Một luồng bị chuyển sang socket khác có thể phải truy cập dữ liệu remote, làm tăng độ trễ và tải interconnect.

### 12.4. Ưu tiên trên nhiều lõi phức tạp hơn

Trên một CPU đơn, có thể hình dung một hàng đợi toàn cục. Trên nhiều CPU, scheduler còn cần xử lý:

- Run queue riêng theo CPU hoặc cấu trúc phân phối khác.
- Cân bằng tải và migration.
- Affinity và CPU isolation.
- Đồng bộ khi luồng được đánh thức trên CPU khác.
- Cạnh tranh cache, bộ nhớ và thiết bị.
- Khác biệt hiệu năng giữa các lõi trên kiến trúc heterogeneous.

Vì thế, ưu tiên cao không bảo đảm luồng chạy trên lõi nhanh nhất hoặc nhận toàn bộ tài nguyên hệ thống.

## 13. Ví dụ C: đặt policy và priority cho pthread

POSIX threads cho phép ứng dụng yêu cầu policy và priority khi tạo luồng. Ví dụ sau minh họa tạo một luồng với SCHED_RR. Trên Linux, việc tạo luồng realtime thường cần quyền hoặc giới hạn phù hợp; nếu không, pthread_create có thể trả EPERM.

Lưu thành rr_thread.c:

~~~c
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>

static void *worker(void *arg) {
    (void)arg;

    int policy;
    struct sched_param param;

    int rc = pthread_getschedparam(pthread_self(), &policy, &param);
    if (rc != 0) {
        fprintf(stderr, "pthread_getschedparam: %s\n", strerror(rc));
        return NULL;
    }

    printf("Worker policy=%d, priority=%d\n",
           policy, param.sched_priority);
    return NULL;
}

int main(void) {
    pthread_attr_t attr;
    pthread_t thread;
    struct sched_param param;

    int min_priority = sched_get_priority_min(SCHED_RR);
    int max_priority = sched_get_priority_max(SCHED_RR);

    if (min_priority == -1 || max_priority == -1) {
        perror("sched_get_priority");
        return 1;
    }

    param.sched_priority = min_priority;

    int rc = pthread_attr_init(&attr);
    if (rc != 0) {
        fprintf(stderr, "pthread_attr_init: %s\n", strerror(rc));
        return 1;
    }

    rc = pthread_attr_setinheritsched(&attr, PTHREAD_EXPLICIT_SCHED);
    if (rc == 0) {
        rc = pthread_attr_setschedpolicy(&attr, SCHED_RR);
    }
    if (rc == 0) {
        rc = pthread_attr_setschedparam(&attr, &param);
    }
    if (rc != 0) {
        fprintf(stderr, "pthread attributes: %s\n", strerror(rc));
        pthread_attr_destroy(&attr);
        return 1;
    }

    rc = pthread_create(&thread, &attr, worker, NULL);
    pthread_attr_destroy(&attr);

    if (rc != 0) {
        fprintf(stderr, "pthread_create: %s\n", strerror(rc));
        fprintf(stderr, "Realtime scheduling may require permission.\n");
        return 1;
    }

    pthread_join(thread, NULL);
    return 0;
}
~~~

Biên dịch:

~~~sh
gcc -Wall -Wextra -pthread rr_thread.c -o rr_thread
~~~

Chương trình chọn priority thấp nhất hợp lệ của SCHED_RR để minh họa API, không phải khuyến nghị cấu hình cho ứng dụng thực tế. Nếu tạo luồng thất bại với EPERM, hãy kiểm tra quyền và giới hạn realtime của môi trường. Không nên chạy chương trình với quyền root chỉ để bỏ qua lỗi mà chưa hiểu tác động của realtime scheduling.

Các hàm pthread trả mã lỗi trực tiếp; vì vậy ví dụ dùng strerror(rc) để hiển thị lỗi. Điều này khác nhiều hàm POSIX trả -1 và đặt errno.

## 14. Quan sát priority và trạng thái luồng trên Linux

Một số công cụ hữu ích:

~~~sh
# Xem thread, policy class, realtime priority, nice và trạng thái
ps -eLo pid,tid,cls,rtprio,pri,ni,stat,comm

# Xem các luồng của một tiến trình
ps -L -p 1234 -o pid,tid,psr,cls,rtprio,pri,ni,stat,comm

# Xem policy và priority hiện tại của một PID
chrt -p 1234

# Xem các luồng theo dạng cây trong top
top -H -p 1234
~~~

Thay PID mẫu bằng PID thật.

Một số trường thường gặp:

- **PID:** định danh tiến trình.
- **TID:** định danh luồng trên Linux.
- **CLS:** lớp lập lịch.
- **RTPRIO:** realtime priority nếu áp dụng.
- **PRI:** mức ưu tiên hiển thị theo quy ước của công cụ.
- **NI:** giá trị nice.
- **STAT:** trạng thái luồng.
- **PSR:** CPU logic mà luồng đang hoặc gần đây được chạy trên đó.

Các công cụ có cách trình bày và quy ước riêng; không nên so trực tiếp cột PRI giữa các hệ điều hành hoặc giữa các công cụ mà không đọc tài liệu. chrt -p ở dạng truy vấn giúp xem policy/priority; các tùy chọn khác của chrt có thể thay đổi chính sách và cần thận trọng.

Để phân tích sâu hơn, có thể dùng perf sched nếu kernel và công cụ hỗ trợ:

~~~sh
perf sched record -- ./program
perf sched timehist
~~~

Các lệnh này giúp quan sát lịch chạy, thời gian chờ và chuyển đổi luồng. Kết quả cần được diễn giải cùng workload, CPU affinity và trạng thái I/O; một luồng chờ lâu không nhất thiết do priority thấp, có thể nó đang blocked trên khóa hoặc thiết bị.

## 15. Thiết kế ứng dụng có nhiều mức ưu tiên

### 15.1. Không đặt mọi luồng ở mức cao nhất

Nếu mọi luồng đều có priority cao, scheduler mất khả năng phân biệt công việc quan trọng. Một luồng nền có thể chiếm CPU và làm luồng xử lý sự kiện hoặc tác vụ thời gian thực chờ.

Nên phân loại công việc theo nhu cầu:

- Luồng tương tác cần phản hồi nhanh nhưng thường không cần realtime cứng.
- Luồng xử lý nền có thể chờ khi hệ thống bận.
- Luồng I/O có thể block và thức dậy theo sự kiện.
- Luồng realtime cần deadline và worst-case latency được phân tích.

### 15.2. Giữ công việc ưu tiên cao ngắn và có thể dự đoán

Luồng ưu tiên cao nên:

- Tránh vòng lặp CPU không giới hạn.
- Hạn chế cấp phát động hoặc thao tác có thời gian không dự đoán được trong đoạn nhạy thời gian.
- Giữ mutex trong thời gian ngắn.
- Không thực hiện I/O đồng bộ kéo dài trong khi giữ tài nguyên.
- Có cơ chế timeout, watchdog hoặc giới hạn công việc.
- Nhường CPU khi không còn công việc cần xử lý.

### 15.3. Đừng dùng priority để thay thế đồng bộ

Ưu tiên chỉ quyết định ai được chạy khi tranh CPU. Nó không bảo vệ dữ liệu dùng chung và không ngăn race condition. Nếu hai luồng cùng cập nhật một biến, vẫn cần mutex, atomic hoặc một thiết kế ownership phù hợp.

Tương tự, nâng priority của một luồng đang chờ I/O không làm thiết bị hoàn tất nhanh hơn. Khi luồng blocked, nút thắt có thể nằm ở ổ đĩa, mạng, khóa hoặc dịch vụ khác.

### 15.4. Đo response time và thời gian chờ

Khi tối ưu, nên ghi nhận:

- Thời điểm luồng được đánh thức.
- Thời điểm luồng thực sự bắt đầu chạy.
- Thời gian CPU thực dùng.
- Thời gian blocked và nguyên nhân chờ.
- Số lần preempt/context switch.
- p50, p95, p99 response time.
- Thời gian giữ khóa và chờ khóa.

Một mức priority mới chỉ hữu ích nếu cải thiện chỉ số mục tiêu mà không làm các luồng khác suy giảm ngoài giới hạn cho phép.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Mọi luồng đều ưu tiên cao | Luồng nền có thể chiếm CPU, giảm khả năng phân biệt công việc | Phân loại theo deadline và yêu cầu phản hồi |
| Dùng realtime policy cho vòng lặp không block | Có thể làm luồng thông thường bị bỏ đói | Giới hạn thời gian chạy, block/yield đúng cách |
| Nhầm interrupt với preemption | Chẩn đoán sai đường đi của CPU | Phân biệt interrupt handler và quyết định scheduler |
| Giữ mutex lâu ở luồng thấp | Priority inversion, luồng cao bị chặn | Rút ngắn critical section, dùng priority inheritance khi cần |
| Dùng quantum quá nhỏ | Tăng context switch và overhead | Đo workload, chọn policy phù hợp |
| Pin mọi luồng vào một CPU | Mất cân bằng tải, lõi khác rảnh | Dùng affinity có mục tiêu và đo locality |
| Tăng priority để chữa I/O chậm | Không giải quyết nút thắt thiết bị | Đo queue, I/O latency và trạng thái blocked |
| Bỏ qua starvation | Luồng mức thấp không tiến triển | Aging, quota hoặc chính sách fairness |
| So sánh số priority giữa OS | Hiểu sai quy ước và semantics | Đọc API/tài liệu đúng nền tảng |
| Chỉ đo average latency | Bỏ sót tail latency và deadline miss | Theo dõi p95/p99 và worst-case phù hợp |

## 17. Bài tập tự kiểm tra

### Bài 1: preemptive hay non-preemptive?

Một luồng priority thấp đang chạy. Luồng priority cao chuyển sang ready. Scheduler lập tức chuyển CPU sang luồng ưu tiên cao. Đây là loại lập lịch nào?

**Gợi ý:** Preemptive priority scheduling. Luồng đang chạy bị tạm dừng để nhường CPU cho luồng có ưu tiên cao hơn.

### Bài 2: tính thời gian chờ

Một luồng đến lúc 4 ms, bắt đầu chạy lần đầu lúc 9 ms và hoàn thành lúc 15 ms. CPU burst tổng cộng 4 ms. Waiting time là bao nhiêu nếu không tính thời gian blocked?

**Gợi ý:** Turnaround = 15 - 4 = 11 ms. Waiting = 11 - 4 = 7 ms. Response time = 9 - 4 = 5 ms.

### Bài 3: priority và RR

Ba luồng A, B, C cùng mức ưu tiên và đều runnable. Dùng Round Robin với quantum 5 ms. Sau khi A dùng hết quantum nhưng chưa hoàn thành, luồng nào được chọn tiếp?

**Gợi ý:** B được chọn nếu đang ở đầu hàng đợi; A được đưa xuống cuối hàng đợi cùng mức ưu tiên.

### Bài 4: starvation

Một luồng priority thấp không được chạy vì luôn có luồng priority cao hơn runnable. Hiện tượng gì xảy ra và có thể giảm bằng cách nào?

**Gợi ý:** Starvation. Có thể dùng aging, fairness, quota hoặc điều chỉnh ưu tiên động để luồng chờ lâu có cơ hội chạy.

### Bài 5: priority inversion

Luồng L giữ mutex; H ưu tiên cao cần mutex đó và bị block; M ưu tiên trung bình chạy liên tục. Vì sao H bị trì hoãn? Cơ chế nào giúp giảm vấn đề?

**Gợi ý:** M preempt L, khiến L không thể nhả mutex cho H. Priority inheritance tạm nâng effective priority của L để L chạy và nhả khóa.

### Bài 6: context switch và mode switch

Ứng dụng gọi system call rồi quay lại chính luồng đó. Có nhất thiết xảy ra context switch không?

**Gợi ý:** Không. Có mode switch từ user mode sang kernel mode rồi trở lại, nhưng nếu scheduler không đổi luồng thì không có context switch giữa hai luồng.

### Bài 7: tính lịch preemptive priority

Có ba luồng với quy ước priority nhỏ hơn là cao hơn:

| Luồng | Arrival | Burst | Priority |
| --- | ---: | ---: | ---: |
| A | 0 | 5 | 3 |
| B | 1 | 2 | 1 |
| C | 2 | 3 | 2 |

Vẽ Gantt chart và tính thời gian hoàn thành từng luồng, bỏ qua context-switch overhead.

**Gợi ý:** A chạy từ 0 đến 1; B preempt A và chạy 1 đến 3; C chạy 3 đến 6; A chạy 6 đến 10. Completion lần lượt A=10, B=3, C=6.

### Bài 8: Linux nice và realtime priority

Một luồng có nice -10 có đồng nghĩa nó thuộc SCHED_FIFO không?

**Gợi ý:** Không. Nice ảnh hưởng trọng số của scheduler thông thường như SCHED_OTHER; SCHED_FIFO là policy realtime riêng với RT priority và quy tắc khác.

### Bài 9: chọn chính sách

Một tác vụ nền có thể hoàn thành bất kỳ lúc nào khi CPU rảnh; một luồng điều khiển cần phản hồi trong giới hạn thời gian đã phân tích. Có nên đặt cả hai thành SCHED_FIFO priority cao nhất không?

**Gợi ý:** Không. Tác vụ nền nên dùng chính sách thông thường hoặc mức ưu tiên thấp phù hợp. Luồng điều khiển cần policy và priority được phân tích theo deadline, WCET, blocking và khả năng hệ thống; không dùng realtime chỉ bằng cảm tính.

### Bài 10: đa lõi và affinity

Một luồng bị giới hạn chạy trên CPU 0, nơi có nhiều luồng khác đang tranh CPU, trong khi CPU 1 rảnh. Điều gì có thể xảy ra?

**Gợi ý:** Luồng vẫn phải chờ trên CPU 0 dù CPU 1 rảnh vì affinity cấm nó chạy trên CPU 1. Nới affinity hoặc điều chỉnh phân vùng có thể cải thiện cân bằng, nhưng cần xem locality và yêu cầu thiết bị.

## 18. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Scheduler** | Thành phần chọn luồng được chạy trên CPU |
| **Dispatcher** | Thành phần chuyển CPU sang luồng đã chọn |
| **Ready queue** | Hàng đợi các luồng sẵn sàng nhưng chưa được cấp CPU |
| **Priority scheduling** | Lập lịch dựa trên mức ưu tiên của luồng |
| **Static / dynamic priority** | Ưu tiên ít thay đổi / ưu tiên được điều chỉnh theo trạng thái |
| **Preemption** | Tạm dừng luồng đang chạy để cấp CPU cho luồng khác |
| **Non-preemptive scheduling** | Luồng thường tiếp tục đến khi block, yield hoặc kết thúc |
| **Time slice / quantum** | Khoảng CPU được cấp trong một lượt theo chính sách |
| **Round Robin** | Luân phiên CPU giữa các luồng cùng mức ưu tiên |
| **Context switch** | Lưu trạng thái luồng cũ và khôi phục trạng thái luồng mới |
| **Mode switch** | Chuyển giữa user mode và kernel mode |
| **Starvation** | Luồng runnable chờ quá lâu vì liên tục bị luồng khác ưu tiên |
| **Aging** | Tăng ưu tiên hiệu dụng khi luồng chờ lâu |
| **Priority inversion** | Luồng ưu tiên cao bị trì hoãn gián tiếp bởi luồng ưu tiên thấp giữ tài nguyên |
| **Priority inheritance** | Tạm nâng ưu tiên luồng giữ khóa để giảm priority inversion |
| **Priority ceiling** | Giao thức nâng ưu tiên theo mức ceiling của tài nguyên |
| **WCET** | Thời gian thực thi tệ nhất được phân tích |
| **RMS / EDF** | Thuật toán lập lịch thời gian thực ưu tiên cố định / deadline sớm nhất |
| **SCHED_FIFO / SCHED_RR** | Policy realtime FIFO / Round Robin trên Linux |
| **CPU affinity** | Tập CPU mà luồng được phép chạy |
| **Load balancing** | Phân phối luồng giữa các CPU để cân bằng tải |

Lập lịch ưu tiên giúp hệ điều hành phân biệt mức quan trọng giữa các luồng, còn preemption cho phép phản hồi nhanh khi công việc ưu tiên cao xuất hiện. Đổi lại, việc ngắt và chuyển luồng tạo overhead; ưu tiên không hợp lý có thể gây starvation hoặc priority inversion. Khi thiết kế ứng dụng, hãy xác định mục tiêu phản hồi/deadline, giữ vùng tới hạn ngắn, chọn policy đúng với hệ điều hành và đo cả thời gian chạy lẫn thời gian chờ. **Một scheduler tốt phải cân bằng mức ưu tiên, fairness, khả năng dự đoán và chi phí chuyển đổi trong workload thực tế.**
