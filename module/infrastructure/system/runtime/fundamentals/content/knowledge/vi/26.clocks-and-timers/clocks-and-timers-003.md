# Độ phân giải, độ chính xác và chi phí đọc đồng hồ

## 1. Một giá trị thời gian có thể nói lên điều gì?

Runtime và phần mềm thường đọc đồng hồ để ghi timestamp, đo thời gian thực hiện thao tác, tính deadline, lên lịch timer hoặc xác định thứ tự sự kiện. Tuy nhiên, hai lần đọc đồng hồ liên tiếp không nhất thiết cho biết thời gian đã trôi qua chính xác tới từng đơn vị nhỏ nhất được biểu diễn. Đồng hồ có giới hạn về độ phân giải, sai số so với thời gian tham chiếu, độ ổn định và chi phí đọc.

Ba khái niệm cần phân biệt:

- **Độ phân giải (resolution):** mức thay đổi nhỏ nhất mà clock/API có thể biểu diễn hoặc quan sát được.
- **Độ chính xác (accuracy):** mức độ giá trị đo gần với thời gian tham chiếu đúng.
- **Chi phí đọc (read cost):** thời gian và tài nguyên cần để lấy một giá trị từ clock.

Một clock có thể trả về giá trị với nhiều chữ số thập phân nhưng không chính xác tới từng chữ số đó. Một clock có độ phân giải cao có thể có sai số đáng kể; một clock rất chính xác có thể tốn chi phí đọc cao; và một clock đọc nhanh chưa chắc phù hợp để đo thời gian thực.

Bài học thuộc chương **Thời gian và bộ định thời** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là hiểu các thuộc tính của clock, lựa chọn clock theo mục đích và đánh giá ảnh hưởng của chi phí đo lên chính phép đo.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Clock** | Nguồn hoặc cơ chế cung cấp giá trị thời gian |
| **Resolution** | Mức biến thiên nhỏ nhất có thể biểu diễn/quan sát |
| **Accuracy** | Mức gần với thời gian tham chiếu |
| **Precision** | Mức độ lặp lại/nhất quán của các phép đo |
| **Granularity** | Kích thước bước thời gian mà hệ thống/API thực sự xử lý |
| **Jitter** | Độ biến động về thời điểm hoặc khoảng thời gian giữa các lần quan sát |
| **Monotonicity** | Tính chất giá trị clock không đi lùi |
| **Read cost** | Chi phí để đọc clock |
| **Quantization** | Sai số do giá trị liên tục bị làm tròn vào các bước rời rạc |
| **Timestamp** | Giá trị biểu diễn một thời điểm |
| **Duration** | Khoảng thời gian giữa hai thời điểm |

## 2. Độ phân giải (resolution)

### 2.1. Độ phân giải là bước nhỏ nhất có thể quan sát

Giả sử một clock chỉ cập nhật giá trị mỗi 1 millisecond. Hai lần đọc cách nhau 200 microsecond có thể trả về cùng một giá trị, dù thời gian thực đã trôi qua:

~~~text
Thời gian thực:   10.0000 ms  10.0200 ms  10.0400 ms  10.2000 ms
Clock đọc được:   10 ms       10 ms       10 ms       10 ms hoặc 11 ms
~~~

Độ phân giải 1 ms không có nghĩa mọi lần đọc đều cách nhau đúng 1 ms. Nó chỉ mô tả bước lượng tử hóa hoặc mức thay đổi nhỏ nhất mà clock/API công bố hay quan sát được.

### 2.2. Nhiều chữ số không chứng minh độ phân giải cao

API có thể trả giá trị dạng `123.456789` millisecond. Các chữ số sau dấu thập phân có thể chỉ là cách định dạng hoặc chuyển đổi đơn vị; clock nguồn có thể chỉ thay đổi mỗi 1 ms hoặc có sai số lớn hơn nhiều.

Phải phân biệt:

- **Representation precision:** số chữ số hoặc số bit dùng để biểu diễn.
- **Clock resolution:** bước thời gian clock có thể phân biệt.
- **Measurement accuracy:** độ gần với giá trị thời gian tham chiếu.

