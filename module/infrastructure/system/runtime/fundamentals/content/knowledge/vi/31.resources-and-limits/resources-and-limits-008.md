# Áp lực tài nguyên, hàng đợi tăng và hiệu ứng lan truyền

## 1. Vì sao áp lực tài nguyên có thể làm sụp đổ cả hệ thống?

Một chương trình có thể hoạt động bình thường khi số request vừa với năng lực xử lý. Khi tải tăng, CPU, bộ nhớ, connection pool, worker, socket, dung lượng đĩa hoặc hàng đợi bắt đầu chịu áp lực. Nếu hệ thống tiếp tục nhận công việc nhanh hơn khả năng hoàn tất, công việc chờ sẽ tích lũy. Thời gian chờ tăng khiến request giữ tài nguyên lâu hơn; tài nguyên bị giữ lâu lại làm năng lực xử lý giảm. Một nút thắt ban đầu có thể tạo ra chuỗi lỗi ở nhiều thành phần khác.

Ví dụ, một dịch vụ gọi database. Khi database chậm, request giữ connection lâu hơn. Connection pool nhanh chóng đầy, request mới phải chờ. Các request đang chờ vẫn giữ worker và buffer. Bộ nhớ tăng, garbage collection hoặc reclaim diễn ra thường xuyên hơn, CPU dành ít thời gian hơn cho công việc hữu ích. Timeout làm client retry, khiến số request tới database tăng thêm. Từ một phụ thuộc chậm, cả dịch vụ có thể chuyển sang trạng thái quá tải.

Đây là **hiệu ứng lan truyền (cascading effect/failure)**: sự suy giảm ở một tài nguyên hoặc thành phần làm tăng áp lực lên thành phần khác, rồi các thành phần tiếp tục ảnh hưởng lẫn nhau.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này xem áp lực tài nguyên ở mức tiến trình, runtime, hệ điều hành, dịch vụ và hệ thống phân tán; các nguyên tắc áp dụng cho ứng dụng desktop, dịch vụ mạng, worker nền, hệ thống nhúng và phần mềm nói chung.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao hàng đợi tăng khi tốc độ nhận việc vượt tốc độ xử lý.
2. Phân biệt queue depth, in-flight work, throughput, latency và utilization.
3. Dùng Little's Law để liên hệ số công việc, throughput và thời gian trong hệ thống.
4. Nhận diện vòng phản hồi làm áp lực tài nguyên lan truyền.
5. Thiết kế queue có giới hạn, backpressure, admission control và load shedding.
6. Hiểu vì sao retry, timeout và autoscaling sai cách có thể làm quá tải nặng hơn.
7. Chọn cách suy giảm dịch vụ, cô lập và phục hồi phù hợp.
8. Theo dõi các chỉ số giúp phát hiện overload trước khi hệ thống mất khả năng phục vụ.

## 2. Các khái niệm cơ bản về tải và năng lực xử lý

Để hiểu hàng đợi, cần phân biệt tốc độ công việc đi vào và tốc độ hệ thống hoàn tất công việc.

- **Arrival rate (tốc độ đến):** số công việc đến trong một đơn vị thời gian, thường ký hiệu \(\lambda\).
- **Service rate (tốc độ phục vụ):** số công việc một worker hoặc hệ thống có thể hoàn tất trong một đơn vị thời gian, thường ký hiệu \(\mu\).
- **Throughput:** tốc độ công việc thực sự được hoàn tất.
- **Queue depth:** số công việc đang chờ xử lý.
- **In-flight work:** số công việc đã được nhận nhưng chưa hoàn tất, gồm cả việc đang chờ và đang xử lý.
- **Latency:** thời gian từ lúc công việc được gửi/nhận tới khi kết quả hoàn tất.
- **Utilization:** tỷ lệ năng lực tài nguyên đang được sử dụng.

### 2.1. Khi tải thấp hơn năng lực

Nếu tốc độ đến thấp hơn năng lực xử lý trong thời gian đủ dài, hệ thống có thể xử lý hết công việc và hàng đợi thường được xả. Điều này không bảo đảm không có queue tạm thời, vì tải có thể đến theo burst hoặc nhiều request cùng cần một tài nguyên.

### 2.2. Khi tốc độ đến vượt năng lực

Nếu \(\lambda > \mu\) kéo dài, lượng công việc chờ có xu hướng tăng. Một hệ thống có queue vô hạn sẽ tích lũy backlog cho tới khi hết bộ nhớ hoặc một giới hạn khác bị chạm.

Nếu \(\lambda = \mu\), hệ thống không có nhiều dư địa để xử lý biến động. Chỉ cần một khoảng burst hoặc một request chậm bất thường cũng có thể làm queue tăng và cần thời gian để xả.

### 2.3. Khi tải gần sát năng lực

Ngay cả khi tốc độ đến trung bình thấp hơn tốc độ phục vụ, hệ thống hoạt động gần hết công suất có thể có latency tăng mạnh khi tải dao động. Không có đủ headroom để hấp thụ burst, request dài hoặc sự cố nhỏ.

### 2.4. Throughput không phải lúc nào cũng tăng theo số request nhận

Khi quá tải, hệ thống có thể nhận nhiều request hơn nhưng hoàn tất ít việc hữu ích hơn do context switch, contention, retry, garbage collection, timeout và xử lý lỗi. Số request accepted tăng không đồng nghĩa năng lực phục vụ tăng.

## 3. Hàng đợi tăng như thế nào?

Một hàng đợi nhận công việc từ producer và giữ lại cho consumer xử lý. Nếu producer tạo công việc nhanh hơn consumer hoàn tất, backlog tăng.

~~~text
Producer
   |
   | arrival rate = lambda
   v
+------------------+
|      Queue       |  depth increases when arrivals
+------------------+  exceed completed work
   |
   | dispatch
   v
Consumer / Workers
   |
   | service rate = mu
   v
Completed work
~~~

### 3.1. Phương trình cân bằng đơn giản

Trong một khoảng thời gian ngắn, có thể hình dung:

\[
Q_{next} = \max(0,\; Q_{current} + A - C)
\]

Trong đó:

- \(Q_{current}\) là số công việc đang chờ.
- \(A\) là số công việc mới đến.
- \(C\) là số công việc được lấy khỏi backlog và hoàn tất trong khoảng đó.
- \(Q_{next}\) là backlog sau khoảng thời gian.

