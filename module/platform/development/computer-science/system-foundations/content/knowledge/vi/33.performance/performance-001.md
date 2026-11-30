# Thời gian thực, thời gian CPU và cách phân loại thời gian chờ

Khi một chương trình mất 5 giây để hoàn thành, con số 5 giây đó chưa cho biết CPU đã làm việc trong bao lâu. Chương trình có thể chỉ dùng CPU trong một phần nhỏ thời gian, còn lại chờ đọc đĩa, nhận dữ liệu mạng, lấy khóa đồng bộ hoặc đợi được bộ lập lịch cấp CPU. Ngược lại, một chương trình nhiều luồng có thể sử dụng nhiều lõi song song và tích lũy tổng thời gian CPU lớn hơn thời gian đã trôi qua.

Để hiểu hiệu năng, cần phân biệt **thời gian thực đã trôi qua** (*elapsed time* hoặc *wall-clock time*), **thời gian CPU** (*CPU time*) và **thời gian chờ** (*waiting time*). Ba khái niệm này trả lời những câu hỏi khác nhau: người dùng phải đợi bao lâu, CPU thực thi công việc bao lâu và chương trình bị giữ lại ở đâu.

Bài này thuộc chương **Hiệu năng** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ đọc được các số liệu thời gian, phân loại nguyên nhân chờ, tính mức sử dụng CPU và chọn công cụ quan sát phù hợp để tránh kết luận sai khi tối ưu chương trình hoặc hệ thống.

## 1. Ba góc nhìn về thời gian thực thi

Xét một chương trình nhận yêu cầu, tính toán, đọc dữ liệu và trả kết quả. Có ba đại lượng cơ bản:

- **Thời gian thực đã trôi qua:** khoảng thời gian từ lúc bắt đầu đến lúc kết thúc theo quan sát bên ngoài.
- **Thời gian CPU:** tổng thời gian CPU thực thi mã của chương trình, được chia thành thời gian ở chế độ người dùng và chế độ kernel.
- **Thời gian chờ:** khoảng thời gian chương trình chưa thể tiếp tục tiến triển vì đang chờ một sự kiện, tài nguyên hoặc lượt thực thi.

~~~mermaid
flowchart TD
    START["Bắt đầu yêu cầu"] --> WORK["Chương trình hoạt động"]
    WORK --> CPU["Được CPU thực thi"]
    WORK --> WAIT["Chờ sự kiện hoặc tài nguyên"]
    CPU --> WORK
    WAIT --> WORK
    WORK --> END["Hoàn tất yêu cầu"]
    START -.-> ELAPSED["Elapsed time: toàn bộ khoảng bắt đầu đến kết thúc"]
    END -.-> ELAPSED
~~~

Sơ đồ nhấn mạnh rằng elapsed time bao gồm cả lúc chạy và lúc chờ. CPU time chỉ cộng phần CPU thực sự thực thi cho chương trình. Trong chương trình đa luồng, nhiều luồng có thể chạy cùng lúc nên tổng CPU time còn có thể lớn hơn elapsed time.

## 2. Thời gian thực đã trôi qua (elapsed time)

**Elapsed time** là thời lượng thực tế mà người dùng hoặc hệ thống quan sát được từ một mốc bắt đầu đến một mốc kết thúc. Trong nhiều công cụ dòng lệnh, đại lượng này được in dưới tên **real**. Tên real ở đây có nghĩa là thời gian theo đồng hồ bên ngoài, không phải thời gian CPU.

Ví dụ, một yêu cầu bắt đầu lúc 10:00:00.000 và hoàn thành lúc 10:00:02.500. Elapsed time xấp xỉ 2,5 giây, dù CPU có thể chỉ chạy chương trình trong 0,7 giây.

Elapsed time quan trọng với:

- **Độ trễ (latency):** người dùng hoặc dịch vụ phải chờ bao lâu để nhận kết quả.
- **Thời gian phản hồi (response time):** thời gian từ khi gửi yêu cầu đến khi nhận phản hồi theo định nghĩa của hệ thống đo.
- **Thời gian hoàn thành (completion time):** thời điểm một tác vụ kết thúc so với lúc bắt đầu.
- **Thời hạn (deadline):** mốc cuối mà một tác vụ cần hoàn thành, đặc biệt trong hệ thống thời gian thực.

### Đồng hồ lịch và đồng hồ đo thời lượng