Một số nguyên nanosecond trong API không đảm bảo phần cứng đo được chính xác tới nanosecond.

### 2.3. Độ phân giải công bố và độ phân giải thực tế

Tài liệu API có thể công bố resolution danh nghĩa. Độ phân giải thực tế còn phụ thuộc clock source, OS, cấu hình, virtualization, power management và cách runtime triển khai. Có thể kiểm tra thông tin clock do hệ thống cung cấp, nhưng phép đo thực nghiệm vẫn cần thiết khi hiệu năng phụ thuộc vào thuộc tính này.

## 3. Độ chính xác (accuracy)

### 3.1. Gần thời gian tham chiếu tới đâu?

Accuracy mô tả chênh lệch giữa giá trị clock và một mốc thời gian tham chiếu được xem là đúng:

\[
error(t) = clock(t) - reference(t)
\]

Sai số có thể gồm offset ban đầu, drift theo thời gian, biến động ngắn hạn và sai số do đồng bộ.

Ví dụ, đồng hồ hệ thống hiển thị 12:00:00 nhưng thời gian tham chiếu là 12:00:05. Clock có thể có độ phân giải 1 microsecond mà vẫn lệch 5 giây. Độ phân giải cao không sửa được offset.

### 3.2. Offset và drift

- **Offset:** độ lệch tại một thời điểm so với reference.
- **Drift:** tốc độ sai lệch thay đổi theo thời gian, thường do tần số oscillator khác tần số danh định.

Một clock có offset nhỏ hôm nay có thể dần lệch sau nhiều giờ hoặc nhiều ngày nếu không được hiệu chỉnh. Ngược lại, clock được đồng bộ có thể có offset nhỏ tại thời điểm hiệu chỉnh nhưng vẫn có jitter và sai số giữa các lần đồng bộ.

### 3.3. Accuracy phụ thuộc reference

Muốn nói clock chính xác, phải xác định chính xác so với gì: UTC, máy chủ NTP, đồng hồ tham chiếu phòng thí nghiệm, GNSS hay một clock khác. Reference cũng có sai số và độ trễ phân phối. Không có phép đo accuracy có ý nghĩa nếu không nêu nguồn tham chiếu và sai số của nó.

## 4. Precision, repeatability và stability

Trong đo lường, **precision** thường nói tới mức độ các phép đo lặp lại gần nhau; **accuracy** nói tới mức gần giá trị tham chiếu. Hai thuộc tính này khác nhau:

~~~text
Accuracy cao, precision cao:
    các phép đo gần nhau và gần reference

Precision cao, accuracy thấp:
    các phép đo gần nhau nhưng cùng lệch reference

Precision thấp:
    các phép đo dao động lớn giữa các lần đọc
~~~

Ví dụ, một clock luôn chậm hơn UTC 2 giây nhưng biến động rất ít có thể có repeatability tốt nhưng accuracy tuyệt đối kém. Một clock có sai số trung bình nhỏ nhưng jitter cao có thể không phù hợp để so sánh các sự kiện rất gần nhau.

**Stability** mô tả mức độ clock giữ được đặc tính tần số/độ lệch theo thời gian. Stability ở khoảng ngắn và dài có thể khác nhau. Trong hệ thống đo thời gian, cần quan tâm cả repeatability lẫn drift dài hạn.

## 5. Granularity, quantization và jitter

### 5.1. Granularity

Granularity là bước mà hệ thống thực sự xử lý hoặc lập lịch. Timer API có thể nhận deadline nanosecond, nhưng kernel chỉ đánh thức thread ở granularity lớn hơn hoặc phụ thuộc tick/timer hardware. Tương tự, timestamp có thể có đơn vị nanosecond nhưng clock source chỉ cập nhật theo bước lớn hơn.

### 5.2. Quantization error

Nếu giá trị thời gian liên tục được làm tròn tới bước \(\Delta\), phép đo có quantization error. Với cách làm tròn gần nhất lý tưởng, sai số lượng tử hóa có thể nằm trong khoảng xấp xỉ:

\[
-\frac{\Delta}{2} \leq e_q \leq \frac{\Delta}{2}
\]

