# Ảnh hưởng của điều chỉnh đồng hồ đến phép đo thời gian

## 1. Vì sao điều chỉnh đồng hồ có thể làm sai phép đo?

Một chương trình thường cần trả lời hai câu hỏi khác nhau:

- **Khi nào sự kiện xảy ra?** Ví dụ: đơn hàng được tạo lúc nào, log ghi nhận lúc nào, chứng chỉ hết hạn vào ngày nào.
- **Đã trôi qua bao lâu?** Ví dụ: request mất bao nhiêu mili giây, một tác vụ đã chạy bao lâu, còn bao nhiêu thời gian trước deadline.

Hai câu hỏi này cần hai cách nhìn thời gian khác nhau. Đồng hồ thời gian thực (wall clock/realtime clock) biểu diễn mốc thời gian dân sự và có thể được điều chỉnh để khớp UTC. Đồng hồ đơn điệu (monotonic clock) được thiết kế để đo khoảng thời gian và không đi lùi trong quá trình hoạt động bình thường.

Nếu chương trình đo duration bằng wall clock, một lần đồng bộ NTP hoặc người vận hành chỉnh giờ có thể khiến phép trừ timestamp cho kết quả âm, quá lớn hoặc quá nhỏ. Nếu chương trình dùng monotonic timestamp để ghi thời điểm sự kiện cần đối chiếu giữa máy khác nhau, giá trị đó lại không có ý nghĩa lịch dân sự và thường không thể so sánh giữa các máy.

Bài học thuộc chương **Thời gian và bộ định thời** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các nguyên lý áp dụng cho hệ điều hành, runtime native, máy ảo, scheduler, server, database, logging và hệ thống phân tán.

**Ý chính:** dùng realtime clock để ghi mốc thời gian; dùng monotonic clock để đo duration và deadline. Điều chỉnh đồng hồ dân sự không nên làm đảo ngược phép đo thời lượng của một tiến trình.

## 2. Wall clock và monotonic clock

| Thuộc tính | Realtime / wall clock | Monotonic clock |
| --- | --- | --- |
| **Mục đích** | Biểu diễn thời điểm theo lịch/UTC | Đo thời gian đã trôi qua |
| **Có thể chỉnh theo đồng bộ thời gian?** | Có; có thể step hoặc slew | Thường không bị chỉnh lùi/tiến theo cách của wall clock |
| **Có thể đi lùi?** | Có thể, nếu đồng hồ bị step lùi | Không được phép đi lùi theo contract monotonic thông thường |
| **So sánh giữa máy?** | Có thể so sánh nếu đồng hồ được đồng bộ, nhưng vẫn có sai số | Thường chỉ có ý nghĩa trong cùng clock domain/máy |
| **Dùng cho** | Log timestamp, ngày hết hạn, thời điểm nghiệp vụ | Duration, timeout, deadline, latency |

Tên API và chi tiết monotonic clock khác nhau giữa các hệ điều hành. Một số API monotonic có tính thời gian máy suspend, một số API khác không tính; cần chọn loại phù hợp với yêu cầu.

### Ví dụ về hai mục tiêu

- Ghi nhận một giao dịch được xác nhận lúc 2026-12-03T10:30:00Z: cần mốc realtime.
- Đo thao tác database mất 45 ms: cần monotonic clock.
- Đặt deadline request còn 2 giây: cần deadline dựa trên monotonic clock.
- Lên lịch cuộc họp lúc 09:00 ngày mai theo múi giờ địa phương: cần lịch dân sự, timezone và quy tắc lịch.

## 3. Vì sao wall clock có thể thay đổi?

Đồng hồ dân sự của máy có thể lệch so với thời gian chuẩn vì:

- Đồng hồ phần cứng chạy nhanh hoặc chậm so với chuẩn.
- Máy tắt hoặc mất nguồn trong thời gian dài.
- RTC không được đặt đúng hoặc pin RTC yếu.
- Máy khởi động với thời gian ban đầu chưa chính xác.
- NTP hoặc dịch vụ đồng bộ điều chỉnh offset và tần số đồng hồ.
- Người vận hành hoặc phần mềm thay đổi thời gian.
- Máy ảo được restore snapshot, migrate hoặc resume.

Hệ điều hành thường duy trì clock system và định kỳ hiệu chỉnh nó. Mục tiêu là làm wall clock bám sát nguồn thời gian chuẩn, nhưng việc hiệu chỉnh có thể thay đổi cách timestamp tiến triển.

## 4. Clock offset, drift và skew

Ba thuật ngữ thường được dùng khi nói về sai lệch đồng hồ:

- **Offset:** chênh lệch thời gian giữa đồng hồ của máy và một nguồn tham chiếu tại một thời điểm.
- **Drift:** tốc độ đồng hồ lệch dần theo thời gian do tần số oscillator khác với chuẩn.
- **Skew:** độ lệch giữa hai đồng hồ hoặc hai miền thời gian; trong một số tài liệu, thuật ngữ này được dùng gần nghĩa với offset hoặc để nói về khác biệt tốc độ.

Ví dụ, nếu đồng hồ máy chạy nhanh hơn chuẩn 20 phần triệu (20 ppm), sai lệch có thể tăng xấp xỉ 1,728 giây mỗi ngày nếu không được hiệu chỉnh:

~~~text
20 ppm = 20 / 1,000,000
1 ngày = 86,400 giây
drift mỗi ngày ≈ 86,400 × 20 / 1,000,000
             ≈ 1.728 giây
~~~

Drift là vấn đề về tốc độ đồng hồ; offset là chênh lệch hiện tại. Một lần đồng bộ có thể giảm offset, nhưng nếu oscillator vẫn drift thì sai lệch sẽ tiếp tục tăng.

## 5. NTP điều chỉnh đồng hồ như thế nào?

NTP (Network Time Protocol) giúp máy đồng bộ thời gian với các nguồn thời gian qua mạng. Client ước lượng offset và delay từ các lần trao đổi, sau đó hệ điều hành hoặc dịch vụ thời gian điều chỉnh clock.

Có hai cách điều chỉnh thường được nhắc tới:

- **Step:** thay đổi thời gian clock ngay một lượng đáng kể, tiến hoặc lùi.
- **Slew:** điều chỉnh tốc độ clock trong một khoảng thời gian để dần thu hẹp offset mà không tạo bước nhảy đột ngột trong wall clock.

Hành vi thực tế phụ thuộc OS, daemon, độ lớn sai lệch và cấu hình. Một số triển khai step khi offset lớn, slew khi offset nhỏ; không có một ngưỡng chung cho mọi hệ thống.

## 6. Step adjustment: đồng hồ nhảy tiến hoặc lùi

Khi wall clock được step:

- **Step forward:** thời gian nhảy tới phía trước. Một số timestamp hoặc deadline dựa trên wall clock có thể có vẻ đã vượt qua ngay lập tức.
- **Step backward:** thời gian nhảy lùi. Timestamp mới có thể nhỏ hơn timestamp vừa ghi trước đó.

Ví dụ:

~~~text
Wall clock trước step:  10:00:10
Wall clock sau step:    10:00:03

start = 10:00:08
end   = 10:00:05
end - start = -3 giây
~~~

Phép đo âm không có nghĩa tác vụ chạy ngược thời gian. Nó cho thấy chương trình đã dùng clock có thể bị chỉnh lùi để đo duration.

### Hệ quả có thể gặp

- Duration âm hoặc bất thường.
- Timeout kích hoạt quá sớm sau step forward.
- Timeout bị kéo dài sau step backward.
- Log timestamp không tăng đơn điệu.
- Cache hoặc token expiry dựa trên wall clock có hành vi bất ngờ.
- Scheduler xử lý timer absolute theo chính sách riêng của OS.

## 7. Slew adjustment: thay đổi tốc độ thay vì nhảy giờ

Với slew, hệ thống điều chỉnh tốc độ tiến của clock trong một khoảng thời gian. Nếu clock đang chậm, nó có thể chạy nhanh hơn bình thường; nếu clock đang nhanh, nó có thể chạy chậm hơn để offset dần giảm.

Ví dụ khái niệm:

~~~text
Clock bình thường:     1 giây thực → 1 giây clock
Slew nhanh hơn:        1 giây thực → 1.0001 giây clock
Slew chậm hơn:         1 giây thực → 0.9999 giây clock
~~~

Các con số chỉ minh họa. Tốc độ hiệu chỉnh thực tế phụ thuộc implementation và giới hạn điều chỉnh.

Slew tránh bước nhảy thời gian dân sự, nhưng không làm wall clock trở thành monotonic theo nghĩa dùng cho phép đo duration. Tốc độ clock vẫn có thể khác tốc độ chuẩn trong thời gian hiệu chỉnh.

## 8. Leap second và leap smear

UTC có quy tắc xử lý leap second để duy trì quan hệ giữa thời gian nguyên tử và thời gian quay của Trái Đất. Một số hệ thống biểu diễn hoặc xử lý giây nhuận bằng cách lặp, thêm hoặc điều chỉnh cách ánh xạ thời gian.

Một số nhà cung cấp dùng **leap smear**: phân tán ảnh hưởng của leap second trong một khoảng thời gian để tránh một bước nhảy hoặc giây lặp rõ rệt.

