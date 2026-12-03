# Phân biệt thời điểm hết hạn với thời điểm tác vụ được thực thi

## 1. Timer đến hạn không có nghĩa tác vụ chạy ngay

Một chương trình có thể đặt timer để thực hiện công việc sau một khoảng thời gian: gửi heartbeat, đóng kết nối nhàn rỗi, retry một thao tác, cập nhật giao diện hoặc kết thúc một request đã chờ quá lâu. Khi timer đến hạn, nhiều người dễ hình dung callback sẽ chạy ngay tại thời điểm đó. Trên thực tế, thời điểm hết hạn và thời điểm tác vụ thực sự bắt đầu là hai mốc khác nhau.

Timer thường làm cho một công việc trở thành **đủ điều kiện để được xử lý**. Hệ điều hành hoặc runtime ghi nhận timer đã đến hạn, phát tín hiệu hoặc đưa một sự kiện vào hàng đợi. Sau đó event loop, scheduler hoặc worker phải nhận và dispatch công việc. Nếu luồng đang bận, CPU đang chịu tải hoặc hàng đợi có nhiều việc, callback có thể bắt đầu muộn hơn.

Do đó, cần phân biệt ít nhất bốn mốc:

1. **Thời điểm đặt timer:** chương trình yêu cầu hệ thống theo dõi một khoảng thời gian hoặc deadline.
2. **Thời điểm đến hạn/hết hạn:** thời điểm điều kiện thời gian trở thành đúng.
3. **Thời điểm tác vụ bắt đầu:** callback hoặc worker thực sự bắt đầu chạy.
4. **Thời điểm tác vụ hoàn tất:** công việc kết thúc và công bố kết quả.

Khoảng cách giữa mốc 2 và mốc 3 là độ trễ dispatch hoặc scheduling latency. Khoảng cách giữa mốc 3 và mốc 4 là thời gian thực thi. Một timer có thể được hệ thống ghi nhận đúng hạn nhưng callback vẫn chạy muộn vì runtime chưa có cơ hội thực thi nó.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này giải thích clock, timer, deadline và lịch thực thi ở mức hệ điều hành/runtime, áp dụng cho dịch vụ, ứng dụng desktop, chương trình nền và các phần mềm có công việc định thời.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thời điểm đặt timer, thời điểm đến hạn, thời điểm bắt đầu và thời điểm hoàn tất.
2. Giải thích vì sao callback có thể chạy muộn dù timer đã hết hạn.
3. Phân biệt wall clock, monotonic clock, clock độ phân giải cao và CPU time.
4. Chọn loại clock phù hợp cho timestamp, timeout và deadline.
5. Phân biệt timer một lần, timer định kỳ, fixed-delay và fixed-rate.
6. Xử lý timer bị trễ, bị gộp, bị bỏ lỡ hoặc bị hủy đồng thời với callback.
7. Đo scheduling latency, timer lateness và thời gian thực thi.
8. Kiểm thử logic thời gian mà không phụ thuộc hoàn toàn vào chờ thực tế.

## 2. Các mốc thời gian cần phân biệt

Một timer thường có nhiều mốc liên quan:

| Mốc | Ý nghĩa |
| --- | --- |
| **Created/armed** | Timer được tạo hoặc đăng ký thành công |
| **Due time** | Thời điểm dự kiến điều kiện timer trở thành đúng |
| **Expiration** | Hệ thống ghi nhận timer đã đến hạn |
| **Notification** | Hệ thống phát thông báo hoặc đưa timer event vào hàng đợi |
| **Dispatch** | Runtime chọn callback/tác vụ để xử lý |
| **Execution start** | Lệnh đầu tiên của tác vụ thực sự được chạy |
| **Completion** | Tác vụ hoàn tất hoặc công bố kết quả |

Các API có thể gộp một số bước hoặc dùng tên khác nhau. Điểm quan trọng là **due time không đồng nghĩa execution start**.

### 2.1. Timeline minh họa

~~~text
Đặt timer       Đến hạn       Notification      Bắt đầu chạy       Hoàn tất
   |               |                |                 |                |
   v               v                v                 v                v
---+---------------+----------------+-----------------+----------------+
   t0              t1               t2                t3               t4

   <--- thời gian chờ --->          <--- dispatch ---> <--- thực thi --->
~~~

Ví dụ, chương trình đặt timer 2 giây tại t0. Tại t1, sau 2 giây, timer đến hạn. Runtime đưa callback vào hàng đợi tại t2. Nhưng event loop đang xử lý một callback dài nên tới t3 mới bắt đầu callback timer. Callback hoàn tất tại t4.

Nếu chỉ đo từ lúc đặt timer tới lúc callback bắt đầu, kết quả có thể lớn hơn 2 giây. Điều đó không tự chứng minh bộ đếm thời gian sai; độ trễ có thể nằm ở giai đoạn dispatch.

### 2.2. Timer lateness

**Timer lateness** là độ trễ của thời điểm xử lý so với due time. Tùy cách đo, có thể định nghĩa:

\[
L = t_{start} - t_{due}
\]

Nếu L dương, tác vụ bắt đầu muộn. Một số hệ thống còn đo riêng thời điểm notification hoặc dispatch để xác định phần trễ phát sinh ở timer service hay ở event loop.

### 2.3. Execution duration

Thời gian thực thi của tác vụ:

\[
D = t_{finish} - t_{start}
\]

Lateness và execution duration phản ánh hai vấn đề khác nhau. Lateness cao thường liên quan scheduler, event loop hoặc hàng đợi; execution duration cao liên quan công việc bên trong callback hoặc worker.

## 3. Clock là nền tảng của timer

Timer cần một clock để xác định thời gian đã trôi qua hoặc một thời điểm mục tiêu. Không phải mọi clock đều có cùng ngữ nghĩa.

Các loại thường gặp:

- **Wall clock (đồng hồ lịch):** biểu diễn ngày giờ theo lịch, ví dụ thời điểm hiện tại là một ngày và giờ cụ thể.
- **Monotonic clock (đồng hồ đơn điệu):** cung cấp giá trị không đi lùi trong quá trình đo thời gian; phù hợp để đo khoảng thời gian và deadline.
- **High-resolution clock/counter:** cung cấp độ phân giải hoặc độ chính xác đo cao hơn cho khoảng thời gian ngắn; cần xem nó có monotonic và có ngữ nghĩa nào.
- **CPU time:** đo thời gian CPU thực sự được tiêu thụ bởi tiến trình hoặc luồng, không phải thời gian tường mà người dùng đã chờ.

### 3.1. Wall clock