Nếu hệ thống luôn truncate/floor, sai số có thể thiên về một phía. Quy tắc cụ thể tùy API và cách biểu diễn.

### 5.3. Jitter

Jitter là biến động của thời điểm hoặc khoảng thời gian quan sát được. Ví dụ, một timer được đặt chu kỳ 10 ms nhưng callback thực tế chạy sau 10, 11, 14, 10 và 18 ms. Các khoảng không đều là jitter.

Jitter có thể đến từ:

- Scheduler và mức tải CPU.
- Interrupt và preemption.
- Event loop đang xử lý handler dài.
- Timer coalescing hoặc power-saving policy.
- Virtual machine bị host deschedule.
- Network delay nếu timestamp đo qua mạng.

Clock resolution cao không loại bỏ jitter của scheduler hoặc I/O.

## 6. Wall clock và monotonic clock

Hai loại clock thường được dùng cho hai mục tiêu khác nhau.

### 6.1. Wall clock

Wall clock biểu diễn thời điểm trên lịch, thường được ánh xạ tới UTC hoặc local time. Nó phù hợp cho:

- Timestamp log và audit.
- Hiển thị thời gian cho người dùng.
- Lưu thời điểm tạo/cập nhật record.
- Trao đổi mốc thời gian giữa các hệ thống.

Wall clock có thể được hiệu chỉnh bởi NTP, quản trị viên, hệ thống ảo hóa hoặc thay đổi timezone/định dạng hiển thị. Vì vậy giá trị có thể nhảy tiến hoặc lùi.

### 6.2. Monotonic clock

Monotonic clock được thiết kế để không đi lùi trong một lần khởi động/miền clock nhất định. Nó phù hợp cho:

- Đo duration.
- Tính timeout/deadline.
- Đo latency.
- Lập lịch khoảng thời gian tương đối.

Monotonic clock thường không mang ý nghĩa ngày giờ lịch và không thể so sánh trực tiếp giữa các máy hoặc sau reboot nếu API không định nghĩa như vậy.

### 6.3. Vì sao không đo duration bằng wall clock?

Giả sử chương trình lấy wall clock lúc bắt đầu và kết thúc. Trong lúc chạy, đồng hồ hệ thống được chỉnh lùi 3 giây. Phép trừ hai timestamp có thể cho duration âm hoặc nhỏ hơn thực tế. Dùng monotonic clock tránh loại lỗi do wall clock bị điều chỉnh.

### 6.4. Bảng lựa chọn

| Nhu cầu | Clock thường phù hợp |
|---|---|
| Hiển thị ngày giờ hiện tại | Wall clock |
| Ghi timestamp có thể trao đổi giữa máy | Wall clock được đồng bộ và ghi rõ timezone/UTC |
| Đo thời gian một hàm chạy | Monotonic/high-resolution elapsed-time clock |
| Timeout 5 giây | Monotonic clock |
| So sánh mốc giữa hai máy | Wall clock có đồng bộ, kèm nhận thức về clock skew |
| Đo CPU time của process/thread | CPU-time clock nếu nền tảng cung cấp |

## 7. Các loại clock khác nhau

Ngoài wall clock và monotonic clock, hệ thống có thể cung cấp:

| Loại clock | Đo gì? | Phù hợp |
|---|---|---|
| **Realtime/wall clock** | Thời điểm lịch | Timestamp, log, lịch hẹn |
| **Monotonic clock** | Thời gian trôi qua không đi lùi | Timeout, latency, duration |
| **High-resolution performance counter** | Counter hiệu năng có tần số cao | Benchmark và đo khoảng thời gian ngắn |
| **Process CPU time** | CPU time tiêu thụ bởi process | Phân tích mức dùng CPU |
| **Thread CPU time** | CPU time của một thread | Profiling thread |
| **Cycle counter** | Chu kỳ/counter của CPU theo kiến trúc | Phân tích mức thấp khi hiểu rõ semantics |
| **Hardware clock/RTC** | Mốc thời gian do thiết bị duy trì | Thời gian khi khởi động hoặc khi hệ thống tắt, tùy nền tảng |

