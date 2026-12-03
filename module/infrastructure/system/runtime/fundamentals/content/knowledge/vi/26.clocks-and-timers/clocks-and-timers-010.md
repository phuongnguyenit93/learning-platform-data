# Sai lệch tích lũy, trễ lập lịch và lựa chọn đồng hồ để đo hiệu năng

## 1. Vì sao thời gian thực tế khác thời gian dự kiến?

Một chương trình có thể yêu cầu timer chạy sau 10 millisecond, lên lịch một tác vụ mỗi giây hoặc đo một hàm mất bao lâu. Nhưng thời điểm yêu cầu, thời điểm timer hết hạn và thời điểm code thực sự được CPU chạy là ba mốc khác nhau. Đồng thời, clock của máy có thể chạy nhanh hoặc chậm hơn thời gian tham chiếu; sai lệch nhỏ theo từng giây có thể tích lũy thành sai số đáng kể sau nhiều giờ hoặc nhiều ngày.

Để xây hệ thống thời gian đáng tin cậy, cần phân biệt ba vấn đề:

- **Clock drift (trôi đồng hồ):** tốc độ clock khác tốc độ thời gian tham chiếu, khiến sai lệch tăng dần theo thời gian.
- **Scheduling delay (trễ lập lịch):** timer đã đến hạn nhưng thread/task chưa được scheduler hoặc event loop chạy ngay.
- **Measurement choice (lựa chọn đồng hồ đo):** clock được chọn có phù hợp với mục tiêu đo duration, CPU usage, timestamp hay latency hay không.

Một timer có độ phân giải cao không bảo đảm callback chạy đúng deadline. Một clock có giá trị nanosecond không có nghĩa nó chính xác nanosecond. Một benchmark dùng wall clock có thể cho duration sai nếu đồng hồ bị hiệu chỉnh giữa lúc đo.

Bài học thuộc chương **Thời gian và bộ định thời** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài tập trung vào sai lệch tích lũy, lịch chạy định kỳ, độ trễ scheduler và cách chọn clock phù hợp để đo hiệu năng.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Clock drift** | Chênh lệch tốc độ của clock so với thời gian tham chiếu |
| **Clock offset** | Độ lệch giá trị clock tại một thời điểm |
| **Parts per million (ppm)** | Đơn vị biểu diễn sai lệch tương đối theo một triệu phần |
| **Scheduling delay** | Khoảng từ thời điểm công việc đủ điều kiện chạy tới lúc nó thực sự được chạy |
| **Timer expiration** | Thời điểm điều kiện timer/deadline được xem là đã tới hạn |
| **Dispatch latency** | Khoảng từ lúc timer/event sẵn sàng tới lúc handler bắt đầu |
| **Fixed-rate scheduling** | Lập lịch theo các mốc dự kiến cách đều nhau |
| **Fixed-delay scheduling** | Lập lịch lần kế tiếp sau khi lần trước hoàn tất cộng thêm delay |
| **Absolute deadline** | Mốc thời gian cụ thể mà công việc cần được chạy/hoàn tất |
| **Jitter** | Độ biến động của thời điểm hoặc khoảng cách giữa các lần thực thi |

## 2. Clock offset và clock drift

### 2.1. Offset là sai lệch tại một thời điểm

Giả sử thời gian tham chiếu là \(t_r\), còn clock của máy cho giá trị \(t_c\). Offset có thể biểu diễn:

\[
offset(t) = t_c(t) - t_r(t)
\]

Nếu clock của máy luôn chậm hơn reference 200 millisecond tại thời điểm đo, offset là khoảng \(-200\) ms. Offset có thể được điều chỉnh khi hệ thống đồng bộ thời gian.

### 2.2. Drift là sai lệch về tốc độ

Clock drift mô tả clock chạy nhanh hoặc chậm hơn tốc độ tham chiếu. Nếu clock nhanh hơn 10 ppm, mỗi giây nó tích lũy khoảng 10 microsecond sai lệch:

\[
10\ ppm = 10 \times 10^{-6}
\]

Sai lệch tích lũy xấp xỉ:

\[
drift\_error = elapsed\_time \times drift\_rate
\]

Với 10 ppm:

- Sau 1 giây: khoảng 10 microsecond.
- Sau 1 giờ: khoảng 36 millisecond.
- Sau 24 giờ: khoảng 864 millisecond.