Điều cần nhớ:

- Không phải mọi máy/nhà cung cấp dùng cùng chiến lược.
- Hai hệ thống dùng nguồn thời gian khác nhau có thể lệch nhau trong giai đoạn smear.
- Ứng dụng không nên tự giả định mọi timestamp UTC đều có cùng cách biểu diễn giây nhuận.
- Monotonic clock dùng cho duration giúp tránh phụ thuộc vào cách wall clock biểu diễn leap second.

Nếu ứng dụng cần độ chính xác thời gian cao, phải biết nguồn thời gian và semantics leap-second của môi trường triển khai.

## 9. Đổi timezone và DST khác với chỉnh clock

Thay đổi múi giờ hoặc quy tắc daylight saving time (DST) thường thay đổi cách một thời điểm được hiển thị thành giờ địa phương, không nhất thiết thay đổi instant UTC bên dưới.

Ví dụ, cùng một instant có thể được hiển thị:

- 08:00 UTC.
- 15:00 ở một múi giờ UTC+7.

Nếu timezone database cập nhật quy tắc địa phương, một timestamp có thể được hiển thị khác trong tương lai mà instant UTC không đổi.

### DST tạo thời điểm địa phương mơ hồ hoặc không tồn tại

Ở vùng có DST:

- Khi đồng hồ chuyển tiến, một số giờ địa phương có thể không tồn tại.
- Khi đồng hồ chuyển lùi, một khoảng giờ địa phương có thể xuất hiện hai lần.

Vì vậy, lịch hẹn theo giờ địa phương cần lưu timezone/zone identifier và quy tắc xử lý ambiguity, không chỉ lưu một chuỗi «01:30».

Đổi timezone không nên làm thay đổi duration đo bằng monotonic clock.

## 10. Monotonic clock bảo đảm điều gì?

Monotonic clock cung cấp một bộ đếm thời gian không giảm theo thời gian trong clock domain của nó. Giá trị có thể là số tick, nanosecond hoặc đơn vị khác tính từ một mốc không nhất thiết có ý nghĩa lịch dân sự.

Đặc điểm:

- Dùng để lấy hai mốc rồi tính elapsed time.
- Không dùng để hiển thị ngày giờ cho người dùng.
- Không nên lưu làm timestamp toàn cục để so sánh giữa các máy.
- Có thể có độ phân giải và độ chính xác khác nhau.
- Cần xem API có tính thời gian suspend/resume hay không.

Monotonic không đồng nghĩa hoàn toàn chính xác. Clock vẫn có thể có sai số tần số, độ phân giải giới hạn hoặc bước lượng tử; contract chủ yếu bảo đảm không đi lùi.

## 11. Độ phân giải, độ chính xác và độ ổn định

Các khái niệm này khác nhau:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **Resolution (độ phân giải)** | Bước nhỏ nhất mà API có thể biểu diễn hoặc trả về |
| **Accuracy (độ chính xác)** | Mức gần với thời gian tham chiếu thực |
| **Precision (độ chụm)** | Mức nhất quán giữa các lần đo |
| **Stability (độ ổn định)** | Mức thay đổi của tần số/offset theo thời gian |
| **Monotonicity** | Giá trị không giảm theo thời gian |

API trả timestamp nanosecond không có nghĩa đồng hồ chính xác tới nanosecond. Độ phân giải biểu diễn không đồng nghĩa accuracy hoặc precision.

## 12. Đo duration đúng cách

Để đo thời gian một thao tác, lấy hai giá trị từ cùng một monotonic clock:

~~~text
start = monotonic_now()
perform_operation()
end = monotonic_now()

elapsed = end - start
~~~

Không dùng realtime timestamp cho phép đo duration nếu clock có thể bị điều chỉnh.

### Một số lưu ý

- Lấy start và end từ cùng clock domain.
- Không trộn giá trị monotonic với realtime.
- Dùng đơn vị rõ ràng: ns, µs, ms hoặc s.
- Tránh chuyển sang số floating-point có độ chính xác thấp quá sớm.
- Khi đo benchmark, lặp nhiều lần và xét phân phối, không chỉ một mẫu.
- Tách thời gian CPU thực thi khỏi wall elapsed time nếu cần phân tích sâu.

## 13. Wall elapsed time khác CPU time

**Wall elapsed time** là thời gian thực trôi qua từ lúc bắt đầu tới lúc kết thúc, bao gồm cả thời gian chờ I/O, scheduler và các tác nhân bên ngoài.