Không phải đồng hồ nào trong hệ điều hành cũng phù hợp để đo elapsed time:

- **Đồng hồ thời gian thực của hệ thống** (*realtime clock*) biểu diễn thời điểm lịch, ví dụ ngày giờ hiện tại. Nó có thể được điều chỉnh bởi đồng bộ thời gian, quản trị viên hoặc thay đổi cấu hình.
- **Đồng hồ đơn điệu** (*monotonic clock*) được thiết kế để đo khoảng thời gian tăng đều, không bị lùi do việc chỉnh giờ lịch thông thường. Đây thường là lựa chọn phù hợp để đo thời lượng.

Vì vậy, khi đo một đoạn mã, nên lấy hai mốc từ đồng hồ đơn điệu rồi trừ cho nhau. Không nên lấy hai chuỗi ngày giờ trên máy rồi mặc định hiệu số luôn chính xác nếu đồng hồ hệ thống có thể được điều chỉnh giữa hai lần đọc.

Trong Python có thể dùng đồng hồ đơn điệu như sau:

~~~python
import time

start = time.perf_counter()
do_work()
elapsed = time.perf_counter() - start
print(f"Elapsed: {elapsed:.3f} seconds")
~~~

Đoạn mã giả định hàm do_work đã được định nghĩa. perf_counter phù hợp để đo khoảng thời gian ngắn với độ phân giải cao; giá trị gốc của đồng hồ không phải thời điểm lịch và không cần diễn giải như một ngày giờ.

### Thời gian thực trong hệ thống thời gian thực

Thuật ngữ *real-time system* còn chỉ **hệ thống thời gian thực**, nơi tính đúng đắn phụ thuộc cả kết quả lẫn thời điểm kết quả được tạo ra. Ví dụ, bộ điều khiển phanh cần đáp ứng trong giới hạn thời gian đã định. Điều này khác với việc chỉ đo elapsed time của một chương trình thông thường.

Trong hệ thống thời gian thực:

- **Hard real-time:** bỏ lỡ deadline có thể gây hậu quả không chấp nhận được theo yêu cầu hệ thống.
- **Soft real-time:** bỏ lỡ deadline làm giảm chất lượng dịch vụ, nhưng không nhất thiết khiến hệ thống mất an toàn hoặc hoàn toàn thất bại.
- **Deadline:** thời điểm hoặc khoảng thời gian tối đa mà công việc cần đáp ứng.

Một chương trình chạy nhanh trung bình vẫn có thể không đáp ứng yêu cầu real-time nếu đôi khi có độ trễ đuôi rất lớn. Cần đánh giá thời gian đáp ứng xấu nhất hoặc giới hạn có thể bảo đảm, tùy loại hệ thống.

## 3. Thời gian CPU: user time và system time

**CPU time** là thời gian CPU đã thực thi công việc thay mặt cho tiến trình hoặc luồng. Trên các công cụ phổ biến, CPU time thường được chia thành hai thành phần:

### User CPU time

**User time** là thời gian CPU thực thi mã ở chế độ người dùng (*user mode*), chẳng hạn:

- Tính toán số học trong ứng dụng.
- Duyệt mảng, xử lý chuỗi, nén hoặc mã hóa dữ liệu bằng mã thư viện chạy ở user mode.
- Thực hiện thuật toán trong mã chương trình.

User time phản ánh phần CPU dùng để chạy logic ứng dụng và thư viện ở chế độ người dùng.

### System CPU time

**System time** là thời gian CPU thực thi mã kernel thay mặt cho tiến trình, thường phát sinh khi chương trình yêu cầu dịch vụ hệ điều hành, ví dụ:

- Gọi system call để đọc hoặc ghi tệp.
- Tạo tiến trình, quản lý bộ nhớ hoặc thao tác với socket.
- Xử lý một số ngoại lệ và hoạt động kernel liên quan tới tiến trình.

Một lệnh đọc tệp có thể khiến CPU chạy mã ứng dụng để chuẩn bị yêu cầu, sau đó chạy mã kernel để kiểm tra quyền và điều phối thao tác. Thời gian CPU thực thi trong kernel được tính vào system time. Thời gian chờ thiết bị hoàn tất I/O không tự động được tính là system CPU time của tiến trình.

### Quan hệ giữa các đại lượng

Với một phép đo CPU time của tiến trình:

\[
T_{\text{CPU}}=T_{\text{user}}+T_{\text{system}}.
\]

Với một chương trình đơn luồng chạy trên một CPU logic tại một thời điểm, CPU time thường không vượt elapsed time, nếu hai đại lượng được đo cùng phạm vi và cùng khoảng chạy. Nhưng với chương trình đa luồng, CPU time thường là tổng thời gian CPU của các luồng; nhiều luồng chạy song song làm tổng này có thể lớn hơn elapsed time.

Ví dụ, bốn luồng mỗi luồng chạy CPU trong khoảng 1 giây đồng thời có thể tích lũy gần 4 giây CPU time trong khoảng 1 giây elapsed time, nếu chúng thực sự được chạy song song trên các CPU logic khác nhau.

## 4. Đọc kết quả lệnh time

Trên nhiều hệ thống Unix-like, lệnh time báo ba số liệu thường gặp:

~~~sh
time ./my_program
~~~

Ví dụ đầu ra:

~~~text
real    2.50
user    0.60
sys     0.15
~~~

Diễn giải:

- **real = 2,50 giây:** người quan sát đợi 2,50 giây từ lúc bắt đầu đến lúc kết thúc.
- **user = 0,60 giây:** CPU chạy mã user mode của chương trình trong 0,60 giây tích lũy.
- **sys = 0,15 giây:** CPU chạy mã kernel thay mặt cho chương trình trong 0,15 giây tích lũy.
- Tổng CPU time là \(0,60+0,15=0,75\) giây.

Nếu đây là chương trình đơn luồng và phép đo cùng phạm vi, phần chênh lệch khoảng \(2,50-0,75=1,75\) giây là thời gian chương trình không tích lũy CPU time. Phần này có thể bao gồm chờ I/O, chờ mạng, chờ khóa, ngủ, chờ được lập lịch hoặc các khoảng khác. Chỉ từ ba số liệu trên **không thể kết luận** toàn bộ 1,75 giây là chờ đĩa.

### Ước lượng mức sử dụng CPU

Với phép đo một tiến trình trong một khoảng elapsed time, có thể tính mức sử dụng CPU quy đổi theo một CPU logic:

\[
U_{\text{one-core}}=
\frac{T_{\text{user}}+T_{\text{system}}}{T_{\text{elapsed}}}
\times100\%.
\]

Với ví dụ trên:

\[
U_{\text{one-core}}=\frac{0,75}{2,50}\times100\%=30\%.
\]

Nếu muốn chuẩn hóa theo \(N\) CPU logic có thể sử dụng:

\[
U_{\text{normalized}}=
\frac{T_{\text{CPU}}}{T_{\text{elapsed}}\times N}
\times100\%.
\]

Đây chỉ là phép ước lượng theo khoảng đo và số CPU logic được chọn làm mẫu số. Khi tiến trình có nhiều luồng, CPU time có thể vượt elapsed time nên phần trăm theo một lõi có thể lớn hơn 100%. Cũng cần chú ý CPU affinity, giới hạn container, quota và cách công cụ cộng thời gian giữa các luồng.

## 5. Phân loại thời gian chờ

Khi chương trình không chạy trên CPU, nguyên nhân có thể rất khác nhau. Xác định đúng loại chờ giúp chọn đúng hướng tối ưu.

### Chờ được lập lịch CPU (runnable / scheduler wait)

Luồng đã sẵn sàng chạy nhưng chưa được bộ lập lịch cấp CPU. Nguyên nhân có thể là:

- Nhiều tiến trình hoặc luồng cùng tranh CPU.
- Máy chủ có quá nhiều workload so với năng lực xử lý.
- Luồng bị giới hạn bởi CPU quota hoặc cấu hình affinity.
- Trong môi trường máy ảo, vCPU phải chờ hypervisor lập lịch lên CPU vật lý.

Loại chờ này thường được gọi là *run-queue wait* hoặc *CPU scheduling wait*. Tối ưu thuật toán để giảm số lệnh, giảm mức cạnh tranh hoặc điều chỉnh phân bổ tài nguyên có thể giúp ích.

### Chờ I/O

Luồng có thể bị chặn khi yêu cầu đọc/ghi chưa hoàn thành. Các nguồn I/O gồm:

- Đĩa hoặc thiết bị lưu trữ.
- Hệ thống tệp và thiết bị mạng.
- Thiết bị ngoại vi hoặc bộ điều khiển chuyên dụng.