Đây là mô hình đơn giản; queue thực tế còn có retry, cancellation, ưu tiên, nhiều worker và công việc bị loại bỏ.

### 3.2. Burst có thể làm queue tăng dù trung bình tải thấp

Một dịch vụ có thể nhận trung bình 100 request/giây nhưng đôi lúc nhận 1.000 request trong một giây. Nếu worker chỉ xử lý được 150 request/giây, burst tạo backlog ngay cả khi trung bình dài hạn thấp hơn năng lực.

### 3.3. Queue cần thời gian để xả

Sau burst, nếu tốc độ đến trở lại thấp hơn tốc độ phục vụ, backlog mới giảm. Nếu hệ thống chỉ có ít headroom, thời gian xả queue có thể dài và request cũ vẫn giữ tài nguyên.

### 3.4. Queue vô hạn chuyển overload thành latency và memory pressure

Queue không giới hạn thường làm ứng dụng có vẻ vẫn nhận được request trong thời gian đầu. Nhưng mỗi phần tử queue tiêu thụ bộ nhớ và có thể giữ tham chiếu tới payload, connection hoặc context. Khi backlog tăng, latency và memory pressure cùng tăng.

## 4. Utilization và vì sao gần 100% rất mong manh

Utilization là tỷ lệ năng lực được sử dụng. Với mô hình một server đơn giản, có thể xem:

\[
\rho = \frac{\lambda}{\mu}
\]

Trong đó \(\rho\) là utilization lý thuyết khi arrival rate và service rate được đo theo cùng đơn vị.

### 4.1. Headroom

Headroom là phần năng lực còn dư để hấp thụ burst, biến động thời gian xử lý hoặc suy giảm ở một phần hệ thống. Một dịch vụ chạy ở 95% utilization liên tục có ít headroom hơn dịch vụ chạy ở 60%.

### 4.2. Không có một ngưỡng utilization an toàn cho mọi hệ thống

CPU, memory, disk, network, connection pool và worker pool có đặc tính khác nhau. Một hệ thống batch có thể chấp nhận CPU cao trong thời gian ngắn; một dịch vụ tương tác nhạy latency có thể cần nhiều headroom hơn.

### 4.3. Utilization cao làm thời gian chờ nhạy với biến động

Khi worker gần như luôn bận, một request chậm bất thường có thể làm các request phía sau phải chờ. Với nhiều request có service time biến thiên, queueing delay có thể tăng nhanh khi utilization tiến gần giới hạn.

### 4.4. Mô hình M/M/1 chỉ là ví dụ

Với một queue đơn, một server, arrival Poisson và service time phân phối mũ, thời gian trong hệ thống có thể được mô hình hóa bằng:

\[
W = \frac{1}{\mu - \lambda}, \quad \lambda < \mu
\]

Mô hình này cho thấy thời gian chờ tăng nhanh khi \(\lambda\) tiến gần \(\mu\). Hệ thống thật thường có nhiều worker, nhiều lớp queue, burst, ưu tiên và phân phối service time khác; không nên dùng công thức này như dự báo trực tiếp nếu giả định không phù hợp.

## 5. Little's Law: số công việc, throughput và thời gian

Little's Law liên hệ số lượng trung bình công việc trong một hệ thống với throughput trung bình và thời gian trung bình một công việc ở trong hệ thống:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số công việc trung bình trong hệ thống.
- \(\lambda\): throughput trung bình trong trạng thái ổn định.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

### 5.1. Ví dụ

Một dịch vụ hoàn tất trung bình 200 request/giây. Nếu mỗi request ở trong hệ thống trung bình 0,25 giây, số request trung bình đang chờ hoặc xử lý là:

\[
L = 200 \times 0.25 = 50
\]

Điều này không có nghĩa luôn có đúng 50 request; đó là giá trị trung bình trong điều kiện phù hợp.

### 5.2. Latency tăng làm số công việc đang giữ tài nguyên tăng

Nếu throughput giữ nguyên nhưng latency tăng gấp đôi, số request trung bình đang in-flight cũng tăng gấp đôi. Mỗi request có thể giữ buffer, connection, worker slot hoặc context, khiến áp lực tài nguyên tăng.

### 5.3. Phải dùng đúng ranh giới đo

Nếu đo queue depth ở một tầng nhưng throughput ở tầng khác, áp dụng Little's Law có thể gây hiểu nhầm. Cần xác định cùng một hệ thống/ranh giới và cùng loại công việc.

### 5.4. Điều kiện áp dụng

Little's Law áp dụng cho các hệ thống ổn định về mặt trung bình với định nghĩa nhất quán về công việc đi vào, đi ra và thời gian lưu lại. Trong lúc backlog đang tăng không giới hạn, không thể dùng một cửa sổ ngắn tùy ý như thể hệ thống đã ổn định.

## 6. Áp lực tài nguyên không chỉ là CPU

Một hệ thống có nhiều loại tài nguyên và mỗi loại có thể trở thành nút thắt:

| Tài nguyên | Dấu hiệu áp lực | Hệ quả có thể xảy ra |
| --- | --- | --- |
| **CPU** | Run queue dài, utilization cao, throttling | Scheduling delay, callback và request chạy chậm |
| **Memory** | Working set tăng, reclaim, paging, allocation failure | GC/reclaim kéo dài, OOM, swap storm |
| **Threads/workers** | Pool bão hòa, nhiều thread chờ | Queue tăng, context switching, starvation |
| **Connections** | Pool hết slot, connection giữ lâu | Request chờ, timeout, retry |
| **File descriptors/handles** | Số handle gần quota | Không mở được socket hoặc file mới |
| **Storage** | IOPS/bandwidth bão hòa, disk full | I/O latency, queue tăng, ghi thất bại |
| **Network** | Băng thông, packet processing hoặc socket backlog bão hòa | Retransmission, timeout, buffer tăng |
| **Locks** | Wait time và contention tăng | Worker bị chặn, throughput giảm |
| **Queue capacity** | Queue depth gần giới hạn | Từ chối, drop hoặc memory pressure |

### 6.1. Một tài nguyên có thể bị giữ bởi công việc đang chờ