Wall clock dùng để ghi timestamp có ý nghĩa lịch, hiển thị ngày giờ và đối chiếu với lịch bên ngoài. Đồng hồ này có thể được điều chỉnh bởi người quản trị, dịch vụ đồng bộ thời gian hoặc hệ thống ảo hóa.

Nếu wall clock nhảy tiến hoặc lùi, phép tính khoảng thời gian dựa trên hai lần đọc có thể sai lệch. Ví dụ, một thao tác kéo dài 5 giây nhưng đồng hồ lịch bị chỉnh lùi 10 giây có thể tạo ra hiệu số âm nếu chỉ lấy timestamp sau trừ timestamp trước.

### 3.2. Monotonic clock

Monotonic clock được thiết kế để đo thời gian trôi qua. Giá trị của nó không lùi theo cách thông thường, nên phù hợp cho:

- Timeout của thao tác.
- Deadline của request.
- Thời gian chờ khóa hoặc tài nguyên.
- Đo latency và duration.
- Lịch timer tương đối.

Monotonic không có nghĩa là clock tuyệt đối chính xác hoặc không bao giờ được hiệu chỉnh tần số. Ngữ nghĩa chi tiết và cách xử lý khi máy suspend phụ thuộc nền tảng.

### 3.3. High-resolution clock

Độ phân giải cao cho phép quan sát những khoảng thời gian ngắn hơn. Tuy nhiên, độ phân giải của đồng hồ không bảo đảm scheduler sẽ chạy callback với độ chính xác tương ứng. Một bộ đếm có thể đo tới microsecond hoặc nanosecond trong khi tác vụ vẫn bị trễ nhiều millisecond do lập lịch.

### 3.4. CPU time

CPU time tăng khi tiến trình hoặc luồng thực sự được CPU thực thi. Nếu một luồng chờ I/O hoặc ngủ vì timer, wall duration vẫn tăng nhưng CPU time gần như không tăng.

Ví dụ:

| Đại lượng | Kết quả minh họa |
| --- | ---: |
| Wall duration | 2.5 giây |
| CPU time | 0.08 giây |
| Thời gian chờ I/O và timer | Phần lớn thời gian còn lại |

Đo CPU time giúp phân biệt công việc tính toán nặng với công việc chủ yếu chờ tài nguyên.

## 4. Chọn clock phù hợp với mục đích

Một lỗi thiết kế phổ biến là dùng một loại clock cho mọi mục đích. Nên chọn theo ý nghĩa của dữ liệu:

| Nhu cầu | Clock phù hợp thường gặp |
| --- | --- |
| Hiển thị ngày giờ cho người dùng | Wall clock |
| Ghi timestamp lịch sử | Wall clock, kèm thông tin nguồn/thời điểm nếu cần |
| Đo thời gian xử lý | Monotonic hoặc performance counter có ngữ nghĩa phù hợp |
| Tạo timeout sau N giây | Monotonic |
| Tính deadline trong một tiến trình | Monotonic |
| Đo lượng CPU đã tiêu thụ | Process/thread CPU time |
| Đối chiếu sự kiện giữa nhiều máy | Wall timestamp kết hợp đồng bộ thời gian và quan hệ nhân quả |

### 4.1. Không dùng wall clock để đo timeout thông thường

Giả sử chương trình lưu thời điểm bắt đầu bằng wall clock rồi liên tục kiểm tra:

~~~text
if wallClockNow() - startedAt >= timeout:
    expireRequest()
~~~

Nếu đồng hồ lịch bị điều chỉnh, request có thể timeout sớm hoặc muộn ngoài ý muốn. Với timeout đo khoảng thời gian, nên dùng monotonic clock:

~~~text
deadline = monotonicNow() + timeout

if monotonicNow() >= deadline:
    expireRequest()
~~~

### 4.2. Chuyển đổi giữa clock domain

Timestamp wall clock và monotonic clock thuộc hai miền khác nhau. Không nên so sánh trực tiếp giá trị của chúng hoặc trừ một giá trị cho giá trị kia nếu không có phép ánh xạ được xác định.

Nếu cần hiển thị deadline monotonic thành ngày giờ, có thể lấy một cặp mẫu gần nhau gồm wall time và monotonic time rồi tính tương đối. Nhưng phép ánh xạ có thể mất hiệu lực nếu wall clock được điều chỉnh.

### 4.3. Clock resolution và clock accuracy

- **Resolution:** bước nhỏ nhất hoặc độ mịn mà API có thể biểu diễn/quan sát.
- **Accuracy:** mức gần đúng với thời gian thực hoặc mốc chuẩn.
- **Precision:** mức ổn định/lặp lại của phép đo.
- **Latency:** thời gian từ khi điều kiện xảy ra tới khi ứng dụng quan sát hoặc xử lý.

Một clock có resolution cao không đồng nghĩa accuracy cao, và cả hai không bảo đảm latency thấp.

## 5. Timer tương đối và timer tuyệt đối

Timer có thể được đặt theo hai cách:

- **Relative timer:** yêu cầu thực hiện sau một khoảng thời gian tính từ hiện tại.
- **Absolute timer:** yêu cầu thực hiện khi clock đạt một thời điểm cụ thể.

Ví dụ relative timer:

~~~text
scheduleAfter(5 seconds, callback)
~~~

Ví dụ absolute timer:

~~~text
scheduleAt(monotonicDeadline, callback)
~~~

### 5.1. Relative timer

Relative timer phù hợp với “chờ thêm 5 giây”, “retry sau 500 ms” hoặc “timeout sau 30 giây”. Runtime thường chuyển khoảng thời gian thành due time theo clock được API sử dụng.

Nếu mỗi lần retry lại bắt đầu một timeout mới, tổng thời gian có thể vượt deadline tổng của request. Vì vậy, cần phân biệt timeout từng lần thử với deadline toàn bộ thao tác.

### 5.2. Absolute timer

Absolute timer phù hợp khi cần nhắm tới một mốc cụ thể, ví dụ chạy tác vụ tại một thời điểm lịch hoặc thức dậy khi monotonic clock đạt deadline đã tính trước.

Nếu absolute timer dùng wall clock, điều chỉnh đồng hồ có thể ảnh hưởng thời điểm đến hạn theo quy tắc của API. Nếu cần deadline không bị ảnh hưởng bởi chỉnh giờ lịch, dùng clock đơn điệu nếu nền tảng hỗ trợ.

### 5.3. Tính lại remaining time

Khi một thao tác phải chờ nhiều giai đoạn, không nên cấp lại toàn bộ timeout ở mỗi giai đoạn. Hãy tính thời gian còn lại từ deadline:

~~~text
remaining = deadline - monotonicNow()

if remaining <= 0:
    timeout()
else:
    waitForNextStep(remaining)
~~~

Điều này giữ tổng thời gian trong ngân sách đã định.

## 6. Timer đến hạn và scheduler dispatch

Khi clock đạt due time, timer service có thể đánh dấu timer hết hạn hoặc đưa một notification vào hàng đợi. Để callback chạy, cần có một luồng được đánh thức hoặc một worker được cấp CPU.

Các yếu tố có thể làm callback bắt đầu muộn:

- Event loop đang chạy callback khác.
- Thread pool không còn worker rảnh.
- Hàng đợi callback hoặc completion quá dài.
- Scheduler chưa cấp CPU cho luồng đang runnable.
- Luồng bị chặn bởi khóa hoặc tài nguyên.
- Máy đang chịu tải CPU hoặc I/O cao.
- Hệ thống coalesce timer để giảm số lần thức dậy.
- Tiến trình bị suspend hoặc không được cấp thời gian CPU.

### 6.1. Timer service và scheduler có trách nhiệm khác nhau

Timer service xác định timer đã đến hạn và làm cho công việc sẵn sàng. Scheduler quyết định luồng nào được chạy. Runtime/event loop quyết định callback nào được dispatch trong luồng đó.

Vì vậy, timer lateness có thể xuất phát từ nhiều tầng. Muốn chẩn đoán cần đo thời điểm due, notification, enqueue, dispatch và start nếu nền tảng cho phép.

### 6.2. Luồng runnable vẫn có thể chưa chạy

Khi callback đã được đưa vào hàng đợi và luồng trở thành runnable, nó vẫn cần được scheduler cấp CPU. Trên hệ thống tải cao, có thể có khoảng chờ giữa trạng thái runnable và thời điểm thực thi.

### 6.3. Callback dài làm trễ timer khác

Trong event loop đơn luồng, callback đang chạy thường giữ loop cho tới khi trả quyền điều khiển. Một callback dài có thể khiến nhiều timer khác đã đến hạn nhưng chưa được dispatch.

Giải pháp thường là giữ callback ngắn, chia nhỏ công việc hoặc offload phần blocking/CPU-bound sang worker phù hợp.

## 7. Timer resolution không bảo đảm thời điểm thực thi

Timer resolution mô tả mức độ mịn của việc đặt hoặc quan sát thời gian. Nó không phải cam kết callback sẽ chạy đúng tại mỗi mốc đó.

Ví dụ, một API cho phép đặt timer với độ phân giải 1 ms. Điều đó không bảo đảm callback bắt đầu trong vòng 1 ms kể từ due time. Scheduler, hàng đợi, tải hệ thống và chính sách timer có thể tạo độ trễ lớn hơn.

### 7.1. Tick-based và tickless timing

Một số hệ thống truyền thống dựa vào nhịp timer định kỳ; các hệ thống hiện đại có thể dùng cơ chế tickless hoặc lập trình bộ định thời phần cứng cho mốc tiếp theo. Cách triển khai ảnh hưởng độ phân giải và chi phí thức dậy, nhưng ứng dụng vẫn cần tính đến scheduling latency.

### 7.2. Timer coalescing và timer slack

Để tiết kiệm điện và giảm số lần CPU thức dậy, hệ điều hành có thể gom các timer gần nhau vào một lần đánh thức, trong phạm vi chính sách và độ trễ cho phép. Một số API cho phép chỉ định tolerance hoặc slack.

Coalescing có thể làm notification đến muộn hơn due time trong phạm vi được phép. Đây là đánh đổi giữa độ chính xác thời gian và hiệu quả năng lượng.

### 7.3. Không yêu cầu độ chính xác cao nếu nghiệp vụ không cần

Nếu tác vụ chỉ cần chạy khoảng mỗi phút, yêu cầu timer chính xác tới microsecond có thể tăng chi phí mà không tạo giá trị. Chọn độ chính xác theo hợp đồng thực tế.

## 8. Timer một lần (One-shot timer)

One-shot timer đến hạn một lần rồi kết thúc hoặc chuyển về trạng thái không hoạt động theo API.

Ví dụ:

- Timeout cho một request.
- Đóng kết nối sau thời gian idle.
- Đánh thức tiến trình để flush batch.
- Hiển thị nhắc nhở sau một khoảng thời gian.

### 8.1. Vòng đời

~~~text
CREATED -> ARMED -> EXPIRED -> NOTIFIED -> HANDLED
                 \-> CANCELLED
~~~

Đây là state machine khái niệm. Một timer đã hết hạn có thể đã đưa callback vào queue; hủy sau thời điểm đó không nhất thiết loại bỏ callback đã được dispatch hoặc đã sẵn sàng.

### 8.2. Hủy timer

Hủy timer trước due time thường ngăn notification tương lai theo hợp đồng API. Nhưng nếu timer đã hết hạn hoặc callback đã nằm trong queue, ứng dụng cần kiểm tra trạng thái khi callback chạy.

### 8.3. Generation token

Nếu một đối tượng request tái sử dụng cùng slot cho nhiều timer, callback cũ có thể đến sau và tác động nhầm request mới. Gắn generation hoặc timer ID duy nhất giúp callback xác nhận nó vẫn thuộc lần đăng ký hiện tại.

## 9. Timer định kỳ (Periodic timer)

Periodic timer tạo các lần hết hạn lặp lại theo một chu kỳ. Ví dụ:

- Gửi heartbeat.
- Thu thập metric.
- Làm mới cache.
- Kiểm tra health.
- Thực hiện công việc bảo trì.

Điều quan trọng là xác định chu kỳ được tính từ mốc nào và xử lý ra sao khi một lần chạy bị trễ.

### 9.1. Fixed-delay

Với fixed-delay, lần kế tiếp được lên lịch sau khi lần hiện tại hoàn tất:

\[
t_{next} = t_{finish} + P
\]

Trong đó P là khoảng nghỉ sau mỗi lần thực thi. Nếu công việc mất thời gian khác nhau, thời điểm các lần chạy sẽ dịch chuyển theo thời gian thực tế.

### 9.2. Fixed-rate

Với fixed-rate, các due time được neo vào một lịch định kỳ:

\[
t_n = t_0 + nP
\]

Trong đó t0 là mốc bắt đầu và P là chu kỳ. Việc một callback chạy muộn không tự động đẩy toàn bộ lịch tương lai đi theo; hệ thống phải có chính sách xử lý các kỳ đã bỏ lỡ.

### 9.3. So sánh