Khi yêu cầu I/O đang chờ, CPU có thể chạy luồng khác. Do đó, thời gian chờ I/O của một tiến trình không có nghĩa CPU của toàn máy phải rảnh. Một máy chủ có thể vừa có một tiến trình chờ đĩa vừa có nhiều tiến trình khác sử dụng CPU.

### Chờ mạng và dịch vụ bên ngoài

Một chương trình gửi yêu cầu qua socket có thể phải chờ:

- Gói tin đi qua mạng và tới máy đích.
- Máy chủ từ xa xử lý yêu cầu.
- Phản hồi quay lại.
- DNS, TLS hoặc một dịch vụ phụ trợ hoàn tất công việc.

Khoảng chờ này thường chiếm phần lớn latency của ứng dụng phân tán. Tăng CPU cho máy khách không nhất thiết làm yêu cầu hoàn thành nhanh hơn nếu nút thắt nằm ở máy chủ từ xa hoặc đường truyền.

### Chờ khóa và đồng bộ

Trong chương trình đa luồng, một luồng có thể cần mutex, semaphore, condition variable hoặc một tài nguyên đang được luồng khác giữ. Nó phải đợi cho đến khi điều kiện đồng bộ được thỏa mãn.

Ví dụ, nếu một luồng giữ mutex quá lâu trong khi thực hiện I/O, các luồng khác cần mutex đó có thể bị chặn dù CPU vẫn còn khả năng xử lý. Giảm thời gian giữ khóa, chia nhỏ vùng tới hạn hoặc dùng cấu trúc dữ liệu phù hợp có thể giảm thời gian chờ.

### Chờ timer, sleep hoặc sự kiện

Chương trình có thể chủ động ngủ trong một khoảng thời gian, đợi timer, đợi sự kiện hoặc đợi lịch chạy định kỳ. Khi đó luồng không cần tiêu thụ CPU trong suốt khoảng ngủ. Đây là hành vi có chủ ý trong nhiều ứng dụng, không nhất thiết là lỗi hiệu năng.

### Chờ trang bộ nhớ (page fault)

Khi truy cập một trang chưa sẵn sàng, CPU có thể phát sinh page fault. Hệ điều hành xử lý sự kiện, có thể cấp phát trang, nạp dữ liệu từ tệp hoặc thực hiện copy-on-write. Nếu cần đọc dữ liệu từ lưu trữ, luồng có thể chờ trong thời gian đó.

Page fault không phải lúc nào cũng là lỗi ứng dụng. Tuy nhiên, lỗi trang thường xuyên do thiếu RAM hoặc truy cập bộ nhớ kém cục bộ có thể gây ra hiện tượng *thrashing*, làm hiệu năng giảm mạnh.

### Chờ tài nguyên hoặc hàng đợi ở tầng ứng dụng

Ứng dụng có thể chờ connection pool, worker pool, hàng đợi tác vụ, giới hạn tốc độ, khóa phân tán hoặc dịch vụ phụ trợ. Những khoảng chờ này có thể xảy ra trước khi yêu cầu tạo ra công việc CPU đáng kể.

## 6. Bảng tổng hợp các loại thời gian chờ

| Loại chờ | Trạng thái điển hình | Dấu hiệu cần quan sát | Hướng điều tra |
|---|---|---|---|
| Chờ CPU scheduler | Runnable nhưng chưa được chạy | Run queue dài, CPU contention, CPU ready | Đo tải CPU, số luồng, quota, affinity và mức tranh chấp |
| Chờ I/O lưu trữ | Blocked trong thao tác đọc/ghi | Độ trễ I/O cao, hàng đợi thiết bị | Đo latency, IOPS, throughput và truy cập tệp |
| Chờ mạng | Đợi gửi/nhận hoặc phản hồi | RTT cao, timeout, retransmission | Đo mạng, DNS, TLS và thời gian xử lý phía dịch vụ |
| Chờ khóa | Blocked trên mutex/semaphore | Lock contention, thời gian giữ khóa dài | Phân tích vùng tới hạn và thứ tự khóa |
| Chờ timer/sleep | Ngủ hoặc đợi thời điểm | Khoảng ngủ có chủ đích | Kiểm tra chu kỳ, timer và lịch công việc |
| Chờ trang | Xử lý page fault hoặc nạp trang | Fault, áp lực bộ nhớ, swap | Kiểm tra working set, RAM và locality |
| Chờ hàng đợi ứng dụng | Chưa được worker nhận xử lý | Queue depth, pool cạn | Đo thời gian xếp hàng và năng lực consumer |