**CPU time** là thời gian CPU thực sự được tính cho process/thread theo semantics của hệ điều hành. Nó thường không tính toàn bộ thời gian chờ I/O hoặc thời gian bị deschedule.

Ví dụ:

| Giai đoạn | Thời gian |
| --- | ---: |
| CPU xử lý | 20 ms |
| Chờ database | 80 ms |
| Chờ scheduler/queue | 10 ms |
| Wall elapsed time gần đúng | 110 ms |

Nếu chỉ đo CPU time, chương trình có vẻ chạy 20 ms; nếu đo latency request, người dùng chờ khoảng 110 ms. Hai phép đo trả lời câu hỏi khác nhau.

## 14. Timer tương đối và timer tuyệt đối

Timer có thể được định nghĩa theo hai cách:

- **Relative timer:** kích hoạt sau một khoảng thời gian tính từ lúc đặt timer, ví dụ sau 5 giây.
- **Absolute timer:** kích hoạt khi clock đạt một thời điểm cụ thể, ví dụ lúc 10:00 UTC.

| Loại timer | Phù hợp với | Nhạy với điều chỉnh wall clock? |
| --- | --- | --- |
| Relative duration timer | Retry delay, sleep 2 giây, timeout | Nên dựa trên monotonic clock; semantics API cần kiểm tra |
| Absolute realtime timer | Báo thức, lịch chạy lúc 09:00, expiry theo instant UTC | Có thể bị ảnh hưởng bởi step/slew/timezone tùy cách biểu diễn |
| Monotonic deadline | Deadline request, giới hạn thời gian thực thi | Không bị wall-clock step làm đảo ngược elapsed time |

Không phải mọi API sleep/timer đều dùng cùng clock source. Cần đọc contract thay vì suy ra từ tên hàm.

## 15. Vì sao timer có thể chạy muộn?

Timer expiration thường chỉ làm công việc trở nên **sẵn sàng chạy**; scheduler vẫn phải cấp CPU cho callback/thread.

Timer có thể chạy muộn do:

- Event loop đang xử lý callback dài.
- Thread bị block hoặc scheduler chưa cấp CPU.
- Hệ thống quá tải.
- Timer coalescing hoặc power management.
- Độ phân giải timer giới hạn.
- Virtual machine bị deschedule.

Ví dụ, timer đặt 100 ms nhưng callback bắt đầu sau 145 ms. Deadline đã đến ở mốc 100 ms, nhưng callback phải chờ 45 ms mới được thực thi.

### Timer không phải cam kết thời gian thực

Trên hệ thống general-purpose, timer thường là best-effort hoặc có giới hạn độ trễ, không phải cam kết callback chạy chính xác tại nanosecond/millisecond đã đặt. Ứng dụng cần đo timer lateness nếu yêu cầu latency quan trọng.

## 16. Wall-clock adjustment ảnh hưởng timer ra sao?

Ảnh hưởng phụ thuộc clock mà timer sử dụng:

- **Absolute realtime timer:** nếu đặt theo thời điểm dân sự, step hoặc slew có thể làm thời điểm kích hoạt quan sát được thay đổi.
- **Relative monotonic timer:** thường giữ khoảng thời gian tương đối ổn định trước các điều chỉnh wall clock.
- **Timer dựa trên clock tính cả suspend:** có thể hết hạn trong lúc máy ngủ và sẵn sàng ngay sau resume.
- **Timer không tính suspend:** thời gian ngủ có thể không được tính vào duration.

Các API và hệ điều hành có chính sách khác nhau. Một ứng dụng cần biết timer có dựa trên realtime, monotonic, monotonic-with-suspend hay clock khác.

## 17. Suspend và resume của máy

Khi laptop hoặc máy ảo suspend, CPU không thực thi ứng dụng bình thường. Sau resume, câu hỏi là deadline có tính khoảng thời gian máy ngủ hay không.

Ví dụ, ứng dụng đặt timeout 10 phút rồi máy sleep 30 phút:

- Với clock không tính thời gian suspend, elapsed time có thể chỉ tăng theo thời gian máy thực thi/clock hoạt động.
- Với clock tính cả suspend, deadline 10 phút đã vượt qua khi máy resume.

Trên Linux, các clock như CLOCK_MONOTONIC và CLOCK_BOOTTIME có semantics khác nhau về thời gian suspend. Các nền tảng khác có API và quy tắc riêng.

### Chọn theo yêu cầu

- Timeout cần hết hạn kể cả khi máy ngủ: chọn clock/timer có tính suspend.
- Đo thời gian thực thi của process không tính thời gian suspend: chọn clock phù hợp với định nghĩa đó.
- Lịch dân sự như «lúc 8 giờ sáng»: dùng realtime/calendar semantics, không dùng monotonic timestamp.