Request đang chờ database có thể giữ worker, request context, buffer và trace span. Dù CPU không bận, các tài nguyên khác vẫn bị chiếm.

### 6.2. Blocking làm giảm năng lực hữu ích

Nếu worker pool nhỏ và mỗi worker bị chặn trên I/O chậm, hệ thống không thể xử lý request mới dù CPU còn rảnh. Tăng worker không giới hạn có thể chuyển nút thắt sang memory, scheduler hoặc connection pool.

### 6.3. Resource coupling

Các tài nguyên thường gắn với nhau. Một request giữ worker trong lúc chờ connection; khi có connection, nó giữ connection trong lúc chờ disk. Cần xem toàn bộ thời gian giữ tài nguyên chứ không chỉ một metric đơn lẻ.

## 7. Hiệu ứng lan truyền qua nhiều thành phần

Một failure cascade thường hình thành qua vòng phản hồi dương: một thành phần chậm làm tăng thời gian giữ tài nguyên; điều đó làm giảm throughput; throughput giảm khiến queue tăng; queue tăng làm bộ nhớ và latency tăng thêm.

~~~text
Dependency chậm
      |
      v
Request duration tăng
      |
      v
Worker / connection bị giữ lâu
      |
      v
Queue depth và in-flight tăng
      |
      v
Memory pressure / contention tăng
      |
      v
Throughput hữu ích giảm
      |
      +------> Request chờ lâu hơn
                 |
                 +---- vòng lặp tiếp tục
~~~

### 7.1. Nút thắt có thể di chuyển

Khi tăng worker để xử lý queue, CPU hoặc database có thể trở thành nút thắt mới. Khi thêm connection, database có thể bị quá tải. Khi tăng buffer, memory pressure tăng. Giải quyết một giới hạn mà không xem hệ thống tổng thể có thể chỉ chuyển sự cố sang nơi khác.

### 7.2. Một phụ thuộc chung có thể ảnh hưởng nhiều dịch vụ

Nếu nhiều dịch vụ cùng dùng một database, DNS resolver hoặc identity provider, sự cố ở phụ thuộc đó có thể làm nhiều đường request cùng chậm. Các client retry đồng thời có thể khuếch đại tải lên phụ thuộc chung.

### 7.3. Queue che giấu sự cố trong giai đoạn đầu

Queue có thể hấp thụ burst trong một khoảng thời gian. Nhưng nếu tốc độ đến không giảm, backlog chỉ trì hoãn lúc hệ thống bộc lộ lỗi. Cần theo dõi tốc độ tăng queue và thời gian dự kiến để xả, không chỉ xem request có được nhận hay không.

### 7.4. Failure cascade không nhất thiết bắt đầu từ phần cứng

Một bug làm retry quá nhiều, một batch quá lớn hoặc một thay đổi khiến request fan-out tới nhiều phụ thuộc cũng có thể khởi tạo áp lực dù phần cứng ban đầu vẫn khỏe.

## 8. Head-of-line blocking và công việc dài

Head-of-line blocking xảy ra khi một công việc ở đầu hàng đợi hoặc một luồng xử lý làm các công việc phía sau phải chờ, dù một số công việc phía sau có thể hoàn tất nhanh hơn hoặc dùng tài nguyên khác.

### 8.1. Queue FIFO có thể bị một công việc chậm chi phối

Nếu một queue FIFO chứa một công việc mất 30 giây đứng trước nhiều công việc mất 10 ms, các công việc ngắn có thể chờ lâu dù chúng không cần cùng lượng tài nguyên.

### 8.2. Một event loop bị callback blocking

Trong event loop đơn luồng, callback blocking có thể ngăn xử lý timer, I/O completion và request khác. Queue tăng dù số callback không lớn.

### 8.3. Tách queue theo loại công việc

Có thể tách công việc CPU-bound, I/O-bound, tác vụ dài và tác vụ ngắn vào pool/queue riêng. Điều này giảm head-of-line blocking và giúp đặt giới hạn phù hợp cho từng loại.

### 8.4. Ưu tiên cần được thiết kế cẩn thận

Priority queue giúp việc quan trọng chạy trước, nhưng mức ưu tiên thấp có thể bị starvation. Cần fairness, aging hoặc ngân sách tối thiểu nếu mọi lớp công việc đều cần tiến triển.

## 9. Queue không giới hạn và queue có giới hạn

Queue vô hạn có vẻ đơn giản vì producer hiếm khi bị từ chối. Nhưng nó cho phép backlog tiêu thụ tài nguyên cho tới khi một giới hạn khác bị chạm.

### 9.1. Bounded queue

Bounded queue có sức chứa tối đa. Khi queue đầy, producer phải chờ, bị từ chối, giảm tốc độ hoặc áp dụng chính sách drop/coalesce đã định nghĩa.

~~~text
if queue.size < queue.capacity:
    queue.enqueue(item)
else:
    applyOverflowPolicy(item)
~~~

### 9.2. Chọn capacity

Capacity nên dựa trên:

- Kích thước trung bình và kích thước lớn nhất của item.
- Bộ nhớ có thể dành cho queue.
- Tốc độ xử lý và thời gian burst cần hấp thụ.
- Deadline của công việc.
- Thời gian tối đa công việc được phép chờ.
- Khả năng phục hồi backlog sau burst.

### 9.3. Queue capacity không phải mục tiêu càng lớn càng tốt

Queue lớn có thể giảm số lần từ chối trong burst ngắn, nhưng cũng cho phép request chờ lâu hơn và giữ tài nguyên lâu hơn. Một queue lớn có thể làm latency xấu đi mà không tăng throughput.

### 9.4. Giới hạn theo byte cũng quan trọng

Queue 1.000 item có thể nhỏ nếu mỗi item chỉ vài byte, nhưng rất lớn nếu mỗi item giữ payload vài megabyte. Nên giới hạn cả số lượng và tổng byte khi kích thước item biến động.

## 10. Backpressure: truyền áp lực ngược về producer

**Backpressure** là cơ chế làm producer giảm tốc độ hoặc chờ khi consumer không thể theo kịp. Thay vì tiếp tục nhận vô hạn, hệ thống truyền tín hiệu rằng năng lực hiện tại đã gần hoặc vượt giới hạn.

Các cách triển khai:

- Producer chờ khi bounded queue đầy.
- Consumer cấp token hoặc permit trước khi producer gửi công việc.
- API trả trạng thái bận hoặc retry-after.
- Stream truyền demand từ consumer về producer.
- Giới hạn số request in-flight.
- Tạm dừng đọc thêm dữ liệu từ socket hoặc nguồn đầu vào nếu giao thức cho phép.

### 10.1. Backpressure phải lan tới nguồn tạo tải

Nếu một queue nội bộ bị giới hạn nhưng lớp phía trước vẫn nhận và buffer request không giới hạn, áp lực chỉ được chuyển sang lớp khác. Cần đặt giới hạn ở ranh giới nơi có thể từ chối hoặc làm chậm nguồn tạo tải.

### 10.2. Backpressure khác với drop

Backpressure cố gắng giảm tốc producer để giữ công việc. Drop loại bỏ một phần công việc theo chính sách. Với telemetry có thể gộp hoặc bỏ một số mẫu; với giao dịch tài chính, drop âm thầm thường không chấp nhận được.

### 10.3. Backpressure đồng bộ và bất đồng bộ

Trong xử lý đồng bộ, producer có thể block chờ capacity. Trong hệ thống bất đồng bộ, producer có thể nhận tín hiệu demand, future/promise hoặc trạng thái từ chối. Cần tránh block một event loop khi chờ queue.

### 10.4. Backpressure xuyên dịch vụ

Một dịch vụ có thể truyền trạng thái quá tải tới caller qua mã lỗi, quota, retry-after hoặc giới hạn concurrency. Caller cần tôn trọng tín hiệu này thay vì lập tức retry.

## 11. Admission control và giới hạn in-flight

Admission control quyết định công việc nào được phép đi vào hệ thống. Nó có thể từ chối sớm trước khi request chiếm nhiều tài nguyên.

### 11.1. Giới hạn số request đang hoạt động

Một semaphore hoặc permit pool có thể giới hạn số request đồng thời. Khi hết permit, request mới phải chờ có giới hạn hoặc bị từ chối.

### 11.2. Giới hạn theo tenant hoặc loại công việc

Một khách hàng hoặc loại request không nên chiếm toàn bộ năng lực. Có thể áp dụng quota riêng, rate limit hoặc concurrency limit theo tenant/capability.

### 11.3. Ưu tiên theo deadline và giá trị công việc

Nếu request đã quá deadline trước khi bắt đầu, xử lý nó có thể lãng phí tài nguyên. Admission control có thể từ chối công việc không còn cơ hội hoàn tất đúng hạn.

### 11.4. Shed load sớm

Từ chối sớm với phản hồi rõ ràng thường ít tốn tài nguyên hơn nhận request, xếp queue lâu rồi timeout. Điều này cũng giúp caller biết cần giảm tốc hoặc thử lại sau.

## 12. Load shedding: loại bỏ tải có chọn lọc

Load shedding là chủ động bỏ hoặc từ chối một phần công việc khi hệ thống không thể xử lý tất cả mà vẫn giữ chất lượng dịch vụ.

Ví dụ:

- Từ chối request mới khi concurrency đạt giới hạn.
- Bỏ telemetry không thiết yếu khi queue đầy.
- Gộp nhiều refresh cache thành một lần.
- Tắt tính năng gợi ý trong khi giữ thao tác cốt lõi.
- Giảm độ chi tiết của phép tính hoặc kết quả nếu hợp đồng cho phép.

### 12.1. Chọn đúng loại tải để loại bỏ

Ưu tiên giữ công việc cốt lõi, có deadline gần hoặc có giá trị nghiệp vụ cao. Công việc phụ, có thể tái tạo hoặc đã quá hạn có thể được giảm ưu tiên hoặc loại bỏ nếu hợp đồng cho phép.

### 12.2. Không drop âm thầm

Nếu công việc bị loại bỏ, cần phản hồi hoặc ghi nhận rõ theo contract. Với queue bền vững, cần trạng thái dead-letter hoặc failure record để có thể điều tra và xử lý lại.

### 12.3. Shed load theo mức

Có thể giảm dần: tắt tính năng phụ, giảm batch, hạn chế tenant gây burst, rồi mới từ chối rộng hơn. Chính sách phải tránh làm mất fairness hoặc ưu tiên sai.

## 13. Retry storm và khuếch đại tải

Retry giúp vượt qua lỗi tạm thời, nhưng retry không giới hạn có thể làm áp lực tăng nhanh.

### 13.1. Retry tạo thêm arrival

Một request gốc có thể tạo nhiều lần thử. Nếu mỗi client retry ngay khi timeout, arrival rate tới phụ thuộc có thể lớn hơn nhiều so với số thao tác nghiệp vụ ban đầu.

### 13.2. Timeout quá ngắn

Nếu timeout ngắn hơn latency bình thường ở tail, nhiều thao tác vẫn đang được xử lý khi client bắt đầu retry. Request cũ và request mới cùng tồn tại, làm tăng in-flight work.

### 13.3. Backoff và jitter

Exponential backoff làm khoảng chờ tăng theo số lần thử; jitter phân tán thời điểm retry để tránh mọi client cùng thức dậy.

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
retryAt = now + random(0, delay)
~~~

Retry vẫn cần giới hạn số lần, deadline tổng và điều kiện idempotency.

### 13.4. Retry budget

Retry budget giới hạn tỷ lệ hoặc số lần retry so với lưu lượng gốc trong một khoảng thời gian. Khi budget cạn, hệ thống ngừng retry thêm để bảo vệ phụ thuộc và giữ năng lực cho request mới.

### 13.5. Tránh retry ở mọi tầng

Nếu client, gateway, service và thư viện đều tự retry, một request có thể tạo số lần thử nhân lên. Cần xác định tầng chịu trách nhiệm retry và truyền deadline/attempt metadata phù hợp.

## 14. Timeout, cancellation và công việc mồ côi

Timeout giúp giới hạn thời gian chờ, nhưng timeout ở caller không tự động dừng công việc ở phía dưới.

### 14.1. Caller bỏ chờ nhưng worker vẫn chạy

Nếu caller timeout rồi giải phóng context trong khi worker vẫn dùng nó, có thể gây lỗi vòng đời. Nếu worker tiếp tục xử lý mà không còn ai nhận kết quả, tài nguyên bị tiêu tốn cho công việc mồ côi.