Các trạng thái và tên chỉ số cụ thể phụ thuộc hệ điều hành và công cụ. Một luồng có thể chuyển qua nhiều loại chờ trong cùng một yêu cầu.

## 7. Không nên đồng nhất CPU idle, I/O wait và thời gian chờ của tiến trình

Ba khái niệm này thường bị nhầm:

- **CPU idle:** CPU logic không có công việc runnable để chạy tại thời điểm đó.
- **I/O wait trong chỉ số hệ thống:** một cách thống kê thời gian CPU nhàn rỗi trong khi hệ thống có I/O đang chờ hoàn thành, theo quy ước của hệ điều hành.
- **I/O wait của một tiến trình:** khoảng thời gian luồng hoặc tiến trình bị chặn chờ I/O của chính nó.

Trong Linux, chỉ số CPU iowait không phải bộ đếm hoàn hảo cho tổng thời gian mọi tiến trình chờ I/O. Việc gán một khoảng idle cho I/O phụ thuộc cách kernel thống kê và trạng thái các CPU. Một tiến trình chờ I/O vẫn có thể tồn tại trong lúc CPU đang bận xử lý tiến trình khác.

Vì vậy, không thể nhìn một con số iowait thấp rồi kết luận không có tiến trình nào đang chờ I/O. Cũng không thể lấy phần chênh lệch real trừ user và sys rồi gọi toàn bộ là I/O wait.

## 8. Ví dụ phân tích một chương trình

Giả sử công cụ time báo:

~~~text
real    4.00
user    0.40
sys     0.10
~~~

Tổng CPU time là 0,50 giây. Mức sử dụng quy đổi theo một lõi là:

\[
\frac{0,50}{4,00}\times100\%=12,5\%.
\]

Chương trình chỉ tích lũy 0,50 giây CPU trong 4 giây elapsed time. Điều này cho thấy phần lớn thời gian không được tính là CPU time của chương trình. Nhưng nó chưa cho biết nguyên nhân là mạng, đĩa, khóa, sleep hay chờ scheduler.

Giả sử trace cho thấy chương trình gửi một yêu cầu HTTP và chờ phản hồi 3,2 giây, trong khi xử lý dữ liệu cục bộ mất 0,5 giây CPU. Khi đó, hướng tối ưu nên tập trung vào thời gian phản hồi dịch vụ từ xa, giao thức, cache hoặc cách tổ chức yêu cầu. Tăng số lõi CPU cho máy khách khó cải thiện đáng kể thời gian phản hồi nếu thời gian mạng và dịch vụ từ xa vẫn chiếm phần lớn.

Ngược lại, nếu một phép tính thuần CPU có real = 4 giây, user = 15 giây và sys = 0,2 giây, đây có thể là chương trình đa luồng đã chạy song song trung bình trên nhiều CPU logic. CPU time lớn hơn elapsed time trong trường hợp này là hợp lý.

## 9. Phân biệt latency, throughput và thời gian phục vụ

Hiệu năng không chỉ có một con số:

- **Latency (độ trễ):** thời gian để một yêu cầu cụ thể hoàn tất hoặc phản hồi.
- **Throughput (thông lượng):** số lượng công việc hoàn thành trong một đơn vị thời gian, ví dụ yêu cầu/giây hoặc MB/giây.
- **Service time (thời gian phục vụ):** khoảng thời gian tài nguyên hoặc thành phần thực sự dành để xử lý công việc, theo định nghĩa của hệ thống đo.
- **Queueing time (thời gian xếp hàng):** thời gian yêu cầu chờ trước khi được phục vụ.

Trong mô hình đơn giản, response time có thể được phân tích thành thời gian xếp hàng và thời gian phục vụ:

\[
T_{\text{response}}=T_{\text{queue}}+T_{\text{service}}.
\]

Một dịch vụ có thể xử lý từng yêu cầu rất nhanh khi không tải, nhưng latency tăng mạnh khi hàng đợi dài. Ngược lại, batching có thể tăng throughput nhưng làm một yêu cầu phải chờ lâu hơn trước khi được gom đủ để xử lý.