Tên gọi và bảo đảm cụ thể khác nhau giữa OS/runtime. Không nên suy ra semantics chỉ từ tên API; cần đọc tài liệu về monotonicity, suspend behavior, resolution, frequency và domain.

## 8. Đồng bộ thời gian: NTP, slew và step

Máy tính thường hiệu chỉnh wall clock bằng nguồn thời gian bên ngoài. NTP và các dịch vụ đồng bộ có thể ước lượng offset và điều chỉnh clock.

### 8.1. Step adjustment

Clock có thể được đặt nhảy tới một thời điểm mới. Nếu nhảy tiến, một số timestamp có thể bị bỏ qua; nếu nhảy lùi, timestamp mới có thể nhỏ hơn timestamp đã ghi trước đó.

### 8.2. Slew adjustment

Thay vì nhảy tức thời, hệ thống có thể tăng/giảm tốc độ clock trong một khoảng thời gian để bù offset. Wall clock vẫn có thể chạy theo hướng tiến nhưng tốc độ tạm thời khác mức danh định.

### 8.3. Leap second và cách biểu diễn thời gian

UTC có quy tắc leap second; hệ thống và dịch vụ thời gian có thể xử lý bằng cách lặp, step, smear hoặc cách khác tùy cấu hình. Do đó không nên giả định mọi hệ thống biểu diễn leap second giống nhau. Với timestamp liên hệ thống, cần hiểu format, time scale và policy đồng bộ.

### 8.4. Clock skew giữa các máy

Hai máy có wall clock khác nhau có thể ghi log với timestamp không đúng thứ tự thực tế. Nếu cần quan hệ nhân quả, nên kết hợp:

- Request/correlation ID.
- Sequence number hoặc offset do nguồn cấp.
- Logical clock hoặc version theo workload.
- Monotonic duration trong từng process.
- Đồng bộ wall clock để hỗ trợ điều tra, nhưng không coi timestamp là bằng chứng tuyệt đối về thứ tự.

## 9. Chi phí đọc đồng hồ (read cost)

Đọc clock là một thao tác có chi phí. Tùy nền tảng, nó có thể:

- Gọi system call chuyển từ user mode sang kernel mode.
- Đọc vùng dữ liệu do OS chia sẻ với process.
- Đọc hardware counter.
- Thực hiện chuyển đổi counter thành đơn vị thời gian.
- Cần memory barrier hoặc xử lý đồng bộ đặc biệt.
- Chạy qua runtime wrapper hoặc virtualized clock source.

Một clock API có thể rất nhanh trên một hệ thống nhờ cơ chế user-space như vDSO, nhưng chậm hơn trên hệ thống khác nếu phải vào kernel hoặc đọc nguồn clock khác. Không có một chi phí cố định đúng cho mọi OS, CPU và runtime.

### 9.1. System call và user-space fast path

Trên một số hệ Unix-like, vDSO cho phép process đọc một số clock mà không cần system call đầy đủ. Trên các nền tảng khác có cơ chế tương tự hoặc implementation khác. Dù đường đọc nhanh hơn, API vẫn phải bảo đảm semantics của clock và có thể cần xử lý cập nhật dữ liệu do kernel cung cấp.

### 9.2. Hardware counter không phải lúc nào cũng là thời gian trực tiếp

CPU có thể cung cấp counter tăng theo chu kỳ hoặc theo clock source. Runtime/OS có thể cần hiệu chỉnh tần số, offset và đồng bộ giữa core. Một số counter thay đổi theo trạng thái CPU hoặc không đồng bộ giữa core trên phần cứng cũ/đặc thù.

Không nên tự đọc cycle counter rồi nhân với một tần số danh nghĩa nếu chưa hiểu invariant, migration giữa core, virtualization và power management.

### 9.3. Chi phí chuyển đổi đơn vị

Ngay cả khi đọc raw counter rất nhanh, chuyển counter sang nanosecond có thể cần phép nhân/chia, hiệu chỉnh tần số hoặc truy cập dữ liệu calibration. API high-level có thể gom các bước này để cung cấp semantics nhất quán.