Đây là ước lượng khi drift rate không đổi. Trong thực tế, nhiệt độ, nguồn điện, oscillator, power state và hiệu chỉnh của hệ điều hành có thể làm drift rate thay đổi.

### 2.3. Offset và drift không giống nhau

Một lần đồng bộ có thể giảm offset nhưng không làm oscillator hoàn hảo. Nếu clock tiếp tục chạy nhanh hơn reference, offset sẽ lại tăng theo thời gian. Ngược lại, clock có drift nhỏ nhưng offset ban đầu lớn vẫn có thể lệch đáng kể trong ngắn hạn.

| Thuộc tính | Câu hỏi |
|---|---|
| Offset | Hiện tại đồng hồ lệch bao nhiêu? |
| Drift | Sai lệch tăng/giảm nhanh tới mức nào? |
| Jitter | Sai lệch hoặc khoảng đo biến động ngắn hạn ra sao? |
| Stability | Tần số/đặc tính clock giữ ổn định tới đâu theo thời gian? |

## 3. Tính sai lệch tích lũy bằng ppm

### 3.1. Công thức quy đổi

Một ppm tương đương một phần triệu:

\[
1\ ppm = 10^{-6}
\]

Nếu drift rate có độ lớn \(d\) ppm và thời gian trôi qua là \(T\) giây, độ lớn sai lệch tích lũy xấp xỉ:

\[
E = T \times d \times 10^{-6}
\]

Ví dụ clock drift 25 ppm trong 8 giờ:

\[
T = 8 \times 3600 = 28,800\ seconds
\]
\[
E = 28,800 \times 25 \times 10^{-6} = 0.72\ seconds
\]

Clock có thể lệch khoảng 720 ms sau 8 giờ nếu drift giữ nguyên và không có hiệu chỉnh.

### 3.2. Drift hai clock khi so sánh với nhau

Nếu hai clock có drift rate lần lượt là \(d_1\) và \(d_2\), sai lệch tương đối có thể tăng theo chênh lệch giữa hai tốc độ. Nếu một clock nhanh 8 ppm và clock kia chậm 12 ppm, chênh lệch tương đối có thể xấp xỉ 20 ppm.

Điều này quan trọng khi hai thiết bị cần đồng bộ timestamp, lấy mẫu cảm biến hoặc phát audio/video theo một timeline chung.

### 3.3. Drift không nhất thiết tuyến tính mãi mãi

Công thức ppm là mô hình gần đúng trong một khoảng thời gian. Oscillator có thể thay đổi theo nhiệt độ, aging, nguồn điện và hiệu chỉnh. Một hệ thống đồng bộ có thể liên tục điều chỉnh tần số nên sai lệch thực tế không tăng tuyến tính như clock tự do.

## 4. Nguồn gây clock drift

Clock phần cứng thường dựa trên oscillator hoặc nguồn đếm chu kỳ. Tần số thực tế có thể khác giá trị danh định do:

- Dung sai linh kiện khi sản xuất.
- Nhiệt độ môi trường và nhiệt độ chip.
- Lão hóa oscillator.
- Nguồn cấp và nhiễu điện.
- Chế độ tiết kiệm năng lượng.
- Virtualization và cách hypervisor cung cấp clock.
- Sai số calibration hoặc cấu hình hệ thống.

OS và runtime có thể che giấu một phần khác biệt bằng clock source đã hiệu chỉnh, nhưng mỗi loại clock vẫn có đặc tính và failure mode riêng.

### 4.1. Drift trong thiết bị nhúng

Thiết bị nhúng có thể chạy lâu mà không kết nối nguồn thời gian bên ngoài. Nếu RTC có sai lệch vài chục ppm, timestamp hoặc lịch bật/tắt có thể lệch dần sau nhiều ngày. Hệ thống cần xác định chu kỳ hiệu chỉnh, sai số cho phép và hành vi khi mất nguồn.

### 4.2. Drift trong máy ảo

VM có thể bị host tạm dừng, migrate hoặc cấp CPU không đều. Hypervisor thường cung cấp clock ảo đã xử lý một số vấn đề, nhưng suspend/resume, snapshot/restore và live migration có thể ảnh hưởng tới clock domain. Không nên tự suy ra clock của guest giống clock phần cứng liên tục.

## 5. Đồng bộ clock và giới hạn của NTP

### 5.1. Đồng bộ không có nghĩa mọi máy cùng thời điểm tuyệt đối