Ví dụ, hệ thống xử lý 100 yêu cầu trong một giây có throughput 100 yêu cầu/giây trong khoảng đo đó. Con số này không nói rằng mỗi yêu cầu có latency 10 ms; nếu yêu cầu được xử lý song song hoặc có thời gian xếp hàng, latency riêng lẻ có thể khác đáng kể.

## 10. Đo và quan sát thời gian trong thực tế

Không có một công cụ duy nhất cho biết chính xác mọi loại chờ. Nên bắt đầu bằng phép đo tổng quát, sau đó thu hẹp theo giả thuyết.

### Đo elapsed và CPU time

~~~sh
time ./my_program
~~~

Lệnh này cho biết thời gian thực và CPU time tổng quát. Cần nhớ rằng cú pháp và cách hiển thị có thể khác giữa shell builtin và chương trình GNU time.

Trên Linux, GNU time có thể cung cấp thêm thống kê:

~~~sh
/usr/bin/time -v ./my_program
~~~

Các thông tin bổ sung có thể gồm số lần chuyển ngữ cảnh, page fault, mức sử dụng CPU và mức bộ nhớ cực đại. Ý nghĩa chính xác của từng trường cần đọc theo phiên bản công cụ và hệ điều hành.

### Quan sát CPU và chuyển ngữ cảnh

~~~sh
pidstat -u -w 1
vmstat 1
~~~

pidstat có thể cho thấy mức sử dụng CPU và số lần chuyển ngữ cảnh theo tiến trình; vmstat cung cấp góc nhìn tổng thể về run queue, bộ nhớ, swap và hoạt động hệ thống. Các cột và đơn vị phụ thuộc hệ điều hành.

### Quan sát lưu trữ

~~~sh
iostat -xz 1
~~~

Công cụ này giúp kiểm tra throughput, IOPS, độ trễ và hàng đợi của thiết bị lưu trữ trên Linux khi có sysstat. Một thiết bị có độ trễ cao và hàng đợi dài có thể là dấu hiệu nút thắt I/O, nhưng cần đối chiếu với tiến trình và workload thực tế.

### Quan sát system call và thời gian ở kernel

~~~sh
strace -T -tt -p PID
~~~

strace có thể hiển thị system call và thời gian thực thi từng lời gọi theo cách công cụ đo. Nó hữu ích để phát hiện chương trình đang dành nhiều thời gian trong thao tác nào, nhưng việc tracing có thể tạo overhead và làm thay đổi timing.

### Phân tích lịch CPU và thời gian ngoài CPU

Các công cụ profiling như perf trên Linux hoặc tracing dựa trên eBPF có thể giúp tìm thời gian chạy trên CPU, chuyển ngữ cảnh, thời gian chờ khóa và khoảng thời gian luồng không được chạy. Để kết luận chính xác cần chọn đúng sự kiện, cấu hình lấy mẫu và phạm vi tiến trình.

## 11. Quy trình tìm nguyên nhân chậm

Khi người dùng phản ánh một thao tác chậm, có thể điều tra theo trình tự:

1. **Định nghĩa khoảng đo:** xác định điểm bắt đầu, điểm kết thúc và điều kiện tải. Dùng đồng hồ đơn điệu để đo duration.
2. **Đo latency và throughput:** lấy cả phân bố, chẳng hạn median, p95 và p99, thay vì chỉ nhìn trung bình.
3. **Đo CPU time:** tách user và system để biết CPU đang làm công việc ứng dụng hay kernel.
4. **Kiểm tra mức tranh chấp CPU:** quan sát run queue, thời gian chờ scheduler, quota và CPU ready trong môi trường ảo hóa.
5. **Kiểm tra I/O và mạng:** đo độ trễ thiết bị, hàng đợi, RTT, timeout và thời gian xử lý phía dịch vụ phụ trợ.
6. **Kiểm tra đồng bộ và hàng đợi ứng dụng:** tìm lock contention, pool cạn, queue depth và thời gian chờ worker.
7. **Đối chiếu trace với giả thuyết:** tối ưu thành phần chiếm nhiều thời gian có thể cải thiện mục tiêu; đo lại sau mỗi thay đổi.

Không nên chỉ tối ưu đoạn mã có CPU time lớn nhất nếu mục tiêu là giảm latency của yêu cầu. Nếu phần lớn latency đến từ một dịch vụ từ xa hoặc hàng đợi, cải thiện thuật toán cục bộ có thể không tạo ra khác biệt đáng kể.