## 18. Deadline nên dùng monotonic clock

Thay vì tính timeout bằng cách lưu wall-clock start rồi cộng duration, có thể tạo deadline monotonic:

~~~text
deadline = monotonic_now() + timeout_duration

while work_not_complete:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        timeout()
        break
    wait_for_event_at_most(remaining)
~~~

Nếu wall clock được step lùi hoặc tiến, phép tính remaining vẫn dựa trên monotonic clock và không bị đảo ngược.

### Truyền deadline qua nhiều lớp

Khi request đi qua nhiều dependency, nên truyền cùng deadline hoặc ngân sách thời gian còn lại. Nếu mỗi lớp đặt timeout mới đầy đủ, tổng thời gian có thể vượt mục tiêu ban đầu.

Không truyền raw monotonic timestamp sang máy khác như một deadline toàn cục. Monotonic epoch/domain thường chỉ có ý nghĩa trên máy tạo ra nó. Với RPC, truyền deadline tương đối còn lại hoặc một deadline theo protocol có quy tắc đồng bộ/độ lệch rõ ràng.

## 19. Timestamp log có thể không tăng đơn điệu

Log thường ghi wall-clock timestamp để người vận hành đối chiếu với sự kiện ngoài hệ thống. Nếu clock step lùi, log mới có thể mang timestamp nhỏ hơn log cũ.

Ví dụ:

~~~text
10:00:10.100 request_started
10:00:03.200 clock_adjusted
10:00:03.250 request_completed
~~~

Nếu chỉ sắp xếp log theo wall-clock timestamp, thứ tự hiển thị có thể không phản ánh thứ tự thực thi.

### Cải thiện correlation

- Ghi cả wall-clock timestamp và monotonic elapsed/delta khi phù hợp.
- Dùng sequence number hoặc event ID trong một process.
- Dùng request/trace ID để liên kết sự kiện.
- Ghi nhận nguồn clock hoặc sự kiện clock adjustment nếu hệ thống hỗ trợ.
- Trong hệ thống phân tán, không giả định timestamp vật lý đủ để xác định thứ tự nhân quả.

## 20. Đồng hồ giữa nhiều máy không hoàn toàn giống nhau

Hai máy có thể cùng dùng UTC nhưng vẫn có offset và drift khác nhau. Nguyên nhân:

- Nguồn NTP khác nhau.
- Mạng có latency bất đối xứng.
- Oscillator và phần cứng khác nhau.
- Máy bị suspend hoặc migrate.
- Một máy đang step/slew trong khi máy khác chưa điều chỉnh.
- Chính sách leap smear khác nhau.

Do đó, timestamp từ hai máy có thể lệch vài mili giây, hàng trăm mili giây hoặc hơn tùy môi trường. Độ chính xác phụ thuộc cấu hình và chất lượng đồng bộ.

### Timestamp không tự chứng minh thứ tự nhân quả

Nếu service A ghi sự kiện lúc 10:00:00.010 và service B ghi lúc 10:00:00.008, không thể kết luận B xảy ra trước A nếu hai clock có sai số. Dùng trace context, sequence, causal metadata hoặc logical clock khi cần thứ tự nhân quả.

## 21. Physical clock và logical clock

**Physical clock** cố gắng biểu diễn thời gian thực theo UTC hoặc một thang thời gian vật lý. **Logical clock** biểu diễn quan hệ thứ tự giữa sự kiện, không nhất thiết gắn với giây/phút dân sự.

Ví dụ:

- Sequence number tăng trong một process.
- Lamport clock.
- Vector clock.
- Version number của một đối tượng.

Logical clock giúp trả lời sự kiện nào xảy ra trước theo quan hệ nhân quả hoặc thứ tự hệ thống, trong khi physical timestamp giúp liên hệ với thời gian ngoài đời. Hai loại bổ sung cho nhau, không thay thế hoàn toàn nhau.

## 22. Clock source và phần cứng

Hệ điều hành có thể lấy thời gian từ nhiều clock source:

- RTC (real-time clock) trên bo mạch.
- Timer/counter phần cứng.
- TSC hoặc counter CPU trên một số kiến trúc.
- Platform timer hoặc nguồn thời gian của hypervisor.
- Nguồn clock ảo do môi trường máy ảo cung cấp.

OS thường cung cấp API thống nhất để ứng dụng không phải tự đọc counter phần cứng. Clock source có thể khác về độ phân giải, chi phí đọc, độ ổn định và hành vi khi CPU frequency/VM state thay đổi.

Không nên tự coi một counter CPU thô là đồng hồ thời gian ổn định nếu chưa hiểu invariant, synchronization và scaling của kiến trúc.