## 10. Chi phí đọc ảnh hưởng phép đo như thế nào?

Giả sử cần đo một thao tác rất ngắn:

~~~text
start = read_clock()
do_tiny_operation()
end = read_clock()
duration = end - start
~~~

Thời gian quan sát bao gồm:

\[
T_{observed} = T_{read,start} + T_{operation} + T_{read,end} + T_{other}
\]

Trong đó `T_other` có thể gồm code đo, scheduler interruption, cache effects và các hoạt động runtime khác. Nếu thao tác chỉ mất vài chục nanosecond nhưng mỗi lần đọc clock có chi phí cùng bậc hoặc lớn hơn, phép đo có thể chủ yếu phản ánh overhead đo.

### 10.1. Đo baseline

Có thể đo cặp đọc clock liên tiếp để ước lượng overhead:

~~~text
repeat many times:
    a = read_clock()
    b = read_clock()
    record(b - a)
~~~

Kết quả không phải hằng số tuyệt đối. Nó phản ánh phân phối chi phí đọc trong môi trường đo tại thời điểm đó. Cần quan sát median và tail, không chỉ một lần đo.

### 10.2. Không trừ overhead một cách máy móc

Lấy thời gian đo rồi trừ một giá trị overhead trung bình có thể gây sai số nếu overhead biến động, cache state khác nhau hoặc compiler/runtime sắp xếp lại code. Tốt hơn là thiết kế benchmark sao cho công việc đủ dài hoặc đo nhiều lần để overhead tương đối nhỏ.

### 10.3. Đo nhiều thao tác trong một batch

Nếu một thao tác quá ngắn, chạy lặp N lần giữa hai lần đọc clock:

~~~text
start = read_clock()
repeat N times:
    do_operation()
end = read_clock()

average = (end - start) / N
~~~

Cách này amortize chi phí đọc clock. Tuy nhiên, cần bảo đảm compiler không loại bỏ công việc, dữ liệu/cache không biến đổi workload, và phép chia cho N phản ánh mục tiêu đo. Cũng nên đo nhiều batch để thấy phân phối.

## 11. Benchmark và nguồn sai số đo lường

Một phép benchmark có thể bị ảnh hưởng bởi:

- Clock resolution và quantization.
- Read cost.
- Scheduler preemption và context switch.
- CPU frequency scaling/turbo.
- Thermal throttling.
- Cache warm-up và memory allocation.
- Garbage collection hoặc runtime background work.
- Interrupt và tiến trình khác.
- Virtual machine scheduling và host contention.
- JIT compilation hoặc lazy initialization nếu runtime có các cơ chế này.

### 11.1. Warm-up

Với runtime có JIT, cache hoặc lazy initialization, các lần chạy đầu có thể khác các lần chạy sau. Warm-up giúp đo steady-state nếu đó là mục tiêu. Nếu mục tiêu là startup latency, không nên warm-up rồi loại bỏ chính phần startup cần đo.

### 11.2. Phân phối thay vì một con số

Chạy nhiều lần và báo cáo median, p90/p95/p99, minimum/maximum cùng số mẫu khi cần. Minimum có thể gần với trường hợp ít nhiễu nhưng không đại diện cho latency người dùng thường gặp. Mean có thể bị kéo bởi outlier.

### 11.3. Đo wall duration và CPU time riêng

Wall duration gồm cả thời gian thread chờ I/O, bị deschedule hoặc chờ lock. CPU time chỉ tính thời gian CPU thực sự thực thi cho process/thread theo semantics clock. Hai đại lượng trả lời câu hỏi khác nhau.

## 12. Timer resolution không phải scheduling accuracy

Một timer có thể cho phép đặt deadline với đơn vị microsecond hoặc nanosecond, nhưng callback không được bảo đảm bắt đầu đúng thời điểm đó.

Thời điểm thực tế còn phụ thuộc:

- Timer hardware và kernel timer subsystem.
- Timer coalescing/power policy.
- Scheduler và mức ưu tiên thread.
- CPU đang bận hoặc bị giới hạn quota.
- Event loop đang xử lý callback khác.
- Virtualization và host scheduling.