| Đặc điểm | Fixed-delay | Fixed-rate |
| --- | --- | --- |
| Mốc tính lần kế tiếp | Sau khi lần trước hoàn tất | Theo lịch neo vào mốc ban đầu |
| Ảnh hưởng của thời gian thực thi | Làm dịch lịch tiếp theo | Không nhất thiết dịch due time tương lai |
| Nguy cơ | Drift so với lịch tuyệt đối | Bắt kịp nhiều kỳ hoặc tích lũy công việc |
| Phù hợp | Công việc cần khoảng nghỉ sau mỗi lần chạy | Công việc cần nhịp lịch ổn định |

Không có cách nào luôn tốt hơn. Chọn theo việc cần giữ khoảng cách giữa hai lần bắt đầu, khoảng nghỉ sau khi hoàn tất hay lịch theo mốc cố định.

## 10. Drift và thời gian thực thi dài hơn chu kỳ

**Drift** là độ lệch tích lũy giữa lịch mong muốn và thời điểm thực tế. Với fixed-delay, nếu mỗi lần callback chạy lâu hoặc dispatch trễ, các lần sau có thể ngày càng xa lịch gốc.

Với fixed-rate, nếu thời gian thực thi dài hơn chu kỳ, hệ thống phải quyết định điều gì xảy ra với những kỳ đã đến hạn trong lúc callback trước còn chạy.

### 10.1. Các chính sách khi bỏ lỡ kỳ

- **Queue all:** xếp hàng từng kỳ đã bỏ lỡ; có thể tạo backlog lớn.
- **Coalesce:** gộp nhiều kỳ thành một lần xử lý.
- **Skip missed ticks:** bỏ qua kỳ đã lỡ và đợi kỳ tương lai.
- **Catch up:** chạy bù một số kỳ để tiến gần lịch, thường cần giới hạn.
- **Allow overlap:** cho phép nhiều lần chạy đồng thời nếu công việc an toàn.

### 10.2. Không để catch-up tạo vòng lặp quá tải

Nếu callback mất 10 giây nhưng chu kỳ là 1 giây, có thể tích lũy 10 kỳ hoặc hơn. Chạy bù vô hạn có thể khiến hệ thống càng chậm hơn. Cần giới hạn số lần catch-up, coalesce hoặc skip theo ý nghĩa nghiệp vụ.

### 10.3. Tránh overlap ngoài ý muốn

Nếu một lần chạy chưa hoàn tất mà timer tạo lần mới, hai tác vụ có thể cùng sửa một tài nguyên hoặc cùng gửi heartbeat. Nếu công việc không reentrant hoặc không idempotent, cần khóa, cờ đang chạy hoặc chính sách skip/coalesce.

## 11. Timeout và deadline

Timeout thường là khoảng thời gian tối đa mà một thao tác chờ một điều kiện. Deadline là mốc cuối cùng mà một công việc hoặc request cần hoàn tất.

### 11.1. Timeout của từng bước

Một request có thể gồm nhiều thao tác: lấy connection, truy vấn, gọi dịch vụ phụ thuộc và ghi kết quả. Nếu mỗi bước được cấp timeout riêng, tổng thời gian có thể vượt giới hạn mong muốn.

### 11.2. Deadline toàn request

Tính deadline một lần từ monotonic clock rồi truyền qua các tầng:

~~~text
deadline = monotonicNow() + totalBudget

callA(deadline)
callB(deadline)
callC(deadline)
~~~

Mỗi tầng tính remaining time trước khi chờ hoặc gọi phụ thuộc. Điều này ngăn một bước tiếp tục tiêu thụ thời gian sau khi ngân sách tổng đã hết.

### 11.3. Timeout là một sự kiện cạnh tranh

Một thao tác có thể hoàn tất gần như cùng lúc timer timeout hết hạn. Runtime có thể nhận cả completion và timeout notification. Ứng dụng cần state machine để chỉ một kết quả cuối cùng được chấp nhận:

~~~text
PENDING -> COMPLETED
PENDING -> TIMED_OUT
PENDING -> CANCELLED
PENDING -> FAILED
~~~

Sự kiện đến sau phải được nhận diện là stale hoặc duplicate. Không được trả kết quả hai lần hoặc giải phóng buffer khi thao tác vẫn còn dùng.

### 11.4. Timeout không chứng minh thao tác chưa xảy ra

Client timeout có thể xảy ra sau khi server đã commit hoặc thiết bị đã thực hiện tác vụ. Nếu kết quả không rõ, cần operation ID, idempotency key hoặc API truy vấn trạng thái thay vì retry mù quáng.

## 12. Sleep khác với timer callback

Sleep thường làm luồng hiện tại tạm ngừng thực thi ít nhất một khoảng thời gian theo hợp đồng API. Khi hết khoảng chờ, luồng trở nên đủ điều kiện chạy lại; nó vẫn phải chờ scheduler cấp CPU.

Timer callback có thể được dispatch trên event loop hoặc worker khác. Vì vậy:

- Sleep giữ luồng gọi ở trạng thái chờ.
- Timer callback cho phép luồng điều phối tiếp tục làm việc khác.
- Cả hai đều có thể bắt đầu trễ so với khoảng thời gian yêu cầu.
- Sleep không tự tạo một sự kiện nghiệp vụ hoặc giữ payload.

### 12.1. Sleep không phải đồng bộ

Dùng sleep để đoán rằng một luồng khác đã hoàn tất là không an toàn. Tải hệ thống, scheduler và thời gian xử lý có thể thay đổi. Nếu cần đợi điều kiện, hãy dùng event, condition variable, future, semaphore hoặc primitive đồng bộ phù hợp.

### 12.2. Sleep thường là thời gian chờ tối thiểu

Một yêu cầu sleep 10 ms thường không bảo đảm luồng chạy lại đúng sau 10 ms. Nó có thể trở lại runnable sau khoảng đó rồi được scheduler chạy muộn hơn.

### 12.3. Không busy-wait cho timer thông thường

Vòng lặp liên tục đọc clock để chờ deadline có thể tiêu thụ CPU và làm tăng tải. Busy-wait chỉ phù hợp trong một số trường hợp rất đặc biệt có yêu cầu latency cực thấp và đã đo/kiểm soát được chi phí; đa số ứng dụng nên dùng timer hoặc wait primitive.

## 13. Timer trong event loop

Event loop thường quản lý timer cùng với I/O, completion và callback nội bộ. Mỗi timer có due time; loop có thể chờ poller tới deadline gần nhất hoặc được đánh thức khi timer đến hạn.

Một vòng lặp khái niệm:

~~~text
while running:
    runReadyCallbacksWithinBudget()
    processCompletionsWithinBudget()
    processDueTimers()

    nextDue = earliestTimerDeadline()
    timeout = remainingUntil(nextDue)
    poller.wait(timeout)
~~~

### 13.1. Hàng đợi timer

Runtime có thể dùng min-heap, timer wheel, cấu trúc phân tầng hoặc cơ chế của hệ điều hành để quản lý nhiều timer. Cấu trúc dữ liệu ảnh hưởng chi phí đăng ký, hủy và tìm timer gần đến hạn.

Ứng dụng thường không cần biết cấu trúc nội bộ, nhưng cần hiểu các giới hạn: độ phân giải, độ trễ dispatch, số lượng timer và chính sách coalescing.

### 13.2. Timer không nên chặn event loop

Khi timer đến hạn, callback cần ngắn. Nếu callback thực hiện I/O blocking hoặc tính toán dài, loop không xử lý được timer và I/O khác. Có thể chia nhỏ công việc hoặc offload sang pool.

### 13.3. Hàng đợi callback có thể tạo độ trễ

Ngay cả khi poller đánh thức loop đúng hạn, callback timer có thể nằm sau nhiều callback khác. Chính sách fairness và ngân sách mỗi vòng giúp tránh một nguồn công việc làm timer bị đói.

### 13.4. Timer callback có thể cần kiểm tra trạng thái

Một request có thể hoàn tất trước khi callback timeout được dispatch. Khi callback chạy, nó phải kiểm tra request vẫn PENDING hay đã COMPLETED; không được chỉ dựa vào việc timer từng hết hạn.

## 14. Timer coalescing và missed ticks

Timer coalescing là việc hệ thống gom nhiều timer gần nhau để giảm số lần đánh thức CPU. Missed tick là một kỳ định kỳ đã đến hạn nhưng ứng dụng chưa xử lý trước khi kỳ tiếp theo tới.

### 14.1. Coalescing có thể phù hợp

Với công việc thống kê hoặc refresh không cần chạy chính xác từng kỳ, gộp nhiều lần có thể tiết kiệm năng lượng và giảm backlog. Ví dụ, nếu cache cần refresh “ít nhất mỗi phút”, một lần refresh sau khi hệ thống vừa bận có thể đủ.

### 14.2. Coalescing không phù hợp với bộ đếm cần đủ từng sự kiện

Nếu mỗi kỳ đại diện cho một khoản thanh toán, một bước mô phỏng hoặc một mẫu dữ liệu bắt buộc, gộp các kỳ có thể làm mất ý nghĩa. Khi đó cần lưu số kỳ, sequence hoặc lịch sử sự kiện riêng.

### 14.3. Phân biệt timer tick với công việc nghiệp vụ

Một timer tick chỉ báo tới thời điểm kiểm tra hoặc chạy. Nó không nhất thiết tương đương một đơn vị công việc đã được ghi nhận bền vững. Nếu cần xử lý không mất kỳ, hãy lưu lịch và trạng thái công việc bên ngoài cơ chế timer.

## 15. Suspend, resume và thời gian máy không hoạt động

Khi máy tính hoặc thiết bị suspend, tiến trình có thể không được chạy. Sau resume, timer đã đến hạn có thể được xử lý muộn hoặc theo ngữ nghĩa clock cụ thể.

### 15.1. Clock có thể xử lý suspend khác nhau

Một số monotonic clock đo thời gian khi hệ thống đang hoạt động nhưng không tính khoảng suspend; một số clock khác có thể tính cả thời gian máy ngủ. Trên Linux, ví dụ, CLOCK_MONOTONIC và CLOCK_BOOTTIME có khác biệt về khoảng suspend. Các hệ điều hành khác có API và ngữ nghĩa riêng.

### 15.2. Chọn theo ý nghĩa nghiệp vụ

- Nếu cần “sau 30 giây CPU/hệ thống hoạt động”, cần clock loại trừ suspend nếu nền tảng hỗ trợ.
- Nếu cần “không muộn hơn 30 giây theo thời gian trôi qua kể cả khi máy ngủ”, cần clock/timer tính cả suspend.
- Nếu cần chạy theo lịch ngày giờ, dùng lịch wall clock và xử lý việc chỉnh đồng hồ.

### 15.3. Resume có thể tạo nhiều công việc quá hạn

Sau khi resume, nhiều timer có thể đã đến hạn. Runtime hoặc ứng dụng cần chính sách catch-up, skip, coalesce hoặc chạy một lần để cập nhật trạng thái. Không nên mặc định chạy dồn mọi callback mà không giới hạn.

## 16. Clock adjustment và đồng bộ thời gian

Wall clock có thể được điều chỉnh để đồng bộ với nguồn thời gian bên ngoài. Điều chỉnh có thể là:

- **Step:** nhảy trực tiếp tới một giá trị mới.
- **Slew:** điều chỉnh tốc độ clock trong một khoảng thời gian để giảm sai lệch dần.

### 16.1. Step có thể làm phép đo wall duration sai

Nếu đồng hồ nhảy lùi, hiệu số timestamp có thể âm; nếu nhảy tiến, duration có thể lớn hơn thực tế. Dùng monotonic clock cho phép đo duration trong một tiến trình.

### 16.2. Slew cũng có thể thay đổi tốc độ clock

Một clock có thể không nhảy lùi nhưng tốc độ tiến có thể được điều chỉnh nhẹ. Với deadline thông thường, monotonic clock vẫn là lựa chọn phù hợp hơn wall clock; với đo lường rất chính xác, cần hiểu đặc tính clock của nền tảng.

### 16.3. Lịch wall-clock cần chính sách khi giờ thay đổi

Một tác vụ chạy lúc 02:30 hằng ngày có thể gặp giờ không tồn tại hoặc lặp lại khi chuyển đổi múi giờ/giờ mùa hè ở những vùng áp dụng DST. Cần quy định chạy một lần, bỏ qua, hoặc chọn lần xuất hiện nào theo lịch nghiệp vụ.

## 17. Timer và thời gian trong hệ thống phân tán

Monotonic clock chỉ có ý nghĩa trong clock domain của máy hoặc tiến trình tương ứng. Không thể lấy một giá trị monotonic từ máy A rồi so trực tiếp với monotonic clock của máy B.

### 17.1. Wall clock giữa các máy có thể lệch

Đồng hồ các máy được đồng bộ nhưng vẫn có sai số. Một timestamp lớn hơn chưa chắc chứng minh sự kiện đó xảy ra sau theo quan hệ nhân quả.

