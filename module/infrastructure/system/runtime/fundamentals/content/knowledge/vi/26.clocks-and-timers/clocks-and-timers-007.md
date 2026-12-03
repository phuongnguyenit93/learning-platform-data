# Sleep, timeout và deadline trong luồng xử lý

## Mục tiêu học tập

Trong chương **Thời gian và bộ định thời** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt sleep, yield, wait, timeout và deadline.
2. Hiểu vì sao sleep thường chỉ đặt thời điểm sớm nhất có thể tiếp tục, không bảo đảm thread chạy lại chính xác tại thời điểm đó.
3. Phân biệt đồng hồ monotonic với wall clock và chọn loại clock phù hợp cho đo thời gian, timeout hoặc lịch theo ngày giờ.
4. Thiết kế timeout tương đối và deadline tuyệt đối cho một thao tác hoặc toàn bộ request.
5. Xử lý đúng việc thức dậy sớm, spurious wakeup, cancellation và race giữa timeout với completion.
6. Chọn fixed delay, fixed rate và chính sách xử lý khi timer định kỳ bị trễ.
7. Tránh các lỗi như sleep để đồng bộ, cộng dồn sai số thời gian, tràn số đơn vị thời gian và chờ vượt deadline.
8. Đo lường độ trễ timer và kiểm thử hành vi thời gian trong điều kiện tải thực tế.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Sleep và timer có thể được cung cấp bởi runtime, thư viện, hệ điều hành hoặc thiết bị. Độ chính xác, độ phân giải và semantics khi máy sleep/suspend phụ thuộc clock và API cụ thể.

## 1. Vì sao chương trình cần sleep và timer?

Một chương trình không phải lúc nào cũng cần chạy liên tục. Nó có thể cần:

- Chờ một khoảng thời gian trước khi thử lại thao tác.
- Đợi một thiết bị hoặc dịch vụ phản hồi.
- Chạy công việc định kỳ.
- Giới hạn thời gian một request hoặc một thao tác.
- Đánh thức một worker vào thời điểm đã lên lịch.
- Tạm nhường CPU để công việc khác được thực thi.

Runtime và hệ điều hành cung cấp các cơ chế thời gian để chương trình biểu đạt những nhu cầu này. Tuy nhiên, **thời điểm một thread được phép tiếp tục** và **thời điểm scheduler thực sự cấp CPU cho thread đó** là hai việc khác nhau.

Một lời gọi sleep thường yêu cầu hệ thống không lập lịch thread trong ít nhất khoảng thời gian đã chỉ định. Khi khoảng thời gian đó kết thúc, thread trở lại trạng thái có thể chạy; nó vẫn phải chờ scheduler cấp CPU.

~~~mermaid
flowchart LR
    A["Thread đang chạy"] --> B["Yêu cầu sleep"]
    B --> C["Blocked / timer wait"]
    C --> D["Timer hết hạn"]
    D --> E["Runnable"]
    E --> F["Scheduler cấp CPU"]
    F --> G["Thread tiếp tục"]
~~~

Do đó, sleep 100 ms không có nghĩa thread chắc chắn chạy lại đúng sau 100 ms. Nó có thể chạy muộn hơn do timer granularity, scheduler, CPU contention hoặc hoạt động của hệ thống.

## 2. Sleep, yield, wait và timeout khác nhau

Các API có thể dùng tên gọi khác nhau, nhưng cần phân biệt mục đích:

| Cơ chế | Ý nghĩa | Điều gì khiến công việc tiếp tục? |
| --- | --- | --- |
| **Sleep** | Tạm ngừng thread hoặc task trong một khoảng thời gian | Khoảng thời gian hết hạn hoặc cơ chế đánh thức theo API |
| **Yield** | Nhường cơ hội chạy hiện tại cho công việc khác | Scheduler chọn lại công việc; thời điểm tiếp tục không được bảo đảm |
| **Wait** | Chờ một điều kiện, sự kiện hoặc tài nguyên | Predicate đúng, signal, completion hoặc cancellation |
| **Timed wait** | Chờ điều kiện nhưng giới hạn thời gian | Điều kiện xảy ra hoặc timeout |
| **Timeout** | Giới hạn thời gian chờ/thực hiện một thao tác | Hết thời gian thì API trả trạng thái timeout theo hợp đồng |
| **Deadline** | Thời điểm cuối cùng mà công việc được phép tiếp tục hoặc hoàn tất | Công việc hoàn tất trước deadline hoặc deadline hết |

### Sleep không phải là wait for condition

Sleep chỉ chờ thời gian. Nó không tự biết điều kiện nghiệp vụ đã xảy ra hay chưa.