Ví dụ, đặt timer 1 ms chỉ có nghĩa API nhận một khoảng/deadline ở mức đó theo contract. Callback có thể chạy trễ hơn vì thread chưa được cấp CPU. Độ phân giải timer và độ trễ dispatch là hai thuộc tính khác nhau.

## 13. Độ phân giải của clock và độ phân giải của timer

Clock API dùng để đọc thời gian và timer API dùng để yêu cầu đánh thức/lên lịch là hai phần có liên quan nhưng không nhất thiết cùng độ phân giải.

| Thuộc tính | Clock read | Timer |
|---|---|---|
| Mục đích | Quan sát thời điểm hoặc duration | Yêu cầu hành động ở một thời điểm/khoảng |
| Độ phân giải | Bước giá trị có thể quan sát | Bước deadline/timer có thể yêu cầu hoặc xử lý |
| Sai số | Offset, drift, quantization | Expiration error, dispatch delay, jitter |
| Phụ thuộc scheduler | Không nhất thiết ảnh hưởng giá trị đọc trực tiếp | Ảnh hưởng lúc callback/thread được chạy |
| Ví dụ | Đọc monotonic timestamp | Sleep 10 ms hoặc schedule callback |

Một clock high-resolution không đảm bảo timer high-resolution. Một timer có granularity nhỏ cũng không đảm bảo scheduler có thể chạy handler đúng hạn.

## 14. Đo thời gian ngắn hơn resolution

Nếu thao tác nhanh hơn resolution, nhiều phép đo có thể cho duration bằng 0 hoặc cùng một bước:

~~~text
start = clock()  // 100 ms
operation()
end = clock()    // 100 ms
duration = 0 ms
~~~

Điều này không chứng minh thao tác không tốn thời gian. Nó chỉ cho biết chênh lệch nhỏ hơn mức clock phân biệt được trong lần đo đó.

Các cách xử lý:

- Lặp operation nhiều lần giữa hai lần đọc.
- Chọn high-resolution monotonic/performance counter phù hợp.
- Dùng profiler hoặc tracing chuyên dụng.
- Tăng kích thước workload để duration vượt xa resolution và read cost.
- Báo cáo giới hạn đo thay vì ghi số 0 như kết quả tuyệt đối.

Không nên nội suy độ phân giải cao hơn từ vài lần đọc giống nhau nếu không có mô hình và hiệu chuẩn phù hợp.

## 15. Clock frequency và chuyển đổi counter

Một clock source dạng counter có thể tăng theo tần số \(f\) ticks mỗi giây. Khoảng thời gian có thể được ước lượng:

\[
\Delta t = \frac{counter_{end} - counter_{start}}{f}
\]

Để phép tính đúng, cần biết:

- Counter có tăng đều theo thời gian không?
- Tần số có invariant hay thay đổi theo CPU power state?
- Counter có đồng bộ giữa core/socket không?
- Thread có thể migrate sang core khác giữa hai lần đọc không?
- Virtual machine có cung cấp counter ổn định không?
- Counter có wraparound hoặc reset không?

OS/runtime thường cung cấp API đã xử lý những vấn đề này. Dùng API chuẩn thường an toàn hơn tự diễn giải raw counter, trừ khi đang viết profiler hoặc hệ thống mức thấp với hiểu biết và kiểm thử phù hợp.

## 16. Suspend, sleep và clock domain

Không phải monotonic clock nào cũng tính thời gian suspend theo cùng cách. Một số clock tiếp tục tăng khi máy sleep; một số clock chỉ tính thời gian khi hệ thống đang chạy. Sự khác nhau quan trọng cho deadline và timeout:

- Timeout của một request đang chạy có thể không cần tính thời gian laptop sleep.
- Deadline lịch thực tế có thể cần tính cả thời gian máy suspend.
- Watchdog cần biết process đã không chạy bao lâu theo clock domain phù hợp.

Hãy kiểm tra tài liệu clock API về suspend behavior. Đừng giả định tất cả monotonic clock đều có cùng semantics.

## 17. Chọn clock theo mục đích