NTP hoặc dịch vụ đồng bộ thời gian ước lượng offset và điều chỉnh clock. Sai số còn phụ thuộc:

- Độ trễ mạng và bất đối xứng đường truyền.
- Chất lượng nguồn thời gian.
- Số tầng relay/server.
- Mức tải và scheduling delay.
- Policy step/slew.
- Độ ổn định oscillator giữa các lần cập nhật.

Vì vậy hai máy được đồng bộ vẫn có thể có clock skew. Với hệ thống phân tán, timestamp wall clock hữu ích cho điều tra nhưng không phải bằng chứng tuyệt đối về thứ tự nhân quả.

### 5.2. Slew và step

Khi clock lệch, hệ thống có thể:

- **Step:** điều chỉnh giá trị nhảy tới mốc mới.
- **Slew:** tạm thời tăng hoặc giảm tốc độ clock để bù sai lệch từ từ.

Step có thể khiến wall clock nhảy tiến hoặc lùi. Slew thường tránh bước nhảy đột ngột nhưng làm tốc độ clock tạm thời khác mức danh định.

### 5.3. Monotonic clock và đồng bộ

Monotonic clock thường được thiết kế để không đi lùi trong clock domain của nó. Việc đồng bộ wall clock không nhất thiết làm monotonic clock nhảy cùng cách. Một số hệ thống có monotonic clock được discipline về tần số; semantics cụ thể phụ thuộc OS.

Khi đo duration hoặc deadline, dùng monotonic clock phù hợp thay vì wall clock có thể bị step. Khi ghi timestamp cần trao đổi giữa máy, dùng wall clock đã đồng bộ và lưu ý clock skew.

## 6. Sai lệch tích lũy trong lịch chạy định kỳ

Clock drift là sai lệch của nguồn thời gian. Một vấn đề khác là **scheduling drift**: lịch công việc tự trôi vì cách tính thời điểm chạy tiếp theo.

### 6.1. Relative sleep sau mỗi lần hoàn tất

Một vòng lặp đơn giản:

~~~text
while running:
    do_work()
    sleep(period)
~~~

Nếu `do_work()` mất 30 ms và `period` là 100 ms, khoảng cách giữa thời điểm bắt đầu hai lần chạy xấp xỉ 130 ms, chưa tính scheduler delay. Sai lệch so với lịch 100 ms tích lũy sau mỗi vòng.

Nếu mỗi vòng có thời gian xử lý \(W_i\), chu kỳ thực tế gần:

\[
P_i = W_i + D + S_i
\]

Trong đó \(D\) là thời gian sleep yêu cầu và \(S_i\) là scheduling delay.

### 6.2. Lập lịch theo mốc tương đối tiếp theo

Một cách tốt hơn là tính deadline tiếp theo từ mốc trước:

~~~text
next_deadline = monotonic_now()

while running:
    next_deadline += period
    do_work()
    sleep_until(next_deadline)
~~~

Thời gian xử lý không cộng dồn vào chu kỳ dự kiến. Tuy nhiên nếu công việc kéo dài quá deadline, vòng lặp có thể bắt đầu lượt tiếp theo ngay hoặc phải áp dụng policy catch-up/skip.

### 6.3. Absolute deadline giảm drift của lịch

Với absolute scheduling, mỗi lần chờ dùng deadline được tính theo một timeline monotonic chung. Sai số của một lần thực thi không tự động làm thay đổi mọi mốc sau. Đây là cách phù hợp khi cần chu kỳ ổn định dài hạn.

## 7. Fixed-rate và fixed-delay

Hai policy định kỳ thường gặp:

### 7.1. Fixed-rate

Lịch dựa trên các mốc dự kiến:

\[
t_n = t_0 + nP
\]

Trong đó \(P\) là period. Thời điểm bắt đầu thực tế có thể trễ so với \(t_n\), nhưng các mốc mục tiêu vẫn giữ trên timeline ban đầu.

Phù hợp với:

- Lấy mẫu theo chu kỳ.
- Phát nhịp đồng bộ.
- Cập nhật theo lịch cố định.
- Công việc cần giữ pha thời gian dài hạn.

### 7.2. Fixed-delay

Lần kế tiếp được tính sau khi lần hiện tại hoàn tất:

\[
t_{n+1} = completion_n + D
\]