## 23. Virtual machine và container

Trong môi trường ảo hóa:

- Hypervisor có thể điều chỉnh hoặc ảo hóa clock source.
- VM có thể bị pause, snapshot, restore hoặc migrate.
- Guest clock có thể cần đồng bộ lại sau resume/migration.
- Container thường chia sẻ kernel clock của host, nhưng runtime/container environment có thể giới hạn hoặc ảo hóa một số nguồn thời gian tùy nền tảng.

Ứng dụng nên dùng clock API do OS/runtime cung cấp, không tự giả định clock của VM luôn tiến đều như phần cứng vật lý.

### Snapshot/restore

Nếu một VM được restore về snapshot cũ, state trong RAM có thể chứa timestamp monotonic đã lưu trước đó. Việc tiếp tục dùng timestamp đó như thể clock domain chưa thay đổi có thể sai tùy hypervisor và API. Không nên persist monotonic timestamp qua reboot/restore nếu contract không bảo đảm.

## 24. Persist timestamp và monotonic value

| Giá trị | Có nên lưu lâu dài? | Có nên trao đổi giữa máy? |
| --- | --- | --- |
| UTC realtime timestamp | Có, khi cần ghi thời điểm sự kiện | Có, nhưng cần biết sai số clock |
| Local date/time không kèm timezone | Chỉ khi semantics thật sự là giờ địa phương chưa gắn zone | Không nên dùng làm instant toàn cục |
| Monotonic timestamp | Thường không dùng làm mốc lâu dài qua reboot | Thường không; chỉ có ý nghĩa trong clock domain |
| Duration đã tính | Có thể lưu nếu định nghĩa và đơn vị rõ | Có thể trao đổi như số đo, kèm context nếu cần |
| Logical sequence/version | Có, theo phạm vi và quy tắc tạo | Có thể trao đổi theo protocol |

Không serialize monotonic raw value sang database rồi so sánh sau khi process/máy khởi động lại. Hãy lưu duration hoặc realtime timestamp tùy mục tiêu.

## 25. Cache expiry và token expiration

Expiry có thể mang hai nghĩa:

- «Hết hạn tại một instant UTC»: dùng realtime timestamp và chính sách timezone/clock skew rõ ràng.
- «Hết hạn sau N giây kể từ khi tạo trong process»: dùng monotonic deadline.

Với token hoặc credential được xác minh giữa nhiều máy, timestamp expiry thường là wall-clock instant. Hệ thống cần dung sai clock skew phù hợp, nhưng không nên cho phép dung sai quá lớn làm suy yếu chính sách bảo mật.

Với cache nội bộ, TTL tương đối có thể được quản lý bằng monotonic clock để wall-clock adjustment không làm entry hết hạn sớm hoặc muộn bất ngờ.

### Không trộn hai semantics

Nếu cache entry được tạo lúc 10:00 UTC và TTL là 60 giây, có thể lưu expiry instant hoặc lưu monotonic deadline trong process. Nhưng cần xác định điều gì xảy ra khi process restart, máy suspend hoặc cache được chia sẻ giữa nhiều máy.

## 26. Lịch chạy và timer dân sự

Một job như «chạy lúc 09:00 mỗi ngày theo giờ địa phương» là lịch dân sự, không phải khoảng delay cố định 24 giờ.

Ở vùng có DST, một ngày lịch có thể dài 23 hoặc 25 giờ. Nếu chỉ sleep 24 giờ sau lần chạy trước, thời điểm địa phương có thể trôi khỏi 09:00.

Thiết kế scheduler lịch cần:

- Lưu timezone/zone identifier.
- Xác định chính sách khi local time không tồn tại hoặc xuất hiện hai lần.
- Tính lần chạy kế tiếp từ calendar rules.
- Dùng realtime timer hoặc cơ chế scheduler tương ứng để chờ mốc.
- Sau khi wake, kiểm tra lại thời điểm và chính sách catch-up.

Đối với retry «sau 5 phút», relative monotonic timer thường phù hợp hơn lịch dân sự.

## 27. Đo benchmark khi clock có thể được điều chỉnh

Benchmark cần tránh bị ảnh hưởng bởi wall-clock step hoặc slew:

1. Dùng monotonic/high-resolution elapsed clock.
2. Warm up runtime, cache và code path nếu phù hợp.
3. Chạy đủ số mẫu.
4. Ghi p50, p95, p99 và phân phối thay vì chỉ average.
5. Tách CPU time, wall elapsed time và I/O wait nếu cần.
6. Ghi nhận CPU frequency, tải hệ thống, VM scheduling và clock source khi benchmark nhạy độ chính xác.
7. Không so sánh raw monotonic timestamp giữa máy hoặc giữa các lần boot.