| Mục tiêu | Thuộc tính cần ưu tiên | Lựa chọn khái quát |
|---|---|---|
| Timestamp log | Mốc lịch có thể trao đổi | Wall clock, thường lưu UTC |
| Đo duration | Không đi lùi, độ phân giải đủ | Monotonic clock |
| Benchmark thao tác ngắn | Read cost thấp, resolution phù hợp, monotonic | Performance counter/monotonic high-resolution API |
| Timeout/deadline | Không bị chỉnh lùi bởi wall-clock update | Monotonic clock; cân nhắc suspend semantics |
| CPU profiling | Đo CPU thực sự tiêu thụ | Process/thread CPU-time clock |
| Đồng bộ timestamp giữa máy | Accuracy và clock sync | Wall clock đồng bộ; bổ sung ID/sequence để suy luận causal order |
| Điều khiển timer | Timer granularity và dispatch latency | Timer API phù hợp cùng scheduler/event loop |

Không có một clock tốt nhất cho mọi việc. Chọn sai clock có thể tạo lỗi logic dù API vẫn trả giá trị hợp lệ.

## 18. Ví dụ: đo latency của một thao tác

Một cách đo duration:

~~~text
start = monotonic_now()
result = perform_operation()
end = monotonic_now()

elapsed = end - start
record_latency(elapsed)
~~~

Nếu thao tác có thể thất bại, vẫn cần quyết định có đo cả thời gian lỗi hay không. Nếu có nhiều phase, có thể ghi các mốc monotonic riêng để phân rã:

~~~text
t0 = monotonic_now()
parse_request()
t1 = monotonic_now()
query_storage()
t2 = monotonic_now()
serialize_response()
t3 = monotonic_now()

parse_duration = t1 - t0
storage_duration = t2 - t1
serialize_duration = t3 - t2
~~~

Timestamp wall clock có thể được ghi kèm để liên kết log giữa hệ thống, nhưng duration nên tính từ monotonic clock trong cùng clock domain.

## 19. Ví dụ: đo CPU time và wall time

Giả sử một task chạy 100 ms wall time nhưng chỉ tiêu thụ 30 ms CPU time:

- 30 ms là thời gian CPU được cấp cho task theo clock CPU-time.
- 70 ms còn lại có thể là chờ I/O, chờ lock, bị deschedule hoặc chờ tài nguyên khác.

Nếu task chạy đa luồng, tổng process CPU time có thể lớn hơn wall duration vì nhiều thread dùng CPU song song. Do đó không được giả định CPU time luôn nhỏ hơn wall time.

So sánh hai clock giúp phân biệt workload compute-bound với workload bị giới hạn bởi I/O hoặc scheduling, nhưng cần thêm profiling để xác định nguyên nhân cụ thể.

## 20. Đo chi phí đọc clock một cách có kiểm soát

Một benchmark đọc clock nên:

1. Chọn đúng loại clock cần đánh giá.
2. Warm-up API và runtime nếu mục tiêu là steady-state.
3. Đọc clock nhiều lần trong vòng lặp.
4. Giảm logging và allocation trong vùng đo.
5. Ghi số lần đọc và thời gian tổng.
6. Lặp nhiều batch.
7. Báo cáo phân phối thay vì chỉ một mẫu.
8. Thử trên phần cứng/OS/runtime thực tế sẽ triển khai.

~~~text
for each batch:
    start = monotonic_now()
    repeat N times:
        value = read_clock()
        consume(value)  // tránh compiler loại bỏ nếu cần
    end = monotonic_now()
    cost_per_read = (end - start) / N
~~~

Phép đo này vẫn có overhead của vòng lặp, gọi hàm, lưu giá trị và clock dùng để đo chính nó. Nó ước lượng chi phí trung bình trong điều kiện benchmark, không phải hằng số tuyệt đối cho mọi call site.

### 20.1. Không để compiler loại bỏ phép đo

Trong benchmark tối ưu hóa, compiler có thể loại bỏ hoặc biến đổi code nếu kết quả đọc không được sử dụng theo cách quan sát được. Dùng cơ chế benchmark/profiler chuẩn hoặc consume kết quả đúng cách, tránh thêm synchronization quá nặng làm thay đổi chính thao tác cần đo.