Ví dụ, nếu một thread sleep 500 ms để chờ worker khác hoàn tất, worker có thể hoàn tất sau 10 ms nhưng thread vẫn ngủ gần hết khoảng thời gian còn lại. Ngược lại, worker có thể chưa hoàn tất sau 500 ms.

Nếu mục tiêu là chờ kết quả, hãy dùng future, event, condition variable, semaphore, join hoặc primitive phù hợp. Timed wait có thể giới hạn thời gian chờ nhưng vẫn cần kiểm tra điều kiện sau khi thức dậy.

### Yield không phải sleep

Yield thường báo scheduler rằng thread hiện tại sẵn sàng nhường cơ hội cho thread khác. Nó không đặt một khoảng thời gian tối thiểu để ngủ. Nếu không có công việc khác phù hợp, thread có thể được chạy lại gần như ngay lập tức.

Không dùng yield như một timer hoặc giả định rằng nó sẽ chờ một số millisecond nhất định.

## 3. Sleep không bảo đảm thời điểm chạy chính xác

Giả sử thread yêu cầu sleep 20 ms. Sau khoảng thời gian đó, timer có thể đánh dấu thread runnable. Nhưng để thread thực sự chạy lại còn phụ thuộc:

- Scheduler đang chạy thread nào.
- Số CPU logic có thể sử dụng.
- Mức ưu tiên và chính sách lập lịch.
- Các thread khác đang runnable.
- Interrupt, kernel work và tải hệ thống.
- Độ phân giải và cơ chế coalescing của timer.
- Runtime có thêm hàng đợi hoặc bước dispatch hay không.

Vì thế, sleep thường được hiểu là **không tiếp tục trước thời gian yêu cầu**, chứ không phải cam kết tiếp tục chính xác tại thời điểm đó.

### Độ trễ đánh thức

Có thể phân biệt:

- **Requested duration:** khoảng thời gian được yêu cầu.
- **Timer expiry:** thời điểm timer hết hạn theo clock được dùng.
- **Runnable delay:** thời gian từ khi timer hết hạn tới khi thread được đánh dấu runnable hoặc được đưa vào hàng đợi.
- **Wake-to-run latency:** thời gian từ lúc có thể chạy tới lúc scheduler thực sự cấp CPU.
- **Observed sleep duration:** thời gian thực tế đo được từ trước khi sleep tới khi thread tiếp tục.

Observed sleep duration thường lớn hơn requested duration. Nếu ứng dụng có yêu cầu latency nghiêm ngặt, cần đo phân bố thực tế thay vì chỉ dựa vào con số truyền cho sleep.

## 4. Timer resolution và timer accuracy

Hai khái niệm cần tách biệt:

- **Timer resolution:** mức độ chi tiết nhỏ nhất mà hệ thống có thể biểu diễn hoặc lập lịch mốc thời gian.
- **Timer accuracy/precision:** mức độ gần với thời điểm dự kiến mà timer thực sự hết hạn hoặc callback được xử lý.

Một hệ thống có thể biểu diễn thời gian theo nanosecond nhưng không có nghĩa sleep một nanosecond sẽ đánh thức thread sau đúng một nanosecond.

Độ chính xác còn bị ảnh hưởng bởi:

- Clock source và cách hệ điều hành đọc clock.
- Timer queue và độ phân giải phần cứng.
- Timer coalescing để tiết kiệm năng lượng.
- Scheduler latency.
- Virtualization hoặc container host load.
- Runtime event loop và hàng đợi callback.

### Timer coalescing

Hệ điều hành có thể gom các timer gần nhau để đánh thức CPU ít lần hơn. Điều này giảm tiêu thụ năng lượng nhưng làm callback có thể chạy trễ so với mốc yêu cầu.

Với tác vụ nền không cần chính xác tuyệt đối, coalescing thường có lợi. Với hệ thống thời gian thực hoặc thiết bị điều khiển, cần API và cấu hình timer có bảo đảm phù hợp.

Không nên yêu cầu độ phân giải cực cao nếu workload không cần; điều đó có thể tăng số lần wakeup và tiêu thụ điện năng mà không cải thiện kết quả quan sát được.

## 5. Wall clock và monotonic clock

Chương trình thường cần hai loại thời gian khác nhau:

### Wall clock (đồng hồ thời gian thực)

Wall clock biểu diễn ngày giờ theo lịch, thường được dùng cho:

- Hiển thị timestamp cho người dùng.
- Ghi thời điểm sự kiện.
- Lập lịch theo ngày hoặc giờ địa phương.
- Xử lý ngày hết hạn theo lịch.
- Đối chiếu log giữa các hệ thống khi clock được đồng bộ.

Wall clock có thể được điều chỉnh bởi NTP, quản trị viên, thay đổi cấu hình hoặc hệ thống ảo hóa. Thời gian có thể nhảy tiến hoặc lùi; múi giờ và daylight saving time cũng ảnh hưởng cách diễn giải ngày giờ địa phương.