### 14.2. Cancellation propagation

Yêu cầu cancellation cần được truyền tới các thao tác con nếu API hỗ trợ. Worker cần kiểm tra cancellation ở điểm an toàn và cleanup tài nguyên sau khi thao tác thực sự kết thúc.

### 14.3. Cancellation không luôn tức thời

Một thao tác blocking hoặc thiết bị không hỗ trợ hủy có thể tiếp tục chạy sau khi cancellation được yêu cầu. Cần giữ tài nguyên tới khi biết thao tác không còn sử dụng chúng.

### 14.4. Deadline propagation

Truyền deadline tổng qua các tầng giúp mỗi phụ thuộc không tự tiêu thụ toàn bộ timeout riêng. Khi deadline hết, không tiếp tục tạo thêm công việc retry vô ích.

## 15. Connection pool và worker pool

Pool giới hạn số tài nguyên có thể dùng đồng thời. Pool quá nhỏ có thể trở thành nút thắt; pool quá lớn có thể làm phụ thuộc phía sau quá tải.

### 15.1. Connection pool

Nếu request giữ connection lâu, pool nhanh chóng cạn. Cần đo thời gian chờ lấy connection, thời gian giữ connection, số connection idle/active và số lần timeout.

### 15.2. Worker pool

Worker pool giới hạn số công việc được thực thi đồng thời. Nếu worker bị block lâu, queue chờ tăng. Tăng số worker có thể giúp với I/O-bound workload trong giới hạn, nhưng có thể làm tăng memory, context switching và tải phụ thuộc.

### 15.3. Pool sizing phải theo dependency capacity

Nếu database chỉ xử lý tốt 100 truy vấn đồng thời, mở 1.000 connection có thể làm database quá tải. Pool nên được thiết kế theo năng lực phụ thuộc và thời gian giữ tài nguyên.

### 15.4. Bulkhead

Tách pool theo phụ thuộc hoặc loại công việc để một nhóm chậm không chiếm toàn bộ worker. Bulkhead cần giới hạn tổng tài nguyên để các pool riêng không cộng lại thành overcommit.

## 16. Fan-out và amplification

Một request đầu vào có thể tạo nhiều lời gọi phụ thuộc. Đây là fan-out. Khi fan-out lớn, tải bên dưới có thể tăng nhanh hơn số request bên ngoài.

Ví dụ, mỗi request gọi 10 dịch vụ và mỗi dịch vụ lại gọi 5 dịch vụ khác. Một request ban đầu có thể tạo ra rất nhiều thao tác nội bộ.

### 16.1. Fan-out làm tăng tail latency

Nếu phản hồi cần chờ tất cả lời gọi song song, xác suất có ít nhất một lời gọi chậm tăng theo số lời gọi. Một phụ thuộc chậm có thể kéo dài toàn bộ request.

### 16.2. Retry nhân với fan-out

Nếu mỗi lời gọi con retry nhiều lần, số thao tác có thể tăng theo cấp số nhân qua các tầng. Cần retry budget và giới hạn fan-out.

### 16.3. Giới hạn concurrency

Không nhất thiết khởi chạy mọi lời gọi con cùng lúc. Có thể giới hạn số request đồng thời, dùng batch hoặc cache, và bỏ các công việc phụ khi deadline không còn đủ.

### 16.4. Tránh fan-out không cần thiết

Gộp truy vấn, cache dữ liệu phù hợp, dùng endpoint tổng hợp hoặc xử lý theo batch có thể giảm số lần gọi phụ thuộc. Tuy nhiên, batch quá lớn có thể tăng latency và memory; cần đo.

## 17. Autoscaling không thay thế backpressure

Autoscaling tăng hoặc giảm số instance/worker dựa trên metric. Nó có thể bổ sung năng lực nhưng thường cần thời gian để khởi tạo, tải cấu hình, warm-up và nhận traffic.

### 17.1. Scaling lag

Khi tải tăng đột ngột, queue có thể tăng nhanh trước khi instance mới sẵn sàng. Bounded queue và admission control vẫn cần thiết để bảo vệ hệ thống trong khoảng trễ đó.

### 17.2. Scale-out có thể làm dependency quá tải

Thêm nhiều instance của service gọi database có thể tạo thêm connection và query, trong khi database không được scale tương ứng. Autoscaling một tầng có thể chuyển nút thắt sang tầng khác.

### 17.3. Metric scale cần phản ánh backlog và năng lực

CPU utilization đơn lẻ có thể không phát hiện worker đang chờ I/O hoặc connection pool bị đầy. Có thể cần queue depth, queue age, in-flight, request latency và dependency saturation.

### 17.4. Scale-in cũng có rủi ro

Giảm instance khi còn backlog hoặc request đang chạy có thể làm công việc bị hủy hoặc chuyển tải đột ngột. Cần drain, readiness và shutdown có kiểm soát.

## 18. Queue age và deadline-aware scheduling

Queue depth chỉ cho biết có bao nhiêu công việc đang chờ. **Queue age** cho biết công việc cũ nhất đã chờ bao lâu. Một queue có 100 item nhưng xử lý nhanh có thể tốt hơn queue có 10 item mà item đầu đã chờ nhiều phút.

### 18.1. Queue age

Đo thời điểm enqueue và thời điểm dispatch bằng clock phù hợp. Queue age tăng liên tục là dấu hiệu năng lực xử lý không theo kịp hoặc một nhóm công việc bị đói.

### 18.2. Deadline-aware scheduling

Nếu công việc có deadline, scheduler có thể ưu tiên công việc gần deadline hoặc từ chối công việc đã không còn cơ hội hoàn tất. Chính sách cần tránh làm các lớp công việc khác bị starvation.

### 18.3. Earliest deadline first

Earliest deadline first (EDF) là một chính sách ưu tiên công việc có deadline gần nhất. EDF có thể hữu ích trong một số workload có deadline rõ, nhưng không tự bảo đảm deadline nếu tổng tải vượt năng lực hoặc thời gian thực thi không được kiểm soát.

### 18.4. Fairness và aging