### 17.2. Dùng deadline qua mạng

Khi gửi deadline qua dịch vụ khác, cần chọn cách biểu diễn:

- Gửi thời gian còn lại và giảm theo thời gian đã tiêu thụ ở mỗi hop.
- Gửi deadline wall-clock kèm giả định sai số đồng hồ.
- Dùng timeout riêng từng hop nhưng có ngân sách tổng.

Một hệ thống cần deadline nghiêm ngặt phải tính cả độ trễ mạng, sai lệch clock và thời gian xử lý. Không nên giả định các máy chia sẻ một monotonic clock toàn cục.

### 17.3. Logical clock và causality

Logical clock hoặc sequence number giúp biểu diễn thứ tự nhân quả giữa sự kiện mà không phụ thuộc hoàn toàn vào đồng hồ tường. Chúng không đo thời gian thực, nhưng hữu ích khi phân tích thứ tự message và sự kiện phân tán.

### 17.4. Timeout mạng không phải bằng chứng server đã dừng

Client hết timeout chỉ biết rằng nó chưa nhận kết quả đúng hạn. Server có thể vẫn đang xử lý hoặc đã commit. Cần cancellation protocol, operation ID, idempotency và truy vấn trạng thái để xử lý kết quả không rõ.

## 18. Deadline propagation qua nhiều tầng

Một request thường đi qua nhiều thành phần. Nếu mỗi thành phần đặt timer độc lập mà không chia sẻ ngân sách, tổng thời gian có thể vượt mục tiêu.

Ví dụ:

~~~text
Request budget: 5 seconds
    |
    +-- acquire connection: 1 second
    |
    +-- query database: 3 seconds
    |
    +-- call dependency: remaining budget
    |
    +-- serialize and respond: remaining budget
~~~

### 18.1. Truyền deadline thay vì cấp lại timeout

Mỗi tầng nhận deadline hoặc remaining budget, tính lại trước khi chờ. Điều này tránh việc mỗi tầng tự dùng toàn bộ timeout và làm tổng latency vượt ngân sách.

### 18.2. Dành thời gian cho cleanup và phản hồi

Nếu deadline là thời điểm người dùng cần nhận kết quả, hệ thống nên dành một phần ngân sách cho serialize, ghi log cần thiết và gửi phản hồi. Nếu mọi thời gian được dùng hết ở phụ thuộc cuối, request có thể hoàn tất nội bộ nhưng không kịp trả kết quả.

### 18.3. Deadline của request và deadline của công việc nền

Khi client timeout, công việc nền có thể tiếp tục nếu nghiệp vụ cho phép. Khi đó cần chuyển sang mô hình job có ID và trạng thái riêng thay vì giữ ngầm request đồng bộ đã hết hạn.

## 19. Cancellation và race giữa timer với completion

Một timeout thường được triển khai bằng timer callback. Nhưng thao tác chính có thể hoàn tất cùng lúc với timer.

Ví dụ:

1. Request đang ở trạng thái PENDING.
2. I/O completion được đưa vào queue.
3. Timer timeout cũng hết hạn và được đưa vào queue.
4. Event loop dispatch một trong hai trước.
5. Sự kiện còn lại được dispatch sau đó.

### 19.1. State machine

~~~text
             +--> COMPLETED
PENDING -----+--> TIMED_OUT
             +--> CANCELLED
             +--> FAILED
~~~

Chỉ một chuyển trạng thái cuối từ PENDING được chấp nhận. Có thể dùng compare-and-swap, khóa hoặc ownership đơn luồng của event loop để bảo đảm.

### 19.2. Hủy timer sau khi hoàn tất

Khi request hoàn tất, hãy hủy timer nếu có thể để tránh callback không cần thiết. Tuy nhiên, callback có thể đã được queue. Callback phải kiểm tra trạng thái request trước khi hành động.

### 19.3. Completion sau timeout

Nếu timeout đã thắng, completion muộn không được làm request chuyển lại sang COMPLETED. Nhưng completion vẫn có thể mang tài nguyên cần giải phóng hoặc kết quả cần lưu cho job nền. Xử lý phải theo hợp đồng ownership.

### 19.4. Timer ID và generation

Timer ID/generation giúp phân biệt callback của lần đăng ký cũ với timer mới được đặt trên cùng đối tượng. Điều này đặc biệt quan trọng khi request object hoặc slot được tái sử dụng.

## 20. Đo và chẩn đoán độ trễ timer

Để biết vì sao callback chạy muộn, cần đo nhiều mốc bằng cùng clock domain phù hợp:

| Chỉ số | Cách hiểu |
| --- | --- |
| **Due time** | Mốc timer dự kiến đến hạn |
| **Expiration latency** | Độ trễ từ due time tới lúc timer service ghi nhận hết hạn |
| **Notification latency** | Độ trễ tới lúc thông báo được phát hoặc enqueue |
| **Queue delay** | Thời gian sự kiện nằm trong hàng đợi |
| **Scheduling latency** | Thời gian từ lúc luồng/tác vụ runnable tới lúc thực sự chạy |
| **Timer lateness** | Thời gian từ due time tới execution start |
| **Callback duration** | Thời gian callback thực thi |
| **Completion delay** | Thời gian từ khi callback kết thúc tới khi kết quả được dispatch/quan sát ở tầng tiếp |

### 20.1. Dùng percentile, không chỉ trung bình

Timer có thể chạy đúng phần lớn thời gian nhưng đôi lúc trễ rất lâu. Nên quan sát p50, p95, p99 và maximum lateness cùng với số lượng mẫu. Trung bình thấp có thể che các lần trễ gây timeout hoặc bỏ lỡ deadline.

### 20.2. Correlation ID

Gắn timer ID, request ID, task ID và generation giúp liên kết due event với callback thực tế. Không chỉ log “timer fired” mà thiếu đối tượng liên quan.

### 20.3. Đo cùng clock domain

Due time và execution start cần được so sánh bằng cùng loại clock hoặc một phép ánh xạ có cơ sở. Không lấy wall timestamp trừ monotonic timestamp.

### 20.4. Theo dõi nguyên nhân queue delay

Nếu timer service phát notification đúng hạn nhưng callback chạy muộn, cần đo queue depth, callback duration, event loop lag, worker utilization và CPU contention để tìm nút thắt.

## 21. Thiết kế timer đáng tin cậy

Một timer đáng tin cậy cần xác định rõ hợp đồng:

- Clock domain nào được dùng?
- Timer là relative hay absolute?
- Due time có tolerance không?
- Callback được dispatch trên loop hay worker?
- Nếu callback chạy muộn thì có còn hữu ích không?
- Nếu nhiều kỳ bị lỡ thì queue, coalesce, skip hay catch-up?
- Hủy timer có bảo đảm callback chưa được dispatch không?
- Callback có thể chạy đồng thời với lần trước không?
- Shutdown xử lý timer đang chờ thế nào?

### 21.1. Giữ callback ngắn

Callback nên làm công việc tối thiểu cần thiết để chuyển trạng thái hoặc lên lịch bước tiếp theo. Tính toán nặng và blocking I/O nên được chia nhỏ hoặc offload.

### 21.2. Đặt giới hạn cho periodic work

Periodic task cần chính sách overlap, catch-up và backlog. Nếu không, một lần chạy chậm có thể tạo nhiều lần chạy chồng lấp.

### 21.3. Dùng deadline tuyệt đối cho lịch ổn định

Nếu cần nhịp đều, tính các due time từ mốc gốc thay vì cộng period vào thời điểm callback thực tế. Sau đó quyết định cách xử lý các kỳ đã lỡ.

### 21.4. Cleanup timer

Khi request hoặc thành phần kết thúc, hủy timer và giải phóng tham chiếu callback nếu không còn cần. Nếu callback đã được queue, callback vẫn phải xác minh trạng thái trước khi truy cập đối tượng.

## 22. Kiểm thử logic thời gian

Kiểm thử dựa vào sleep thật thường chậm và dễ flaky vì scheduler, CI load và độ phân giải timer thay đổi.

### 22.1. Fake clock

Một fake clock cho phép kiểm thử logic bằng cách chủ động tiến thời gian:

~~~text
clock = FakeMonotonicClock(start = 0)
timer = scheduleAt(clock.now() + 10, callback)

clock.advance(9)
assert(callbackNotRun)

clock.advance(1)
runReadyTasks()
assert(callbackRan)
~~~

Fake clock giúp kiểm tra điều kiện due time, timeout và state transition mà không phải chờ 10 giây thực.

### 22.2. Deterministic scheduler

Một scheduler kiểm thử có thể kiểm soát thứ tự dispatch giữa timer, completion và cancellation. Điều này hữu ích để kiểm tra race: timeout đến trước completion, completion đến trước timeout hoặc cả hai cùng nằm trong queue.

### 22.3. Kiểm thử tích hợp với timer thật

Fake clock không kiểm tra được độ trễ của hệ điều hành hoặc scheduler thật. Vẫn cần một số kiểm thử tích hợp để đo lateness dưới tải, khi event loop bận và trong các tình huống suspend/resume nếu sản phẩm hỗ trợ.

### 22.4. Không khẳng định callback phải chạy chính xác tại due time

Test nên xác minh hợp đồng thực tế: callback không chạy trước khi được phép, cuối cùng được xử lý trong một tolerance hợp lý hoặc timeout được phát hiện trong giới hạn. Không nên dùng assertion đòi hỏi độ chính xác tuyệt đối mà API không cam kết.

## 23. Ví dụ tổng hợp: timeout một request mạng

Một request gọi dịch vụ phụ thuộc với deadline tổng 3 giây:

~~~text
start = monotonicNow()
deadline = start + 3 seconds
state = PENDING

timer = scheduleAt(deadline, onTimeout)
submitNetworkOperation(request, onCompletion)

onTimeout():
    if transition(PENDING, TIMED_OUT):
        requestCancellation()
        notifyCallerTimeout()

onCompletion(result):
    if transition(PENDING, COMPLETED):
        cancelTimer(timer)
        returnResult(result)
    else:
        releaseLateResult(result)
~~~

### 23.1. Điều gì xảy ra khi callback timeout chạy muộn?

Giả sử due time là 3 giây nhưng event loop bận tới 3.4 giây mới dispatch timeout. Request có thể vẫn đang PENDING trong khoảng đó. Khi callback chạy, hệ thống mới chuyển request sang TIMED_OUT và yêu cầu hủy.

Nếu deadline là hợp đồng nghiêm ngặt, tầng gọi có thể cần kiểm tra monotonicNow() trước khi chấp nhận completion để không trả kết quả đã vượt deadline. Cần xác định rõ deadline áp dụng cho thời điểm hoàn tất nội bộ hay thời điểm caller nhận phản hồi.

### 23.2. Điều gì xảy ra khi completion đã tới trước nhưng dispatch sau?

Completion có thể đã được tạo trước deadline nhưng nằm trong queue tới sau deadline. Nếu hợp đồng dựa trên thời điểm thao tác hoàn tất, cần timestamp hoặc trạng thái hoàn tất đáng tin cậy từ nguồn. Nếu hợp đồng dựa trên thời điểm ứng dụng xử lý kết quả, dispatch muộn có thể khiến request timeout.

Hai định nghĩa này khác nhau; API và nghiệp vụ cần chọn một định nghĩa rõ.

## 24. Ví dụ tổng hợp: periodic job

Một dịch vụ cần thu thập metric mỗi 10 giây. Công việc đôi khi mất 2 giây, đôi khi mất 14 giây.

### 24.1. Nếu dùng fixed-delay

Lần tiếp theo được lên lịch 10 giây sau khi callback hoàn tất. Khi công việc mất 2 giây, khoảng cách giữa hai lần bắt đầu là khoảng 12 giây. Khi công việc mất 14 giây, khoảng cách là khoảng 24 giây.

### 24.2. Nếu dùng fixed-rate

Due time được neo vào mốc gốc mỗi 10 giây. Khi công việc mất 14 giây, kỳ tiếp theo có thể đã đến hạn trước khi kỳ hiện tại hoàn tất. Cần skip, coalesce, catch-up hoặc cho phép overlap.

### 24.3. Chính sách phù hợp

Nếu metric chỉ cần một mẫu gần đây, coalesce hoặc skip các kỳ bị lỡ thường hợp lý hơn chạy dồn nhiều lần. Nếu mỗi kỳ là một bước mô phỏng bắt buộc, cần lưu số kỳ và xử lý catch-up có giới hạn.

## 25. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Timer hết hạn thì callback chạy ngay.”**  
Timer chỉ làm công việc đủ điều kiện; event loop và scheduler vẫn phải dispatch nó.

**Nhầm lẫn 2 — “Timer resolution 1 ms nghĩa callback chạy trong 1 ms.”**  
Resolution không phải bảo đảm scheduling latency.

**Nhầm lẫn 3 — “Wall clock luôn phù hợp để đo timeout.”**  
Wall clock có thể được điều chỉnh; monotonic clock phù hợp hơn cho duration và deadline.