### 20.2. Đọc clock có thể ảnh hưởng cache và CPU pipeline

Một thao tác đọc counter có thể làm thay đổi trạng thái pipeline, cache hoặc thứ tự thực thi. Với phép đo cực ngắn, overhead này có thể đáng kể. Cần benchmark cả workload thật, không chỉ benchmark riêng API clock.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Đơn vị nanosecond nghĩa accuracy nanosecond.” | Đơn vị biểu diễn không nói lên độ chính xác của clock. |
| “Resolution cao đồng nghĩa clock chính xác.” | Resolution, accuracy và precision là thuộc tính khác nhau. |
| “Hai lần đọc bằng nhau nghĩa không có thời gian trôi qua.” | Duration có thể nhỏ hơn resolution hoặc bị lượng tử hóa. |
| “Wall clock luôn tăng.” | Wall clock có thể step hoặc bị điều chỉnh lùi/tiến. |
| “Dùng wall clock để đo duration là đủ.” | Điều chỉnh thời gian có thể làm duration sai; dùng monotonic clock. |
| “Monotonic clock dùng để ghi ngày giờ.” | Nó thường không có ý nghĩa lịch hoặc không so sánh được giữa máy. |
| “Timer 1 ms bảo đảm callback chạy sau đúng 1 ms.” | Scheduler/event loop có thể dispatch muộn; resolution khác scheduling accuracy. |
| “Đọc clock không đáng kể.” | Read cost có thể chi phối phép đo thao tác rất ngắn. |
| “Có thể trừ một overhead cố định khỏi mọi phép đo.” | Read cost và nhiễu biến động; subtraction đơn giản có thể tạo sai số. |
| “CPU time và wall time là một.” | CPU time đo thời gian CPU; wall time gồm cả chờ và scheduling delay. |
| “Raw CPU cycle counter luôn đồng bộ giữa core.” | Điều này phụ thuộc kiến trúc, OS, virtualization và clock source. |
| “Monotonic luôn tính thời gian máy sleep.” | Suspend behavior tùy clock API. |
| “NTP chỉ làm clock nhảy.” | Hệ thống có thể step hoặc slew tùy offset/policy. |
| “Timestamp giữa hai máy xác định chắc chắn thứ tự nhân quả.” | Clock skew khiến timestamp có thể không phản ánh causal order. |

## 22. Cách tư duy về resolution, accuracy và read cost

~~~text
            CLOCK SOURCE
                 |
          READ CLOCK VALUE
                 |
      +----------+-----------+
      |          |           |
  RESOLUTION  ACCURACY   READ COST
      |          |           |
  Bước đo     Sai lệch      Overhead
  nhỏ nhất    reference     mỗi lần đọc
      \          |           /
       \         |          /
          MEASUREMENT QUALITY
                 |
       CHỌN CLOCK THEO MỤC ĐÍCH
        /          |          \
    TIMESTAMP   DURATION     CPU PROFILE
    WALL CLOCK  MONOTONIC   CPU-TIME CLOCK
                 |
       ĐÁNH GIÁ JITTER / QUANTIZATION
~~~

Resolution cho biết clock phân biệt được bước thời gian nhỏ tới đâu; accuracy cho biết giá trị gần reference tới mức nào; precision/stability mô tả tính lặp lại và drift; read cost cho biết bản thân phép đo tiêu tốn bao nhiêu tài nguyên. Timer granularity và scheduler latency còn quyết định thời điểm callback thực sự chạy.

Khi chọn clock, hãy xác định **cần timestamp lịch hay duration, có cần monotonicity không, sai số tham chiếu chấp nhận được bao nhiêu, resolution có đủ cho workload không, clock có bị điều chỉnh hoặc dừng khi suspend không và chi phí đọc có làm méo phép đo không**. Đánh giá các thuộc tính trên môi trường triển khai thực tế giúp runtime và ứng dụng đo, lập lịch và chẩn đoán thời gian đáng tin cậy hơn, độc lập với một ngôn ngữ lập trình cụ thể.