Nếu chỉ ưu tiên request mới hoặc request quan trọng, công việc cũ/ít ưu tiên có thể không bao giờ chạy. Aging tăng ưu tiên theo thời gian chờ giúp giảm starvation.

## 19. Graceful degradation và bảo vệ chức năng cốt lõi

Khi hệ thống quá tải, có thể giảm chất lượng hoặc tắt chức năng phụ để giữ khả năng phục vụ phần cốt lõi.

Ví dụ:

- Tạm tắt recommendation nhưng vẫn trả dữ liệu chính.
- Giảm tần suất refresh cache.
- Trả kết quả cache có kèm độ mới.
- Giảm kích thước batch.
- Từ chối truy vấn báo cáo nặng trong lúc tải cao.
- Giới hạn upload lớn hoặc tác vụ nền không khẩn cấp.

### 19.1. Phải xác định capability cốt lõi

Không phải tính năng nào cũng có thể tắt. Xác thực, kiểm tra quyền hoặc tính toàn vẹn dữ liệu có thể là điều kiện an toàn bắt buộc. Degradation không được bỏ qua các kiểm tra đó.

### 19.2. Công bố trạng thái suy giảm

Caller cần biết phản hồi có thiếu dữ liệu, dùng cache cũ hoặc bỏ qua một capability hay không. Không nên trả kết quả trông đầy đủ nếu một bước bắt buộc đã thất bại.

### 19.3. Tắt tính năng có kiểm soát

Feature flag hoặc overload policy có thể tắt một capability. Cần tránh thay đổi trạng thái liên tục khi metric dao động quanh ngưỡng; dùng hysteresis và thời gian ổn định.

## 20. Circuit breaker và bulkhead

Hai mẫu này thường được dùng để ngăn lỗi phụ thuộc lan rộng.

### 20.1. Circuit breaker

Circuit breaker theo dõi lỗi hoặc latency của một dependency. Khi vượt ngưỡng, nó tạm ngừng gửi request mới để phụ thuộc có thời gian phục hồi.

~~~text
CLOSED
  |
  | failures exceed threshold
  v
OPEN
  |
  | after cooldown
  v
HALF_OPEN
  | success        | failure
  v                v
CLOSED             OPEN
~~~

Circuit breaker cần ngưỡng, cửa sổ đo, thời gian mở và số probe giới hạn. Nó không thay thế timeout hoặc retry budget.

### 20.2. Bulkhead

Bulkhead tách worker, connection hoặc queue theo dependency/loại công việc. Một dependency chậm không thể chiếm toàn bộ tài nguyên dùng chung.

### 20.3. Kết hợp

Timeout giới hạn thời gian chờ; circuit breaker giảm request tới dependency đang lỗi; bulkhead giới hạn phạm vi tài nguyên; backpressure và admission control giới hạn tải đầu vào. Các cơ chế này bổ trợ nhau.

## 21. Queue bền vững và dead-letter

Một queue có thể lưu công việc trong bộ nhớ hoặc storage bền vững. Queue bền vững giúp công việc tồn tại qua restart nhưng không tự giải quyết giới hạn năng lực.

### 21.1. Durable queue

Durable queue lưu message để có thể phục hồi sau khi consumer hoặc tiến trình dừng. Nó cần quota dung lượng, retention, replication và chính sách khi storage không sẵn sàng.

### 21.2. Backlog bền vững vẫn có thể quá lớn

Nếu producer liên tục nhanh hơn consumer, queue trên disk cũng tăng cho tới khi đầy storage. Durability không thay thế backpressure.

### 21.3. Dead-letter queue

Message lỗi lặp lại hoặc không thể xử lý có thể được chuyển sang dead-letter queue để điều tra. Cần giới hạn dung lượng, lưu nguyên nhân và có quy trình replay an toàn.

### 21.4. Poison message

Một message luôn làm consumer thất bại có thể bị retry vô hạn và chặn các message khác. Cần giới hạn số lần thử, cách ly message và bảo đảm việc replay không tạo tác dụng phụ trùng.

## 22. Recovery: xả backlog sau khi sự cố giảm

Khi dependency phục hồi hoặc tải giảm, hệ thống vẫn cần thời gian để xử lý backlog. Nếu lập tức gửi toàn bộ backlog tới dependency vừa phục hồi, nó có thể quá tải lần nữa.

### 22.1. Controlled drain

Giảm queue theo tốc độ có kiểm soát, giới hạn concurrency và tăng dần tải khi dependency chứng minh hoạt động ổn định.

### 22.2. Ưu tiên công việc còn giá trị

Loại bỏ hoặc đánh dấu hết hạn công việc đã quá deadline; ưu tiên công việc còn có thể hoàn tất đúng hạn. Với dữ liệu phải xử lý đủ, dùng lịch và checkpoint để tiếp tục.

### 22.3. Retry backlog có jitter

Không cho mọi message lỗi được retry cùng lúc. Dùng backoff và phân tán thời điểm thử lại để tránh tạo một burst thứ hai.

### 22.4. Recovery debt

Trong lúc overload, có thể tích lũy công việc nền, retry hoặc cleanup chưa hoàn tất. Sau khi dịch vụ chính phục hồi, phần việc tồn đọng này vẫn tiêu thụ năng lực. Cần theo dõi recovery backlog như một dạng nợ vận hành.

## 23. Đo lường và cảnh báo áp lực tài nguyên

Không nên chỉ cảnh báo khi CPU đạt 100% hoặc queue đã đầy. Cần theo dõi cả xu hướng và các chỉ số liên quan.

| Metric | Ý nghĩa |
| --- | --- |
| **Arrival rate** | Tốc độ request/công việc đi vào |
| **Completion throughput** | Tốc độ công việc hoàn tất |
| **Queue depth** | Số công việc đang chờ |
| **Queue age** | Thời gian công việc cũ nhất đã chờ |
| **In-flight count** | Số công việc đã nhận nhưng chưa kết thúc |
| **Admission rejection** | Tỷ lệ công việc bị từ chối sớm |
| **Latency percentiles** | p50, p95, p99 và maximum |
| **Worker utilization** | Tỷ lệ worker đang bận hoặc bị block |
| **Connection wait/hold time** | Thời gian chờ và giữ connection |
| **Memory/GC/reclaim** | Áp lực bộ nhớ và chi phí thu hồi |
| **Retry rate/budget** | Tải phát sinh do retry |
| **Dependency saturation** | Mức sử dụng và latency ở phụ thuộc |
| **Circuit state** | Circuit breaker đang đóng, mở hay half-open |
| **Drop/dead-letter count** | Công việc bị loại hoặc cách ly |
| **Recovery backlog** | Công việc còn tồn sau sự cố |