**Nhầm lẫn 4 — “Monotonic clock là đồng hồ chính xác tuyệt đối.”**  
Nó có ngữ nghĩa đo thời gian trôi qua ổn định hơn wall clock, nhưng vẫn có giới hạn accuracy, resolution và sai số.

**Nhầm lẫn 5 — “Sleep 100 ms bảo đảm luồng chạy lại sau đúng 100 ms.”**  
Luồng thường chỉ trở nên đủ điều kiện sau khoảng chờ rồi vẫn phải chờ scheduler.

**Nhầm lẫn 6 — “Fixed-rate và fixed-delay giống nhau.”**  
Fixed-delay tính lần sau từ lúc lần trước hoàn tất; fixed-rate neo theo lịch định kỳ.

**Nhầm lẫn 7 — “Timer định kỳ sẽ tự xử lý đúng mọi kỳ bị lỡ.”**  
Runtime có thể coalesce, queue, bỏ qua hoặc xử lý theo chính sách API. Ứng dụng cần xác định hợp đồng.

**Nhầm lẫn 8 — “Hủy timer luôn loại bỏ callback.”**  
Callback có thể đã hết hạn hoặc nằm trong queue; cần kiểm tra trạng thái khi callback chạy.

**Nhầm lẫn 9 — “Timeout nghĩa là thao tác chưa xảy ra.”**  
Thao tác có thể hoàn tất nhưng phản hồi tới muộn hoặc chưa được dispatch.

**Nhầm lẫn 10 — “Hai máy có thể so sánh monotonic timestamp trực tiếp.”**  
Monotonic clock thuộc clock domain riêng; cần wall time có sai số hoặc quan hệ nhân quả để đối chiếu phân tán.

**Nhầm lẫn 11 — “Timer callback có thể làm mọi công việc.”**  
Callback dài có thể làm trễ các timer và I/O khác trên cùng event loop.

**Nhầm lẫn 12 — “Test timer phải sleep đúng thời lượng.”**  
Fake clock và scheduler điều khiển giúp test logic nhanh, ổn định; timer thật vẫn cần kiểm thử tích hợp riêng.

## 26. Tự kiểm tra kiến thức

### Tình huống A: callback chạy muộn

Timer được đặt 5 giây nhưng callback bắt đầu sau 5.8 giây. Điều đó có nhất thiết nghĩa clock sai không?

**Gợi ý:** không. Có thể timer đến hạn đúng lúc nhưng event loop hoặc scheduler dispatch muộn. Đo due time, notification và execution start để phân biệt.

### Tình huống B: đồng hồ bị chỉnh

Một request timeout được tính bằng wall clock. Đồng hồ hệ thống bị chỉnh lùi. Điều gì có thể xảy ra?

**Gợi ý:** timeout có thể bị kéo dài hoặc phép đo duration sai. Dùng monotonic clock cho deadline tương đối.

### Tình huống C: fixed-delay

Một công việc chạy mất 3 giây và có fixed-delay 10 giây. Lần kế tiếp dự kiến được tính từ mốc nào?

**Gợi ý:** từ thời điểm lần hiện tại hoàn tất, cộng thêm 10 giây.

### Tình huống D: fixed-rate bị trễ

Một tác vụ chạy mỗi giây nhưng một lần chạy mất 5 giây. Vì sao cần chính sách missed-tick?

**Gợi ý:** nhiều due time đã trôi qua trong lúc callback đang chạy. Cần queue, coalesce, skip, catch-up hoặc overlap theo nghiệp vụ.

### Tình huống E: timeout và completion cùng tới

Timer timeout và I/O completion cùng nằm trong event queue. Làm sao tránh trả kết quả hai lần?

**Gợi ý:** state machine chỉ cho một chuyển trạng thái cuối từ PENDING; callback còn lại kiểm tra trạng thái và xử lý như stale event.

### Tình huống F: máy suspend

Một deadline 60 giây được đặt rồi laptop ngủ 10 phút. Khi resume, timer có cần được coi là đã quá hạn không?

**Gợi ý:** tùy clock/timer API có tính khoảng suspend hay không và hợp đồng nghiệp vụ. Chọn clock phù hợp với ý nghĩa thời gian cần đo.

### Tình huống G: đo CPU và wall duration

Một tác vụ mất 10 giây wall time nhưng chỉ dùng 0.2 giây CPU time. Có thể suy ra điều gì?

**Gợi ý:** phần lớn thời gian tác vụ chờ I/O, timer, khóa hoặc tài nguyên khác; cần phân tích wait breakdown.

### Tình huống H: test timer

Một unit test cần xác minh callback chỉ chạy sau 30 phút. Có nhất thiết phải chờ thật 30 phút không?

**Gợi ý:** không. Dùng fake clock để tiến thời gian và scheduler kiểm thử; thêm test tích hợp riêng cho timer hệ thống.

## 27. Ghi nhớ cốt lõi

**Thời điểm hết hạn chỉ xác định lúc công việc đủ điều kiện được xử lý; thời điểm thực thi phụ thuộc notification, hàng đợi, event loop và scheduler.**

- Phân biệt thời điểm đặt, due/expiration, notification, dispatch, execution start và completion.
- Timer lateness khác execution duration; cần đo riêng để tìm đúng nút thắt.
- Wall clock dùng cho ngày giờ; monotonic clock phù hợp hơn cho timeout, deadline và duration.
- Clock resolution không bảo đảm callback được chạy với độ trễ tương ứng.
- Relative timer đo khoảng chờ; absolute timer nhắm tới một mốc cụ thể.
- Fixed-delay tính kỳ sau từ lúc hoàn tất; fixed-rate neo các kỳ vào lịch gốc.
- Missed tick cần chính sách queue, coalesce, skip, catch-up hoặc overlap rõ ràng.
- Sleep không thay thế cơ chế đồng bộ; luồng vẫn phải chờ scheduler sau khi hết thời gian ngủ.
- Suspend/resume, clock adjustment và sai lệch giữa các máy có thể ảnh hưởng ý nghĩa thời gian.
- Timeout cạnh tranh với completion cần state machine, operation ID và xử lý sự kiện đến muộn.
- Fake clock và deterministic scheduler giúp kiểm thử logic thời gian; timer thật cần kiểm thử tích hợp về lateness.

Thiết kế thời gian tốt xác định rõ clock domain, deadline và chính sách xử lý tác vụ trễ. Nhờ vậy, chương trình có thể đáp ứng đúng hợp đồng thời gian mà không giả định timer sẽ khiến callback chạy tức thì. Đây là kiến thức nền tảng của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