Nếu công việc mất thời gian thay đổi, chu kỳ bắt đầu cũng thay đổi. Fixed-delay tránh việc nhiều lần chạy bị dồn khi công việc chậm, nhưng không giữ tần suất theo timeline cố định.

Phù hợp với:

- Polling mà không cần giữ tần suất chính xác.
- Cleanup định kỳ sau mỗi lần hoàn tất.
- Tác vụ không nên chồng lấn.
- Công việc mà thời gian nghỉ sau xử lý quan trọng hơn pha lịch.

### 7.3. So sánh

| Thuộc tính | Fixed-rate | Fixed-delay |
|---|---|---|
| Mốc lần sau | Từ lịch gốc/slot kế tiếp | Từ lúc lần trước hoàn tất |
| Giữ chu kỳ dài hạn | Có chủ đích | Không, thời gian xử lý cộng vào chu kỳ |
| Khi task chạy lâu | Có thể trễ, catch-up hoặc skip | Lần sau bắt đầu muộn hơn |
| Nguy cơ overlap | Có nếu scheduler cho phép chạy song song | Thường tránh overlap nếu chờ hoàn tất |
| Phù hợp | Lịch lấy mẫu/nhịp cố định | Polling/cleanup sau mỗi lần xử lý |

## 8. Catch-up, skip và coalesce khi bị trễ

Với fixed-rate, một công việc có thể bỏ lỡ nhiều slot nếu handler mất quá lâu hoặc process bị pause. Scheduler cần policy:

- **Catch-up:** chạy bù các lần đã bỏ lỡ.
- **Skip:** bỏ qua slot cũ và chờ slot tương lai.
- **Coalesce:** gộp nhiều lần bỏ lỡ thành một lần xử lý với trạng thái mới nhất.
- **Overlap:** cho phép nhiều lần chạy đồng thời nếu workload và state an toàn.

### 8.1. Catch-up có thể gây overload

Nếu process bị pause 10 giây trong khi timer mỗi giây, catch-up có thể tạo 10 lần chạy ngay sau resume. Nếu mỗi lần chạy lại mất thời gian đáng kể, backlog tiếp tục tăng.

### 8.2. Skip phù hợp với trạng thái hiện tại

Với tác vụ cập nhật dashboard hoặc refresh cache, xử lý trạng thái mới nhất có thể quan trọng hơn xử lý từng tick đã bỏ lỡ. Skip giúp tránh làm công việc cũ không còn giá trị.

### 8.3. Coalesce khi nhiều event tương đương

Nhiều notification “cần refresh” có thể gộp thành một event. Nhưng các giao dịch hoặc lần đo phải được lưu đầy đủ không thể tùy tiện coalesce.

### 8.4. Overlap cần kiểm soát concurrency

Nếu mỗi lần timer tạo một task mới mà lần trước chưa xong, số task đang chạy có thể tăng không giới hạn. Cần giới hạn concurrency, bỏ slot mới khi bận hoặc dùng queue có giới hạn.

## 9. Timer expiration khác thời điểm handler bắt đầu

Timer thường có ít nhất ba mốc:

1. **Requested deadline:** thời điểm ứng dụng yêu cầu.
2. **Expiration/ready time:** thời điểm timer subsystem xác định đã tới hạn.
3. **Handler start time:** thời điểm thread/event loop thực sự bắt đầu callback.

Độ trễ lập lịch có thể biểu diễn:

\[
dispatch\_delay = handler\_start - expiration
\]

Nếu timer đặt deadline ở 10:00:00.100 nhưng event loop đang xử lý callback dài tới 10:00:00.140, handler chỉ có thể chạy sau đó. Timer subsystem có thể chính xác mà ứng dụng vẫn phản ứng muộn.

### 9.1. Các thành phần của scheduling delay

- Timer interrupt hoặc timer queue processing.
- Đánh thức thread đang ngủ.
- Scheduler chọn thread.
- Thread chờ CPU hoặc bị preempt.
- Event loop phải hoàn tất handler trước.
- Lock contention hoặc resource wait trong đường dispatch.

### 9.2. Độ trễ không chỉ là timer resolution

Timer granularity đặt giới hạn về cách deadline được biểu diễn/đánh thức. Scheduling delay phụ thuộc khả năng thực thi tại thời điểm đó. Hai đại lượng phải được đo riêng.

## 10. Timer queue, timer wheel và tickless scheduling

Runtime/OS có thể quản lý nhiều timer bằng các cấu trúc dữ liệu khác nhau:

- **Sorted timer queue/heap:** lưu deadline và lấy timer sớm nhất.
- **Timer wheel:** phân timer vào các bucket theo khoảng thời gian, phù hợp khi cần quản lý số lượng lớn timer với độ chính xác theo tick/granularity nhất định.
- **Hierarchical timer wheel:** nhiều tầng bucket để quản lý dải deadline rộng.
- **High-resolution timers:** dùng clock/event source có độ phân giải cao hơn khi nền tảng hỗ trợ.

Một số kernel dùng **tickless operation** để không phát tick định kỳ khi không cần, nhằm giảm wakeup và tiết kiệm năng lượng. Khi có timer gần nhất, hệ thống đặt hardware timer để đánh thức đúng thời điểm cần thiết theo khả năng nền tảng.

Các cơ chế này là chi tiết triển khai; API ứng dụng thường chỉ cung cấp deadline hoặc duration. Dù timer queue dùng cấu trúc nào, scheduler vẫn có thể chạy callback trễ.

## 11. Timer coalescing và tiết kiệm năng lượng

Hệ điều hành có thể gom các timer gần nhau để đánh thức CPU một lần thay vì nhiều lần. Điều này giúp giảm power consumption, đặc biệt trên thiết bị di động và hệ thống nhàn rỗi.

Timer coalescing có thể làm callback chạy trong một cửa sổ thời gian cho phép thay vì đúng một instant. Một số API cho phép chỉ định tolerance/slack để runtime/OS linh hoạt gom timer.

Nếu ứng dụng cần deadline nghiêm ngặt, cần chọn API và policy phù hợp, đồng thời hiểu rằng user-space scheduling vẫn không tạo hard real-time guarantee trên OS thông thường.

## 12. Chọn đồng hồ để đo hiệu năng

Không có một clock phù hợp cho mọi loại phép đo:

| Mục tiêu | Clock nên cân nhắc | Vì sao |
|---|---|---|
| Đo wall duration của hàm/request | Monotonic hoặc performance counter | Không bị wall-clock step làm duration âm/sai |
| Ghi timestamp log | Wall/realtime clock | Có ý nghĩa lịch và trao đổi giữa hệ thống |
| Đo CPU tiêu thụ của process | Process CPU-time clock | Không tính thời gian chờ I/O/scheduler như CPU work |
| Đo CPU của một thread | Thread CPU-time clock | Tách mức dùng CPU theo thread |
| Benchmark thao tác rất ngắn | High-resolution monotonic/performance counter | Resolution/read cost phù hợp hơn clock lịch |
| Đo thời gian giữa hai máy | Wall clock đã đồng bộ, kèm clock-skew awareness | Cần mốc chung nhưng không bảo đảm thứ tự nhân quả tuyệt đối |
| Đo thời gian chờ timer | Monotonic deadline và timestamp dispatch | Tách expiration khỏi handler start |

### 12.1. Monotonic clock cho elapsed time

Đo duration nên lấy hai giá trị từ cùng một monotonic clock domain:

~~~text
start = monotonic_now()
perform_work()
end = monotonic_now()

elapsed = end - start
~~~

Không lấy start từ wall clock rồi end từ monotonic clock; hai giá trị có domain và epoch khác nhau.

### 12.2. CPU time cho mức tiêu thụ CPU

Wall duration trả lời “người dùng đã chờ bao lâu?”. CPU time trả lời “process/thread đã dùng CPU bao lâu?”. Một request wall time 2 giây nhưng CPU time 50 ms có thể chủ yếu chờ I/O, lock hoặc scheduler.

Với nhiều thread chạy song song, tổng process CPU time có thể lớn hơn wall duration. Đây không phải lỗi đo mà phản ánh nhiều core cùng thực thi.

### 12.3. Performance counter và cycle counter

High-resolution performance counter có thể dựa trên hardware counter đã được OS/runtime hiệu chỉnh. Raw CPU cycle counter có thể phụ thuộc kiến trúc, tần số, core migration và virtualization. Chỉ dùng raw counter khi hiểu invariant, synchronization và conversion semantics.

## 13. Đo scheduling delay và timer jitter

Để đánh giá timer, ghi nhận cả deadline dự kiến và thời điểm callback bắt đầu:

~~~text
deadline = monotonic_now() + period
schedule_at(deadline)

on_timer():
    actual = monotonic_now()
    lateness = actual - deadline
    record(lateness)