### Monotonic clock

Monotonic clock được thiết kế để đo thời gian trôi qua mà không chạy lùi do chỉnh wall clock. Nó phù hợp cho:

- Đo elapsed time.
- Tính timeout.
- Tính deadline nội bộ.
- Đo latency và thời lượng xử lý.
- Lập lịch khoảng thời gian tương đối.

Ví dụ:

~~~text
start = monotonic_now()
perform_operation()
elapsed = monotonic_now() - start
~~~

Không nên dùng wall clock để đo elapsed time nếu hệ thống có thể điều chỉnh đồng hồ trong lúc thao tác chạy.

### Bảng lựa chọn

| Nhu cầu | Loại clock phù hợp |
| --- | --- |
| “Chạy lúc 09:00 ngày mai” | Wall clock / calendar time |
| “Chờ tối đa 3 giây” | Monotonic clock |
| “Request đã chạy bao lâu?” | Monotonic clock |
| “Sự kiện xảy ra lúc ngày giờ nào?” | Wall clock, có lưu timezone/UTC phù hợp |
| “Còn bao nhiêu thời gian tới deadline nội bộ?” | Monotonic clock |
| “Lịch bảo trì mỗi Chủ nhật lúc 02:00” | Calendar scheduler có xử lý timezone và DST |

## 6. Clock monotonic có thể xử lý suspend khác nhau

Không phải mọi monotonic clock đều có cùng semantics khi máy sleep hoặc suspend.

Một số clock chỉ đo thời gian khi hệ thống đang hoạt động; một số clock khác tiếp tục tính cả thời gian máy suspend. Tên API và hành vi cụ thể phụ thuộc OS.

Hãy xác định yêu cầu:

- Nếu laptop suspend 30 phút, deadline 5 phút có cần được xem là đã hết không?
- Timer của thiết bị nhúng có tiếp tục chạy trong sleep state không?
- Một lease phân tán có được tính qua thời gian máy suspend không?
- Một tác vụ định kỳ có cần chạy bù sau khi máy thức dậy không?

Nếu cần tính cả thời gian suspend, hãy chọn clock/API có semantics đó. Nếu chỉ muốn đo thời gian CPU/hệ thống hoạt động, clock không tính suspend có thể phù hợp hơn.

Không giả định mọi API tên “monotonic” đều xử lý suspend giống nhau. Đọc hợp đồng nền tảng và kiểm thử trên thiết bị mục tiêu.

## 7. Timeout tương đối và deadline tuyệt đối

**Timeout tương đối** mô tả khoảng thời gian tối đa được phép chờ, ví dụ 2 giây.

**Deadline tuyệt đối** mô tả mốc cuối cùng, ví dụ thời điểm D.

Hai cách có thể chuyển đổi:

\[
D = T_{\text{now}} + B
\]

Trong đó B là timeout budget còn lại và T là thời điểm hiện tại theo monotonic clock.

Khi thực hiện nhiều bước, nên tính deadline một lần rồi tính thời gian còn lại trước mỗi bước:

\[
B_{\text{remaining}} = \max(0, D - T_{\text{now}})
\]

~~~text
deadline = monotonic_now() + total_timeout

step_1(timeout = remaining(deadline))
step_2(timeout = remaining(deadline))
step_3(timeout = remaining(deadline))
~~~

Nếu mỗi bước lại được cấp timeout đầy đủ ban đầu, tổng thời gian có thể vượt giới hạn mà caller mong muốn.

### Ví dụ ngân sách thời gian

Một request có deadline 1 giây:

| Giai đoạn | Thời gian đã dùng | Budget còn lại |
| --- | ---: | ---: |
| Bắt đầu | 0 ms | 1.000 ms |
| Chờ queue | 120 ms | 880 ms |
| Kết nối | 180 ms | 700 ms |
| Gửi request | 20 ms | 680 ms |
| Chờ server | 450 ms | 230 ms |
| Nhận và xử lý response | 180 ms | 50 ms |

Các bước con cần dùng budget còn lại, không được tự bắt đầu lại đồng hồ 1 giây. Nếu deadline hết, hệ thống phải dừng bước mới và xử lý cancellation/cleanup theo hợp đồng.

## 8. Sleep theo duration và sleep tới deadline

Có hai cách phổ biến để chờ:

### Sleep một duration

~~~text
sleep(100 ms)
~~~

Đây là yêu cầu chờ một khoảng tương đối. Nếu có nhiều lần xử lý trước và sau sleep, thời gian thực tế của chu kỳ có thể cộng dồn thời gian xử lý và độ trễ scheduler.

### Sleep tới một deadline

~~~text
deadline = monotonic_now() + 100 ms