### Sai số đo

- Độ phân giải clock giới hạn phép đo ngắn.
- Chi phí gọi clock API có thể đáng kể trong microbenchmark.
- Scheduler và interrupt làm nhiễu mẫu.
- JIT/compiler warmup và garbage collection có thể tạo outlier.
- NTP slew có thể thay đổi tốc độ wall clock trong lúc đo.

Với benchmark rất ngắn, cần dùng công cụ chuyên dụng và thống kê phù hợp.

## 28. Những lỗi thiết kế phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng wall clock đo duration | Duration âm hoặc bất thường sau clock step | Dùng monotonic clock |
| Dùng monotonic timestamp làm thời điểm log | Không đối chiếu được với lịch dân sự hoặc máy khác | Ghi realtime timestamp riêng |
| Dùng relative timeout dựa trên realtime | Timeout sớm/muộn khi đồng hồ bị chỉnh | Dùng monotonic deadline |
| Lưu monotonic timestamp qua reboot | Giá trị không còn cùng clock domain | Lưu UTC instant hoặc duration |
| Coi nanosecond resolution là accuracy nanosecond | Đánh giá sai chất lượng phép đo | Phân biệt resolution, accuracy và precision |
| Giả định sleep 24 giờ là cùng giờ ngày mai | Sai giờ khi DST hoặc thay đổi lịch | Dùng calendar scheduler với timezone |
| Giả định timer callback chạy đúng hạn | Bỏ sót scheduler delay/event-loop lag | Đo timer lateness và thiết kế tolerance |
| Trộn clock từ hai API | Phép trừ không có semantics rõ | Dùng cùng clock domain |
| So timestamp giữa hai máy để kết luận causal order | Kết luận sai do clock skew | Dùng trace/sequence/logical clock |
| Bỏ qua suspend/resume semantics | Timeout có thể không tính hoặc tính cả thời gian ngủ ngoài ý muốn | Chọn clock có suspend behavior phù hợp |

## 29. Quy trình chọn clock và timer

1. **Xác định câu hỏi:** cần biết thời điểm dân sự, duration, deadline hay lịch định kỳ?
2. **Chọn clock:** realtime cho instant; monotonic cho elapsed time/deadline; calendar/timezone cho lịch địa phương.
3. **Kiểm tra semantics:** clock có bị step/slew không, có tính suspend không, epoch và đơn vị là gì?
4. **Không trộn clock domain:** start/end và deadline phải dùng cùng loại clock phù hợp.
5. **Xác định failure behavior:** clock adjustment, reboot, VM restore và network partition ảnh hưởng thế nào?
6. **Chọn timer:** relative hoặc absolute theo yêu cầu.
7. **Tính scheduler delay:** callback có thể chạy muộn; đo lateness nếu cần.
8. **Xử lý clock skew:** đặc biệt khi timestamp/expiry được kiểm tra giữa nhiều máy.
9. **Persist đúng loại dữ liệu:** lưu instant UTC, duration hoặc logical sequence theo mục tiêu.
10. **Kiểm thử điều chỉnh clock:** step forward/backward, slew, suspend/resume và DST nếu ứng dụng có lịch địa phương.

## 30. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Đồng hồ hệ thống luôn tăng đều.» | Wall clock có thể step tiến/lùi hoặc slew. |
| «Lấy hai wall-clock timestamp rồi trừ luôn ra duration đúng.» | Điều chỉnh clock có thể làm kết quả sai hoặc âm. |
| «Monotonic clock là UTC chính xác.» | Monotonic đo elapsed time, không biểu diễn thời gian dân sự. |
| «Monotonic timestamp có thể so sánh giữa hai máy.» | Thường chỉ có ý nghĩa trong một clock domain/máy. |
| «Nanosecond API nghĩa accuracy nanosecond.» | Resolution không đồng nghĩa accuracy hoặc precision. |
| «Slew không ảnh hưởng phép đo.» | Slew thay đổi tốc độ wall clock; monotonic vẫn là lựa chọn phù hợp hơn cho duration. |
| «Đổi timezone làm thời gian thực trôi nhanh/chậm.» | Thường chỉ thay đổi cách hiển thị instant thành local time. |
| «Sleep 24 giờ tương đương cùng giờ ngày mai.» | DST và thay đổi lịch có thể làm giờ địa phương khác đi. |
| «Timer hết hạn là callback chạy ngay.» | Timer chỉ làm công việc sẵn sàng; scheduler có thể chạy muộn. |
| «Timeout nghĩa remote operation đã thất bại.» | Timeout chỉ nói caller chưa nhận kết quả trong deadline. |
| «NTP bảo đảm mọi máy có timestamp giống hệt nhau.» | NTP giảm offset nhưng vẫn có sai số và drift. |
| «Timestamp vật lý đủ để sắp thứ tự mọi event phân tán.» | Clock skew có thể làm sai thứ tự; cần causal/logical metadata. |