~~~

Nếu timer API chỉ trả callback mà không cung cấp expiration timestamp, ứng dụng có thể tự lưu deadline ban đầu. Lateness không chỉ phản ánh timer subsystem; nó bao gồm scheduling và dispatch delay.

### 13.1. Phân phối lateness

Đo nhiều lần và quan sát:

- Median lateness.
- p95/p99 lateness.
- Maximum lateness.
- Tỷ lệ callback chạy trước/sát/sau deadline theo contract.
- Jitter giữa các chu kỳ liên tiếp.

Một giá trị trung bình nhỏ có thể che giấu một số lần trễ rất lớn.

### 13.2. Phân rã latency

Nếu có trace đủ chi tiết, có thể tách:

~~~text
requested deadline
       |
       v
timer expiration
       |
       v
thread becomes runnable
       |
       v
thread scheduled on CPU
       |
       v
handler begins
       |
       v
handler completes
~~~

Phân rã giúp biết chậm ở timer subsystem, scheduler, event loop hay chính handler.

## 14. Benchmark: tránh đo nhầm scheduling delay thành thời gian xử lý

Một benchmark đơn giản:

~~~text
start = monotonic_now()
result = operation()
end = monotonic_now()
elapsed = end - start
~~~

`elapsed` bao gồm mọi thời gian giữa hai lần đọc, kể cả preemption, page fault, lock wait hoặc I/O. Đây thường là wall latency mà caller trải nghiệm, nhưng không phải CPU execution time thuần.

### 14.1. Chọn metric theo câu hỏi

- Nếu muốn biết người dùng chờ bao lâu: đo wall duration.
- Nếu muốn biết code dùng CPU bao nhiêu: đo CPU time hoặc profiler.
- Nếu muốn biết timer có chạy trễ không: đo deadline-to-handler-start.
- Nếu muốn biết network chậm ở đâu: đo từng phase và timestamp tại các boundary.

### 14.2. Warm-up và steady-state

Runtime có JIT, lazy initialization, cache hoặc allocator có thể có startup behavior khác steady-state. Benchmark phải xác định đang đo startup hay steady-state; không warm-up nếu startup chính là mục tiêu.

### 14.3. Lặp theo batch

Với thao tác quá ngắn, chạy nhiều lần giữa hai lần đọc monotonic clock rồi chia cho số lần. Bảo đảm compiler không loại bỏ công việc và workload vẫn tương đương khi lặp.

### 14.4. Không trừ scheduling noise một cách tùy tiện

Không nên lấy một số đo rồi trừ một “scheduler overhead” cố định. Scheduling delay biến động theo tải, priority, CPU quota và trạng thái hệ thống. Hãy báo cáo phân phối và đo trên môi trường triển khai thực tế.

## 15. Clock domain và đo thời gian giữa nhiều máy

Một timestamp monotonic của process A không thể trừ trực tiếp với timestamp monotonic của process B nếu chúng không chia sẻ clock domain/epoch theo contract. Ngay cả khi cùng máy, API có thể quy định domain khác nhau; giữa hai máy thì càng không được giả định.

Khi cần đo thời gian phân tán:

- Đồng bộ wall clock bằng nguồn thời gian phù hợp.
- Ghi clock source và uncertainty nếu yêu cầu chính xác cao.
- Dùng request ID/trace ID để ghép sự kiện.
- Dùng sequence number hoặc logical clock cho quan hệ nhân quả.
- Đo duration nội bộ từng process bằng monotonic clock.
- Tránh suy ra causal order chỉ từ timestamp wall clock.

NTP phù hợp với nhiều ứng dụng thông thường. Hệ thống yêu cầu đồng bộ chặt hơn có thể dùng PTP hoặc nguồn thời gian chuyên dụng, nhưng độ chính xác thực tế còn phụ thuộc NIC timestamping, switch, topology và cấu hình.

## 16. Deadline và timeout: dùng absolute time

Nếu mỗi bước của một request được cấp timeout tương đối mới, tổng thời gian có thể vượt deadline end-to-end. Ví dụ, ba stage mỗi stage timeout 2 giây có thể tiêu tốn gần 6 giây dù caller chỉ cho phép 3 giây.

Thay vào đó, tính deadline một lần trên monotonic clock:

~~~text
deadline = monotonic_now() + total_budget

for each stage:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        return TIMEOUT
    call_stage(timeout = remaining)