while true:
    remaining = deadline - monotonic_now()
    nếu remaining <= 0:
        break
    sleep(remaining)
~~~

Mẫu này dùng deadline để tránh sai số do tính toán duration từ các bước trước. Trong thực tế, sleep có thể thức dậy muộn; vòng lặp sẽ kiểm tra thời gian còn lại và kết thúc khi deadline đã qua.

Nếu cần chờ điều kiện, thay vì sleep lặp lại hãy dùng timed wait trên primitive phù hợp. Mỗi lần thức dậy vẫn cần kiểm tra predicate và deadline.

## 9. Timeout trong vòng lặp chờ điều kiện

Một lỗi thường gặp là dùng timeout đầy đủ sau mỗi lần wakeup:

~~~text
while not condition():
    wait(timeout = 1 second)
~~~

Nếu wait thức dậy do spurious wakeup hoặc tín hiệu không làm predicate đúng, vòng lặp có thể bắt đầu lại một giây mới. Tổng thời gian chờ có thể không bao giờ kết thúc.

Cách đúng hơn là giữ một deadline:

~~~text
deadline = monotonic_now() + 1 second

while not condition():
    remaining = deadline - monotonic_now()
    nếu remaining <= 0:
        return timeout
    wait(timeout = remaining)

return success
~~~

Condition variable thường yêu cầu predicate được kiểm tra dưới mutex và wait phải nhả mutex/đăng ký ngủ theo semantics nguyên tử của primitive. Khi thức dậy, phải lấy lại mutex và kiểm tra predicate trong vòng lặp.

### Spurious wakeup

Một timed wait có thể trở về dù điều kiện chưa đúng. Điều này có thể do spurious wakeup, signal cạnh tranh hoặc trạng thái đã bị thread khác thay đổi trước khi waiter chạy lại.

Không coi “wait returned” là “điều kiện đã thỏa mãn”. Chỉ predicate mới quyết định công việc có thể tiếp tục hay không.

## 10. Timeout và cancellation

Timeout là việc hết thời gian cho phép; cancellation là yêu cầu dừng công việc. Hai việc có liên quan nhưng không đồng nhất.

Khi timeout:

1. Đánh dấu thao tác hết hạn.
2. Không khởi tạo thêm bước mới.
3. Gửi cancellation tới task hoặc I/O nếu API hỗ trợ.
4. Đợi hoặc theo dõi completion/cancellation theo hợp đồng.
5. Đóng hoặc trả tài nguyên khi không còn thao tác sử dụng.
6. Ghi nhận trạng thái cuối cùng.

Một sleep đang chạy có thể bị interrupt hoặc cancellation tùy API. Một số API trả sớm và báo thời gian còn lại; số khác ném/đưa ra trạng thái lỗi. Không giả định mọi sleep đều có thể bị hủy theo cùng cách.

### Timeout không chứng minh công việc bên ngoài đã dừng

Caller có thể hết deadline trong khi server, thiết bị hoặc thread khác vẫn đang xử lý. Nếu thao tác có side effect, caller cần xử lý ambiguous outcome, idempotency hoặc truy vấn trạng thái trước khi thử lại.

## 11. Timer định kỳ: fixed delay và fixed rate

Một timer định kỳ có thể được lên lịch theo hai cách phổ biến.

### Fixed delay

Lần chạy tiếp theo được lên lịch sau khi lần chạy hiện tại hoàn tất và cộng thêm một khoảng delay:

~~~text
run()
wait(interval)
run()
wait(interval)
...
~~~

Nếu một lần chạy mất 200 ms và interval là 1 giây, khoảng cách giữa thời điểm bắt đầu hai lần chạy xấp xỉ 1,2 giây cộng scheduler delay.

Fixed delay phù hợp khi muốn có một khoảng nghỉ sau mỗi lần hoàn tất và không cần bám một nhịp thời gian tuyệt đối.

### Fixed rate

Các lần chạy được gắn với mốc thời gian dự kiến:

~~~text
next_deadline = start_time

while active:
    next_deadline = next_deadline + interval
    run()
    wait_until(next_deadline)
~~~

Fixed rate phù hợp khi cần giữ nhịp định kỳ theo lịch. Nhưng nếu một lần chạy lâu hơn interval, lần tiếp theo có thể đã quá hạn khi lần trước hoàn tất.

### So sánh

| Đặc điểm | Fixed delay | Fixed rate |
| --- | --- | --- |
| Mốc lần tiếp theo | Từ lúc lần trước hoàn tất | Theo lịch/mốc ban đầu |
| Thời gian xử lý dài | Làm chu kỳ giãn ra | Có thể làm lỡ deadline kế tiếp |
| Drift dài hạn | Không bám một nhịp tuyệt đối | Có thể giảm drift so với lịch dự kiến |
| Chính sách khi trễ | Thường chỉ chờ delay sau khi xong | Cần chọn skip, catch-up, overlap hoặc reschedule |
| Trường hợp phù hợp | Polling nền, tác vụ cần nghỉ sau mỗi lần chạy | Sampling, heartbeat, lịch định kỳ cần nhịp ổn định |