## 31. Tự kiểm tra

**Câu 1.** Vì sao nên dùng monotonic clock để đo thời gian xử lý một request?

**Câu 2.** Nếu wall clock bị step lùi 5 giây giữa start và end, phép đo duration có thể ra sao?

**Câu 3.** NTP slew khác NTP step như thế nào?

**Câu 4.** Đổi timezone có nhất thiết làm thay đổi instant UTC không?

**Câu 5.** Vì sao API trả timestamp nanosecond không chứng minh đồng hồ chính xác tới nanosecond?

**Câu 6.** Timer relative 10 phút có thể hết hạn trong lúc máy suspend không? Điều gì quyết định?

**Câu 7.** Vì sao deadline request nên dựa trên monotonic clock?

**Câu 8.** Vì sao không nên gửi raw monotonic timestamp từ máy A sang máy B?

**Câu 9.** Timer đã hết hạn nhưng callback chạy muộn 40 ms. Có nhất thiết timer sai không?

**Câu 10.** Một job cần chạy lúc 09:00 mỗi ngày theo timezone địa phương. Vì sao không nên chỉ sleep 24 giờ sau lần chạy trước?

### Gợi ý đáp án

1. Monotonic clock không đi lùi do wall-clock adjustment theo contract của nó, nên hiệu số start/end phù hợp để đo elapsed duration.
2. Duration có thể nhỏ hơn thực tế hoặc âm nếu step lùi đủ lớn.
3. Step thay đổi clock ngay lập tức; slew điều chỉnh tốc độ clock trong một khoảng thời gian để offset dần giảm.
4. **Không.** Thay timezone thường đổi cách hiển thị local time; instant UTC vẫn giữ nguyên.
5. Độ phân giải biểu diễn không phải độ chính xác so với thời gian tham chiếu; clock có thể có sai số và jitter lớn hơn nhiều.
6. Tùy clock/timer API có tính thời gian suspend hay không; cần chọn semantics phù hợp.
7. Wall clock có thể bị step/slew; monotonic deadline giữ phép tính remaining ổn định trước điều chỉnh wall clock.
8. Monotonic epoch/domain thường riêng máy hoặc lần boot; giá trị ở máy B không cùng gốc và không có ý nghĩa so sánh.
9. **Không.** Timer có thể đã đánh dấu task sẵn sàng đúng hạn nhưng scheduler/event loop chỉ chạy callback sau đó.
10. Ngày lịch có thể dài 23 hoặc 25 giờ do DST; cần calendar scheduling theo timezone và quy tắc địa phương.

## 32. Ghi nhớ

Khi đo thời gian hoặc đặt timer, hãy hỏi:

1. **Cần biết khi nào hay bao lâu?** Instant dân sự và elapsed duration là hai mục tiêu khác nhau.
2. **Clock có thể bị điều chỉnh không?** Realtime có thể step/slew; monotonic phù hợp cho duration.
3. **Clock có tính thời gian suspend không?** Điều này ảnh hưởng timeout sau khi máy resume.
4. **Timer là relative hay absolute?** Timeout và retry khác lịch chạy theo giờ địa phương.
5. **Callback có thể chạy muộn không?** Deadline và thời điểm thực thi là hai mốc khác nhau.
6. **Có so sánh giữa máy không?** Wall-clock timestamp có sai số; monotonic timestamp thường không thể trao đổi như instant toàn cục.

Realtime clock trả lời «sự kiện xảy ra vào thời điểm nào» và có thể được đồng bộ bằng step hoặc slew; monotonic clock trả lời «đã trôi qua bao lâu» và phù hợp cho duration, timeout cùng deadline. Timezone/DST thay đổi cách diễn giải lịch địa phương; suspend/resume, VM migration và clock skew có thể ảnh hưởng semantics của timer và timestamp. Độ phân giải cao không tự bảo đảm độ chính xác cao, và timer hết hạn không có nghĩa callback được chạy ngay lập tức.

Đối với **runtime của chương trình và phần mềm nói chung**, chọn đúng clock source giúp đo latency đáng tin cậy, đặt deadline ổn định, ghi log có thể đối chiếu, lập lịch theo lịch dân sự và tránh lỗi khi hệ thống đồng bộ hoặc điều chỉnh thời gian.