~~~

Mỗi stage dùng phần ngân sách còn lại. Điều này tránh cộng dồn timeout ngoài dự kiến.

### 16.1. Deadline không đồng nghĩa callback đúng giờ

Deadline là giới hạn thời gian mà ứng dụng yêu cầu. Nếu scheduler không cấp CPU hoặc dependency không phản hồi, chương trình có thể phát hiện deadline đã qua muộn hơn. Timeout giúp kiểm soát logic, không biến OS thông thường thành hệ thống hard real-time.

### 16.2. Suspend semantics

Nếu thiết bị sleep, monotonic clock được chọn có thể tính hoặc không tính thời gian suspend. Deadline cần bao gồm thời gian máy sleep hay không phải là quyết định nghiệp vụ; chọn clock phù hợp với semantics đó.

## 17. Periodic task: ví dụ tránh tích lũy drift

Giả sử cần lấy mẫu mỗi 100 ms. Dùng fixed-rate absolute deadline:

~~~text
period = 100 ms
next = monotonic_now()

while running:
    next += period
    sample_sensor()
    sleep_until(next)
~~~

Nếu `sample_sensor()` mất 20 ms, lần sau vẫn hướng tới slot tiếp theo sau 100 ms kể từ lịch gốc, thay vì 120 ms. Nếu thao tác mất 130 ms, deadline đã qua; cần policy skip, catch-up hoặc coalesce.

### 17.1. Không để catch-up vô hạn

Với công việc lấy mẫu trạng thái hiện tại, có thể bỏ các slot đã lỡ và chuyển tới deadline tương lai:

~~~text
while next <= monotonic_now():
    next += period
~~~

Với công việc phải xử lý mọi tick, không được skip; cần queue/buffer bounded và năng lực xử lý đủ. Nếu tốc độ tạo tick dài hạn vượt năng lực consumer, backlog sẽ tăng.

## 18. Đo clock drift trong một khoảng dài

Để ước lượng drift của một clock so với reference:

1. Chọn reference có độ tin cậy và uncertainty đã biết.
2. Lấy cặp timestamp từ clock cần đo và reference tại nhiều thời điểm.
3. Tính offset từng mẫu.
4. Quan sát độ dốc của offset theo thời gian.
5. Tách step/slew hoặc sự kiện đồng bộ khỏi drift tự nhiên.
6. Báo cáo drift rate và khoảng bất định.

Nếu offset thay đổi từ +20 ms lên +56 ms trong 1 giờ mà không có step, drift gần:

\[
\frac{36\ ms}{3600\ s} = 10\ ppm
\]

Phép tính chỉ có ý nghĩa nếu sai số reference và độ trễ lấy mẫu đủ nhỏ so với thay đổi đang quan sát.

## 19. Chẩn đoán sai lệch tích lũy và trễ lập lịch

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Timestamp lệch dần theo ngày | Clock drift hoặc đồng bộ không ổn định | Theo dõi offset theo thời gian, nguồn NTP/PTP |
| Timestamp đột ngột nhảy | Wall clock step hoặc restore VM | Đối chiếu log đồng bộ và monotonic timeline |
| Task định kỳ càng lúc càng trễ | Dùng sleep sau khi work hoàn tất | So sánh lịch fixed-delay với absolute fixed-rate |
| Timer đúng deadline nhưng callback trễ | Scheduler/event loop bận | Đo expiration-to-handler-start |
| p99 timer lateness cao | CPU contention, priority, long handler, virtualization | Trace runnable/scheduled và handler duration |
| Benchmark dao động mạnh | Preemption, CPU scaling, warm-up, clock read cost | Nhiều batch, pin/affinity nếu phù hợp, profiler |
| Duration âm | Dùng wall clock bị step | Dùng monotonic clock |
| Hai máy log sai thứ tự | Clock skew hoặc timestamp uncertainty | Correlation ID, sequence number, clock sync |
| CPU time lớn hơn wall time | Nhiều thread chạy song song | Xác nhận process CPU-time semantics |

## 20. Checklist lựa chọn clock và lịch chạy

Trước khi triển khai:

1. Đang cần timestamp lịch, duration, CPU time hay deadline?
2. Clock có monotonic không?
3. Clock domain có so sánh được giữa các thread/process/máy không?
4. Resolution và granularity có đủ cho workload?
5. Accuracy/offset/drift được kiểm soát bằng nguồn nào?
6. Clock có bị step/slew hoặc dừng khi suspend không?
7. Chi phí đọc clock có đáng kể so với thao tác đo không?
8. Timer expiration có khác handler dispatch time không?
9. Lịch định kỳ cần fixed-rate hay fixed-delay?
10. Khi trễ nhiều slot, hệ thống catch-up, skip hay coalesce?
11. Task có thể overlap không và concurrency có giới hạn không?
12. Timeout từng stage có dùng chung absolute deadline không?
13. Benchmark có đo cả scheduling/I/O wait hay chỉ CPU execution?
14. Có báo cáo jitter, p95/p99 và maximum lateness không?

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Clock drift và clock offset là một.” | Offset là độ lệch hiện tại; drift là chênh lệch tốc độ khiến offset thay đổi. |
| “Sai số ppm nhỏ không đáng kể.” | Ppm nhỏ vẫn tích lũy thành sai số lớn sau thời gian dài. |
| “NTP đồng bộ nghĩa mọi máy cùng thời điểm tuyệt đối.” | Đồng bộ có sai số, jitter và network asymmetry. |
| “Monotonic clock không thể bị hiệu chỉnh theo bất kỳ cách nào.” | Monotonic không đi lùi theo contract; tốc độ discipline và suspend semantics tùy hệ thống. |
| “Sleep 100 ms tạo chu kỳ đúng 100 ms.” | Thời gian work và scheduler delay có thể cộng vào chu kỳ. |
| “Fixed-rate và fixed-delay giống nhau.” | Fixed-rate bám lịch gốc; fixed-delay tính từ lúc lần trước hoàn tất. |
| “Timer hết hạn nghĩa handler chạy ngay.” | Scheduler/event loop có thể dispatch muộn. |
| “Timer resolution là scheduling accuracy.” | Resolution của timer và dispatch latency là hai thuộc tính khác nhau. |
| “Catch-up luôn tốt vì không bỏ lỡ tick.” | Catch-up có thể tạo burst và overload sau khi bị pause. |
| “Một benchmark wall time đo đúng CPU cost.” | Wall time gồm chờ, preemption và I/O; CPU time đo phần CPU tiêu thụ. |
| “Raw cycle counter luôn là lựa chọn tốt nhất.” | Counter có thể phụ thuộc core, frequency, virtualization và conversion. |
| “Có thể trừ một scheduler overhead cố định.” | Scheduling delay biến động; cần đo phân phối trong môi trường thực. |
| “Monotonic timestamp có thể so sánh giữa mọi máy.” | Clock domain/epoch thường không tương thích giữa máy. |
| “Timeout mới cho từng stage vẫn giữ deadline tổng.” | Timeout tương đối có thể cộng dồn; dùng absolute deadline và remaining budget. |

## 22. Cách tư duy về drift, scheduling delay và performance clock

~~~text
             TIME SOURCE
                  |
          +-------+--------+
          |                |
      CLOCK DRIFT       TIMER REQUEST
          |                |
     OFFSET CHANGES    TIMER EXPIRES
                           |
                    SCHEDULER / EVENT LOOP
                           |
                    HANDLER STARTS LATER
                           |
                      DISPATCH DELAY

PERFORMANCE MEASUREMENT:
    choose clock domain
        |
    read start / perform work / read end
        |
    separate wall duration, CPU time, and scheduling delay
        |
    report distribution, jitter, and uncertainty
~~~

Clock drift làm sai lệch thời gian tích lũy; scheduling delay làm công việc chạy muộn so với deadline; lựa chọn clock quyết định phép đo đang phản ánh thời gian lịch, thời gian trôi qua hay CPU thực sự tiêu thụ. Đây là ba vấn đề liên quan nhưng không thể thay thế cho nhau.

Khi thiết kế timer và benchmark, hãy xác định **clock domain, offset/drift cho phép, cách lập lịch fixed-rate hay fixed-delay, policy khi bỏ lỡ deadline, thời điểm timer hết hạn so với handler bắt đầu và metric cần đo là wall duration hay CPU time**. Dùng monotonic absolute deadlines cho duration/timeout, đo lateness riêng khỏi timer resolution và đánh giá phân phối trên môi trường triển khai giúp runtime phần mềm kiểm soát lịch chạy và đo hiệu năng đáng tin cậy hơn, độc lập với một ngôn ngữ lập trình cụ thể.