## 12. Khi timer định kỳ bị trễ

Giả sử interval là 1 giây nhưng một lần xử lý mất 2,5 giây. Với fixed rate, có thể có nhiều deadline đã trôi qua trước khi handler hoàn tất.

Các chính sách thường gặp:

- **Skip missed ticks:** bỏ qua các tick đã lỡ và chờ deadline kế tiếp trong tương lai.
- **Catch up:** chạy bù các tick bị lỡ; có thể tạo burst công việc.
- **Overlap:** cho phép nhiều lần chạy đồng thời; cần bảo đảm dữ liệu và side effect an toàn.
- **Serialize:** không cho lần mới chạy khi lần trước chưa xong; có thể bỏ tick hoặc xếp hàng.
- **Reschedule from completion:** sau khi xong, đặt lại lịch từ thời điểm hoàn tất.

Không có chính sách tốt cho mọi workload. Ví dụ:

- Làm mới cache có thể chỉ cần trạng thái mới nhất, nên skip tick cũ.
- Ghi nhận mỗi chu kỳ đo lường có thể cần lưu từng mẫu, nên catch-up hoặc đánh dấu thiếu mẫu theo hợp đồng.
- Thanh toán định kỳ cần idempotency và trạng thái giao dịch, không thể catch-up bằng cách gọi lặp vô điều kiện.

Phải quy định rõ nếu timer trễ: bỏ qua, chạy bù, xếp hàng hay cho phép overlap.

## 13. Drift và cách tránh cộng dồn sai số

**Drift** là độ lệch giữa thời điểm thực tế và lịch dự kiến. Nó có thể đến từ:

- Thời gian xử lý của mỗi lần chạy.
- Scheduler và timer latency.
- Dùng sleep duration lặp lại thay vì deadline cố định.
- Làm tròn đơn vị thời gian.
- Clock thay đổi hoặc dùng sai loại clock.

Ví dụ, muốn chạy mỗi giây:

~~~text
while true:
    run_task()
    sleep(1 second)
~~~

Nếu run_task mất 100 ms, chu kỳ thực tế xấp xỉ 1,1 giây cộng thêm wakeup delay. Sai số có thể cộng dồn.

Một cách giảm drift:

~~~text
next = monotonic_now()

while active:
    next = next + interval
    run_task()
    sleep_until(next)
~~~

Nếu task bị trễ, hệ thống vẫn cần chính sách xử lý missed tick. Sleep tới deadline không tự giải quyết việc công việc chạy lâu hơn interval.

## 14. Timer cancellation và race với callback

Hủy timer không phải lúc nào cũng có nghĩa callback chắc chắn chưa chạy.

Có thể xảy ra:

1. Timer hết hạn và runtime đưa callback vào queue.
2. Thread khác gọi cancel.
3. Callback đã được dequeue hoặc đang chạy.
4. Cancel trả về theo semantics của API, nhưng callback có thể vẫn thực thi hoặc đã bắt đầu.

Do đó, cần phân biệt:

- **Cancel request accepted:** hệ thống nhận yêu cầu hủy.
- **Timer removed:** timer chưa hết hạn đã được loại khỏi hàng đợi.
- **Callback suppressed:** callback được bảo đảm không bắt đầu.
- **Callback completed/cancelled:** công việc đã thực sự kết thúc.

Tên API có thể gộp các trạng thái này. Cần đọc hợp đồng để biết cancel có đợi callback đang chạy không.

### Thiết kế callback an toàn

- Callback nên kiểm tra trạng thái lifecycle hoặc cancellation token.
- Không giải phóng dữ liệu mà callback có thể còn truy cập.
- Dùng generation/version nếu timer cũ có thể chạy sau khi timer mới đã được tạo.
- Nếu cần bảo đảm callback đã dừng, dùng API join/wait hoặc cơ chế xác nhận completion.
- Tránh deadlock khi gọi cancel-and-wait từ chính callback đang cần kết thúc.

## 15. Sleep và việc sử dụng CPU

Sleep thường đưa thread sang trạng thái chờ thay vì tiếp tục chạy vòng lặp. Đây là điểm khác với busy waiting.

~~~text
Busy wait:
    while chưa_đến_giờ:
        đọc_clock()

Sleep:
    sleep(duration)
~~~

Busy wait có thể phản ứng nhanh hơn trong một số trường hợp rất ngắn, nhưng tiêu thụ CPU và có thể ngăn công việc khác tiến triển. Sleep tiết kiệm CPU hơn nhưng có độ trễ đánh thức và scheduler.