## 12. Những nhầm lẫn thường gặp

1. **Cho rằng real trong lệnh time là CPU time.** Thông thường real là elapsed time; user và sys mới là CPU time.
2. **Cho rằng real trừ user và sys chính xác bằng I/O wait.** Phần chênh lệch có thể gồm nhiều loại chờ và khoảng thời gian khác.
3. **Cho rằng CPU time luôn nhỏ hơn elapsed time.** Điều này không đúng với chương trình đa luồng chạy song song.
4. **Cho rằng system time là thời gian chờ kernel.** System time là thời gian CPU thực thi mã kernel thay mặt tiến trình; thời gian blocked chờ thiết bị không được cộng như CPU time.
5. **Cho rằng iowait hệ thống là tổng thời gian chờ I/O của mọi tiến trình.** Đây là chỉ số thống kê CPU ở cấp hệ thống với quy ước riêng.
6. **Chỉ đo trung bình.** Trung bình có thể che giấu các yêu cầu chậm ở p95 hoặc p99.
7. **Dùng đồng hồ lịch để đo duration mà không xét điều chỉnh thời gian.** Nên dùng đồng hồ monotonic cho khoảng thời gian.
8. **Cho rằng CPU sử dụng thấp nghĩa là ứng dụng hiệu quả.** CPU thấp có thể do ứng dụng đang chờ mạng, khóa, lưu trữ hoặc bị giới hạn tài nguyên.

## 13. Bài tập tính toán và diễn giải

### Bài 1: Tính CPU time và mức sử dụng

Một chương trình đơn luồng có kết quả:

~~~text
real = 5.0 s
user = 1.2 s
sys  = 0.3 s
~~~

CPU time:

\[
T_{\text{CPU}}=1,2+0,3=1,5\text{ s}.
\]

Mức sử dụng quy đổi theo một lõi:

\[
U=\frac{1,5}{5,0}\times100\%=30\%.
\]

Khoảng thời gian còn lại không được tính vào CPU time là khoảng 3,5 giây. Không thể kết luận nó hoàn toàn là I/O; cần thêm dữ liệu để xác định chương trình chờ mạng, đĩa, khóa, timer hay scheduler.

### Bài 2: CPU time lớn hơn elapsed time

Một chương trình có 8 luồng, kết quả:

~~~text
real = 2.0 s
user = 11.0 s
sys  = 0.2 s
~~~

Tổng CPU time là 11,2 giây, lớn hơn 2 giây elapsed. Tỷ lệ quy đổi theo một lõi là:

\[
\frac{11,2}{2,0}=5,6
\]

Tức chương trình tích lũy trung bình tương đương 5,6 CPU logic trong khoảng đo. Nếu máy có đủ CPU logic và các luồng chạy song song, kết quả này có thể hợp lý. Nó không có nghĩa đồng hồ đo bị sai.

### Bài 3: Chọn hướng điều tra

Một API có p95 latency 1,8 giây, CPU time trung bình phía ứng dụng chỉ 0,08 giây cho mỗi yêu cầu. Dữ liệu trace cho thấy thời gian chờ phản hồi cơ sở dữ liệu chiếm khoảng 1,4 giây.

Hướng điều tra hợp lý là truy vấn, chỉ mục, connection pool, tải cơ sở dữ liệu và độ trễ mạng giữa ứng dụng với cơ sở dữ liệu. Tăng CPU cho máy ứng dụng khó giải quyết nút thắt chính đã được trace chỉ ra.

## 14. Ghi nhớ

Elapsed time cho biết người dùng phải đợi bao lâu. CPU time cho biết CPU đã thực thi bao lâu, thường được chia thành user time và system time. Thời gian chờ cần được phân loại theo nguyên nhân: chờ được lập lịch CPU, I/O, mạng, khóa, timer, trang bộ nhớ hoặc hàng đợi ứng dụng.

Khi đo hiệu năng, hãy dùng đồng hồ đơn điệu cho duration, đọc đúng ý nghĩa real/user/sys, phân biệt latency với throughput và dùng trace hoặc chỉ số phù hợp để xác định nơi thời gian bị tiêu tốn. **Đo đúng đại lượng trước khi tối ưu** giúp tránh tăng tài nguyên ở sai tầng và tập trung vào nút thắt thực sự của hệ thống.