### 23.1. Arrival và completion cùng lúc

Nếu arrival tăng trong khi completion giữ nguyên, backlog sẽ tăng. Nếu cả hai cùng tăng nhưng completion tăng chậm hơn, hệ thống vẫn đang tích lũy công việc.

### 23.2. Queue age thường cho tín hiệu deadline tốt hơn depth

Depth tăng có thể là burst ngắn. Queue age tăng liên tục cho biết công việc đang chờ lâu và có thể không còn giá trị khi được xử lý.

### 23.3. Tail latency

Trung bình có thể che các request rất chậm. p95/p99 và maximum giúp phát hiện nhóm request bị queue lâu hoặc bị một dependency chặn.

### 23.4. Correlation và trace

Trace xuyên nhiều thành phần giúp xác định latency phát sinh ở queue nào, worker nào hoặc dependency nào. Cần gắn request/operation ID nhưng tránh dùng ID riêng lẻ làm metric label cardinality cao.

## 24. Quy trình phản ứng khi overload

Khi phát hiện áp lực tăng, có thể thực hiện theo trình tự:

1. **Xác nhận nút thắt:** xác định CPU, memory, worker, connection, storage, network hay dependency nào đang bão hòa.
2. **So sánh arrival và completion:** xác định backlog đang tăng, ổn định hay giảm.
3. **Bảo vệ tài nguyên:** áp dụng bounded queue, concurrency limit và admission control.
4. **Ngăn khuếch đại:** giới hạn retry, truyền deadline, dùng backoff/jitter và dừng retry không an toàn.
5. **Cô lập:** bulkhead hoặc circuit breaker cho dependency bị ảnh hưởng.
6. **Giảm tải có chọn lọc:** tắt capability phụ, shed load hoặc giảm batch nếu contract cho phép.
7. **Phục hồi dependency:** xử lý nguyên nhân gốc, không chỉ tăng queue hoặc worker.
8. **Drain có kiểm soát:** xử lý backlog theo năng lực và ưu tiên công việc còn giá trị.
9. **Xác nhận ổn định:** theo dõi queue age, latency, throughput, error rate và recovery backlog.
10. **Rút kinh nghiệm:** điều chỉnh capacity, quota, autoscaling, retry policy và cảnh báo.

## 25. Ví dụ tổng hợp: dịch vụ web bị chậm database

Một dịch vụ nhận 500 request/giây. Mỗi request cần truy vấn database. Bình thường database xử lý nhanh, nhưng một thay đổi query làm latency tăng từ 20 ms lên 400 ms.

### 25.1. Chuỗi sự kiện

1. Request giữ connection lâu hơn.
2. Connection pool đạt giới hạn.
3. Request mới xếp hàng chờ connection.
4. Worker bị giữ trong lúc chờ.
5. Queue depth và queue age tăng.
6. Caller timeout rồi retry.
7. Database nhận thêm truy vấn từ retry.
8. Database càng chậm, pool càng khó giải phóng.

### 25.2. Vì sao chỉ tăng pool có thể làm tệ hơn?

Nếu database đã bão hòa CPU hoặc I/O, thêm connection làm số truy vấn đồng thời tăng và có thể làm latency cao hơn. Pool phải phù hợp với năng lực database, không chỉ với số request bên ngoài.

### 25.3. Phản ứng

- Giới hạn in-flight request.
- Từ chối sớm hoặc trả trạng thái bận khi pool chạm giới hạn.
- Dừng retry storm bằng retry budget và backoff.
- Dùng circuit breaker nếu dependency tiếp tục lỗi.
- Giảm hoặc tắt tính năng truy vấn phụ.
- Tối ưu query và phục hồi database.
- Drain backlog theo tốc độ database có thể xử lý.

### 25.4. Chỉ số xác nhận

Theo dõi connection wait time, connection hold time, query latency p95/p99, queue age, worker utilization, retry rate và database saturation. Khi các chỉ số giảm bền vững, mới tăng dần lưu lượng.

## 26. Ví dụ tổng hợp: worker xử lý ảnh và queue nền

Một hệ thống nhận file ảnh và đưa tác vụ xử lý vào queue. Mỗi tác vụ có thể giữ buffer lớn và cần CPU.

### 26.1. Vấn đề

Producer nhận upload nhanh hơn worker xử lý. Queue tăng, mỗi item giữ tham chiếu tới file hoặc buffer; memory pressure tăng và GC/reclaim tốn nhiều CPU hơn. Worker thực tế xử lý chậm thêm, làm queue tăng nhanh hơn.

### 26.2. Thiết kế bảo vệ

- Giới hạn queue theo cả số item và tổng byte.
- Giới hạn kích thước upload và số upload đồng thời.
- Đưa payload lớn vào storage, queue chỉ giữ reference an toàn.
- Giới hạn concurrency xử lý ảnh theo CPU và memory budget.
- Áp dụng backpressure hoặc từ chối upload khi queue gần đầy.
- Có deadline, retry budget và dead-letter cho tác vụ lỗi.

### 26.3. Phục hồi

Khi worker phục hồi, tăng concurrency từ từ và theo dõi memory, CPU, queue age. Không chạy dồn toàn bộ backlog nếu làm host tiếp tục thiếu tài nguyên.

## 27. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Queue càng lớn càng chống quá tải tốt.”**  
Queue lớn chỉ trì hoãn thời điểm chạm giới hạn; nó có thể làm latency và memory pressure tăng.

**Nhầm lẫn 2 — “Nếu CPU chưa 100% thì hệ thống chưa quá tải.”**  
Connection, memory, worker, lock, disk hoặc dependency có thể là nút thắt trong khi CPU còn rảnh.

**Nhầm lẫn 3 — “Tăng worker luôn tăng throughput.”**  
Worker thêm có thể làm tăng contention, memory và tải dependency; throughput có thể không tăng hoặc còn giảm.