Không nên dùng sleep ngắn trong vòng lặp như một cách đồng bộ với thread khác. Hãy dùng event, condition variable, semaphore, future hoặc queue để chờ điều kiện thật sự.

### Sleep(0) hoặc duration bằng 0

Ý nghĩa của sleep với duration bằng 0 khác nhau giữa API:

- Có thể trả về ngay.
- Có thể nhường cơ hội lập lịch.
- Có thể yield với các thread cùng mức ưu tiên.
- Có thể được xử lý như một timer đã hết hạn.

Không dựa vào sleep(0) để bảo đảm thread khác đã chạy hoặc một thao tác đã hoàn tất.

## 16. Đơn vị thời gian, làm tròn và tràn số

API thời gian có thể nhận nanosecond, microsecond, millisecond, tick hoặc một kiểu duration riêng. Khi chuyển đổi, cần chú ý:

- **Rounding:** làm tròn xuống có thể khiến timeout ngắn hơn dự kiến; làm tròn lên có thể kéo dài.
- **Overflow:** nhân millisecond với số đơn vị nanosecond có thể vượt giới hạn kiểu số.
- **Negative duration:** có API coi là lỗi, trả ngay hoặc diễn giải đặc biệt.
- **Zero duration:** có semantics riêng, không nhất thiết là yield.
- **Sentinel values:** một số API dùng giá trị đặc biệt để biểu diễn infinite timeout hoặc no timeout.

Ví dụ, phép chuyển đổi:

\[
1\ \text{second} = 1000\ \text{milliseconds}
\]

\[
1\ \text{millisecond} = 1{,}000{,}000\ \text{nanoseconds}
\]

Không nên tự chuyển duration qua số nguyên mà không kiểm tra phạm vi. Dùng kiểu duration hoặc API chuẩn của nền tảng nếu có.

## 17. Timeout và lịch theo ngày giờ

Một lịch “chạy mỗi ngày lúc 02:30” khác với “chạy sau mỗi 24 giờ”.

- **Calendar schedule:** gắn với ngày/giờ địa phương hoặc UTC. Cần xử lý timezone và daylight saving time.
- **Fixed interval:** lặp sau mỗi khoảng thời gian trôi qua, thường dựa trên monotonic clock.

Khi DST chuyển giờ:

- Một giờ địa phương có thể không tồn tại.
- Một giờ địa phương có thể xuất hiện hai lần.

Scheduler theo lịch cần quy định chạy một lần, bỏ qua hay chạy hai lần trong những tình huống đó. Với công việc định kỳ cần khoảng cách thời gian chính xác, dùng interval/monotonic timer thay vì tính từ wall clock mỗi lần.

## 18. Deadline trong hệ thống nhiều tầng

Một request có thể đi qua nhiều thành phần:

~~~mermaid
flowchart LR
    C["Caller<br/>deadline D"] --> A["Service A"]
    A --> B["Service B"]
    B --> Q["Queue / worker"]
    Q --> DB["Database hoặc thiết bị"]
~~~

Mỗi tầng cần:

1. Nhận deadline hoặc timeout budget.
2. Tính thời gian còn lại bằng clock cục bộ phù hợp.
3. Tính cả thời gian queue và xử lý của chính tầng đó.
4. Truyền budget còn lại tới dependency tiếp theo.
5. Không khởi tạo công việc mới khi deadline đã hết.
6. Gửi cancellation nếu công việc đang chạy có thể dừng an toàn.

Không truyền một timeout đầy đủ mới ở mỗi hop, vì tổng thời gian có thể cộng dồn vượt giới hạn caller mong muốn.

### Deadline qua mạng

Monotonic timestamp của máy A không thể mặc định so sánh trực tiếp với monotonic timestamp của máy B. Trong hệ phân tán, giao thức có thể truyền:

- Thời điểm deadline theo clock wall/UTC cùng quy tắc xử lý clock skew.
- Duration còn lại, để máy nhận bắt đầu đo bằng monotonic clock cục bộ.

Cách truyền cần tính đến thời gian mạng và sai lệch đồng hồ. Không tự giả định các máy có wall clock đồng bộ tuyệt đối.

## 19. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng sleep để chờ thread khác | Chờ quá lâu hoặc vẫn thức dậy trước khi điều kiện đúng | Dùng condition/event/future với timed wait |
| Giả định sleep chính xác | Deadline và chu kỳ bị trễ | Đo actual wakeup latency, dùng deadline và clock phù hợp |
| Dùng wall clock cho timeout | Clock chỉnh tiến/lùi làm thời lượng sai | Dùng monotonic clock |
| Cấp lại timeout đầy đủ sau mỗi wakeup | Tổng thời gian chờ vượt giới hạn | Giữ deadline và tính remaining |
| Timer định kỳ chỉ sleep(interval) sau xử lý | Drift cộng dồn | Dùng fixed-rate deadline nếu cần nhịp ổn định |
| Không có policy missed tick | Catch-up burst hoặc bỏ lỡ công việc không kiểm soát | Chọn skip/catch-up/serialize/overlap rõ ràng |
| Hủy timer rồi giải phóng callback state ngay | Callback đã enqueue vẫn truy cập dữ liệu | Xác nhận cancellation/completion và quản lý lifetime |
| Dùng sleep(0) như synchronization | Không có bảo đảm thứ tự hoặc completion | Dùng primitive đồng bộ đúng semantics |
| Chuyển đơn vị không kiểm tra overflow | Timeout sai hoặc giá trị âm | Dùng duration type và kiểm tra phạm vi |

## 20. Đo lường và kiểm thử thời gian

Một chương trình cần kiểm tra không chỉ thời gian trung bình mà cả phân bố độ trễ.

Nên đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Requested sleep duration** | Khoảng thời gian đã yêu cầu |
| **Observed sleep duration** | Thời gian thực tế thread/task không tiếp tục |
| **Wakeup lateness** | Độ trễ sau mốc timer dự kiến |
| **Timer callback latency** | Thời gian từ expiry tới khi callback bắt đầu |
| **Deadline miss count** | Số lần công việc hoàn tất sau deadline |
| **Timeout count by stage** | Số timeout theo DNS, queue, connect, read hoặc bước khác |
| **Periodic drift** | Độ lệch giữa lịch dự kiến và thời điểm chạy thực tế |
| **Cancellation latency** | Thời gian từ cancel request tới khi công việc dừng |
| **CPU time while waiting** | CPU bị tiêu thụ trong thời gian chờ |

### Cách kiểm thử

1. Dùng monotonic clock để đo khoảng thời gian.
2. Chạy dưới tải CPU thấp và tải cao.
3. Kiểm tra khi worker bị preempt hoặc hệ thống oversubscribed.
4. Kiểm tra clock wall bị thay đổi trong môi trường thử nghiệm nếu ứng dụng dùng lịch theo ngày.
5. Kiểm tra máy suspend/resume nếu timeout có liên quan.
6. Kiểm tra timer cancellation khi callback đang pending và đang chạy.
7. Kiểm tra periodic timer khi handler lâu hơn interval.
8. Kiểm tra timeout loop có thức dậy giả hoặc bị signal nhiều lần.
9. Theo dõi p50/p95/p99 và deadline miss thay vì chỉ xem trung bình.

Test không nên yêu cầu sleep đúng tuyệt đối tới millisecond nếu nền tảng không cung cấp bảo đảm đó. Hãy kiểm tra invariant: không chạy trước thời điểm cho phép theo hợp đồng, không vượt deadline quá giới hạn đã định nghĩa và cancellation/cleanup hoạt động đúng.

## 21. Ví dụ thực tế

### Ví dụ A — Chờ retry một request

Một client cần retry sau 200 ms. Thay vì sleep 200 ms rồi cấp lại timeout đầy đủ, client giữ deadline tổng, tính remaining trước khi sleep và trước khi gửi request tiếp theo. Nếu budget không đủ cho lần thử mới, client dừng.

### Ví dụ B — Worker chờ dữ liệu

Một worker sleep 100 ms rồi kiểm tra queue lặp lại. Cách này tạo polling delay và có thể tăng latency. Dùng queue có blocking wait hoặc event notification giúp worker thức dậy khi có dữ liệu.

### Ví dụ C — Job định kỳ

Một job cần chạy mỗi 5 giây theo nhịp ổn định. Dùng fixed-rate deadline theo monotonic clock; nếu một lần chạy mất 7 giây, hệ thống phải có policy skip hoặc catch-up thay vì âm thầm chạy chồng lấn.

### Ví dụ D — Lịch gửi báo cáo hằng ngày

Báo cáo phải gửi lúc 08:00 theo giờ địa phương. Đây là calendar schedule dựa trên timezone, không phải sleep 24 giờ sau lần gửi trước. Khi máy restart hoặc timezone/DST thay đổi, scheduler cần tính lại lần chạy kế tiếp từ lịch.

### Ví dụ E — Timer bị hủy gần thời điểm hết hạn

Một request hủy timer trước deadline, nhưng callback có thể đã được đưa vào event queue. Callback cần kiểm tra cancellation/lifecycle state và không truy cập tài nguyên đã được giải phóng. Nếu cần bảo đảm callback đã dừng, caller phải đợi completion theo API.

## 22. Nguyên tắc thực hành