**Nhầm lẫn 4 — “Timeout sẽ dừng công việc ở server.”**  
Timeout của caller chỉ kết thúc việc chờ theo contract; công việc bên dưới có thể vẫn chạy nếu không có cancellation.

**Nhầm lẫn 5 — “Retry giúp dịch vụ tự phục hồi.”**  
Retry không giới hạn có thể tạo retry storm và làm dependency đang lỗi quá tải hơn.

**Nhầm lẫn 6 — “Autoscaling giải quyết mọi overload.”**  
Scaling có độ trễ và có thể làm dependency phía sau quá tải. Backpressure và admission control vẫn cần thiết.

**Nhầm lẫn 7 — “Queue depth là metric đủ để đánh giá backlog.”**  
Queue age, in-flight, arrival/completion rate và deadline mới cho thấy công việc có còn giá trị và có được xử lý kịp không.

**Nhầm lẫn 8 — “Bounded queue đồng nghĩa không mất công việc.”**  
Khi đầy, hệ thống vẫn cần chính sách chờ, từ chối, drop, coalesce hoặc durable spill.

**Nhầm lẫn 9 — “Backpressure và load shedding là một.”**  
Backpressure làm nguồn giảm tốc; load shedding chủ động loại bỏ một phần công việc.

**Nhầm lẫn 10 — “Một dependency chậm chỉ ảnh hưởng request gọi nó.”**  
Request có thể giữ worker, connection và buffer, làm ảnh hưởng các request không liên quan.

**Nhầm lẫn 11 — “Durable queue không thể đầy.”**  
Queue trên storage vẫn có giới hạn dung lượng và cần quota, retention, backpressure.

**Nhầm lẫn 12 — “Dependency phục hồi là hệ thống lập tức ổn định.”**  
Backlog, retry và cleanup còn tồn có thể tạo recovery debt; cần drain có kiểm soát.

## 28. Tự kiểm tra kiến thức

### Tình huống A: arrival lớn hơn completion

Một consumer hoàn tất 80 job/giây nhưng producer gửi 120 job/giây trong thời gian dài. Điều gì xảy ra nếu queue không giới hạn?

**Gợi ý:** backlog tăng trung bình khoảng 40 job/giây trong điều kiện đơn giản; cuối cùng một giới hạn tài nguyên khác có thể bị chạm.

### Tình huống B: CPU còn rảnh

CPU chỉ dùng 40% nhưng request vẫn chậm và worker pool đầy. Nên kiểm tra gì?

**Gợi ý:** connection pool, I/O wait, lock contention, queue age, dependency latency và worker đang block ở đâu.

### Tình huống C: Little's Law

Throughput trung bình là 100 request/giây và thời gian trung bình trong hệ thống là 0,5 giây. Số request trung bình in-flight xấp xỉ bao nhiêu?

**Gợi ý:** \(L = \lambda W = 100 \times 0.5 = 50\) request, nếu đo cùng ranh giới trong điều kiện ổn định.

### Tình huống D: queue đầy

Một queue trong bộ nhớ đạt capacity. Producer vẫn gửi thêm. Những chính sách nào có thể dùng?

**Gợi ý:** block/chờ có giới hạn, trả trạng thái bận, shed/drop, coalesce hoặc chuyển sang durable queue nếu contract hỗ trợ.

### Tình huống E: retry storm

Một phụ thuộc timeout và hàng nghìn client retry ngay lập tức. Điều gì giúp giảm khuếch đại?

**Gợi ý:** exponential backoff, jitter, retry budget, deadline tổng, circuit breaker và admission control.

### Tình huống F: autoscaling

Hệ thống thêm instance nhưng database latency tiếp tục tăng. Vì sao?

**Gợi ý:** mỗi instance mới có thể tạo thêm connection và query; nút thắt nằm ở database nên scale-out tầng gọi làm tăng tải phía sau.

### Tình huống G: worker xử lý ảnh

Queue có 500 item nhưng mỗi item giữ buffer 20 MB. Chỉ giới hạn số item có đủ không?

**Gợi ý:** không. Cần giới hạn tổng byte, kích thước upload, số tác vụ đồng thời và tránh giữ payload lớn trong queue.

### Tình huống H: dependency vừa phục hồi

Một queue bền vững có backlog lớn sau sự cố. Có nên phát lại toàn bộ message đồng thời?

**Gợi ý:** không. Drain có kiểm soát, backoff/jitter và tăng dần concurrency theo năng lực dependency.

## 29. Ghi nhớ cốt lõi

**Áp lực tài nguyên lan truyền khi công việc đến nhanh hơn khả năng hoàn tất, làm backlog và thời gian giữ tài nguyên tăng, rồi giảm thêm năng lực xử lý hữu ích.**

- So sánh arrival rate với completion throughput để nhận diện backlog tăng.
- Utilization gần giới hạn làm hệ thống thiếu headroom và nhạy với burst.
- Little's Law liên hệ số công việc trung bình, throughput và thời gian trong hệ thống.
- Queue vô hạn có thể biến overload thành latency và memory pressure.
- CPU không phải tài nguyên duy nhất; worker, connection, memory, storage, network và lock đều có thể là nút thắt.
- Bounded queue, backpressure, admission control và load shedding giúp bảo vệ hệ thống.
- Retry storm, timeout quá ngắn và fan-out lớn có thể khuếch đại tải.
- Autoscaling có độ trễ và không thay thế kiểm soát tải; scale một tầng có thể làm tầng phụ thuộc quá tải.
- Queue age, in-flight và tail latency giúp đánh giá backlog tốt hơn một con số queue depth.
- Circuit breaker và bulkhead cô lập dependency; cancellation và deadline giúp giới hạn công việc không còn giá trị.
- Sau sự cố, backlog cần được drain có kiểm soát để tránh một đợt quá tải thứ hai.
- Theo dõi arrival, completion, queue, resource saturation và dependency health giúp phát hiện cascade sớm.

Một runtime và hệ thống phần mềm bền vững cần kiểm soát lượng công việc được nhận, giới hạn tài nguyên bị giữ và phục hồi theo năng lực thực tế. Mục tiêu không chỉ là tiếp tục nhận request mà là duy trì thông lượng hữu ích, latency có thể dự đoán và phạm vi lỗi được cô lập. Đây là nguyên tắc của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