1. **Dùng sleep cho thời gian, wait cho điều kiện:** không thay synchronization bằng khoảng nghỉ phỏng đoán.
2. **Không kỳ vọng thức dậy chính xác:** scheduler và timer resolution có thể làm thread chạy muộn.
3. **Dùng monotonic clock cho elapsed time:** timeout và deadline nội bộ không nên phụ thuộc wall clock.
4. **Dùng wall clock cho lịch ngày giờ:** xử lý timezone và DST một cách tường minh.
5. **Giữ một deadline tổng:** tính remaining trước từng bước, wakeup và retry.
6. **Kiểm tra predicate sau wait:** xử lý spurious wakeup và cạnh tranh giữa các waiter.
7. **Chọn fixed delay hoặc fixed rate có chủ đích:** quy định cách xử lý missed tick.
8. **Hiểu semantics suspend:** chọn clock có tính hoặc không tính thời gian máy suspend theo yêu cầu.
9. **Xử lý timer cancellation race:** không giải phóng callback state trước khi chắc chắn không còn truy cập.
10. **Kiểm tra đơn vị và overflow:** dùng duration type và giới hạn hợp lệ.
11. **Kết hợp timeout với cancellation:** hết thời gian phải dẫn tới chính sách dừng và cleanup rõ ràng.
12. **Đo trên môi trường thật:** theo dõi wakeup lateness, drift, deadline miss và tail latency.

## 23. Bài tập tự kiểm tra

**Câu 1.** Sleep 100 ms có bảo đảm thread chạy lại đúng sau 100 ms không?

**Gợi ý trả lời:** Không. Khi timer hết hạn, thread chỉ trở lại runnable; scheduler có thể cấp CPU muộn hơn.

**Câu 2.** Vì sao không nên dùng sleep để chờ một thread khác hoàn tất?

**Gợi ý trả lời:** Sleep không kiểm tra điều kiện; có thể chờ lâu không cần thiết hoặc thức dậy khi công việc vẫn chưa xong. Dùng join, future hoặc event phù hợp.

**Câu 3.** Clock nào phù hợp để đo timeout 2 giây?

**Gợi ý trả lời:** Monotonic clock, vì nó phù hợp đo elapsed time và không bị wall clock chỉnh tiến/lùi.

**Câu 4.** Khi nào nên dùng wall clock?

**Gợi ý trả lời:** Khi biểu diễn ngày giờ theo lịch hoặc lập lịch như “08:00 ngày mai”, có xử lý timezone và DST.

**Câu 5.** Vì sao timed wait nên dùng deadline thay vì cấp lại timeout đầy đủ sau mỗi lần thức dậy?

**Gợi ý trả lời:** Spurious wakeup hoặc signal không làm điều kiện đúng có thể khiến tổng thời gian chờ kéo dài vô hạn nếu timeout được đặt lại.

**Câu 6.** Fixed delay và fixed rate khác nhau như thế nào?

**Gợi ý trả lời:** Fixed delay tính lần tiếp theo từ lúc lần trước hoàn tất; fixed rate bám các mốc lịch dự kiến.

**Câu 7.** Nếu timer định kỳ bị lỡ nhiều tick, hệ thống cần quyết định điều gì?

**Gợi ý trả lời:** Bỏ tick, chạy bù, xếp hàng, cho phép overlap hay đặt lại lịch từ lúc hoàn tất.

**Câu 8.** Hủy timer có luôn bảo đảm callback chưa chạy không?

**Gợi ý trả lời:** Không. Callback có thể đã được enqueue hoặc đang chạy; cần hiểu semantics cancel và quản lý lifetime.

**Câu 9.** Vì sao monotonic clock của hai máy không thể mặc định so sánh trực tiếp?

**Gợi ý trả lời:** Mỗi máy có clock domain riêng; khi truyền deadline qua mạng cần giao thức dùng wall time có xử lý clock skew hoặc duration còn lại.

## 24. Ghi nhớ

Sleep tạm ngừng một thread/task theo thời gian; timeout giới hạn một khoảng chờ hoặc thao tác; deadline là mốc cuối cùng mà công việc được phép tiếp tục hoặc hoàn tất. Timer hết hạn chỉ làm công việc có thể chạy lại, không bảo đảm scheduler cấp CPU chính xác tại thời điểm đó. Dùng **monotonic clock** cho elapsed time, timeout và deadline nội bộ; dùng **wall clock** cho lịch ngày giờ.

Với nhiều bước, giữ một deadline tổng và tính thời gian còn lại thay vì cấp lại timeout đầy đủ. Với timer định kỳ, chọn fixed delay hoặc fixed rate và quy định cách xử lý missed tick. Luôn xét cancellation, callback race, suspend semantics và cleanup. **Sleep không thay thế đồng bộ hóa; wait phải kiểm tra lại điều kiện; deadline phải được giữ xuyên suốt luồng xử lý.**
