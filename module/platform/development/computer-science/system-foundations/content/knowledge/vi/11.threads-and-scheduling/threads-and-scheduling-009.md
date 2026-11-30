# Ưu tiên thời gian thực, hạn chót và giới hạn bảo đảm

## 1. Hệ thống thời gian thực là gì?

Trong một hệ thống thông thường, kết quả đúng nhưng đến chậm đôi khi vẫn còn hữu ích. Trong hệ thống thời gian thực (real-time system), tính đúng đắn còn phụ thuộc vào thời điểm kết quả được tạo ra. Một bộ điều khiển phanh phải phản ứng trước khi xe đi thêm một khoảng nguy hiểm; một bộ điều khiển công nghiệp phải cập nhật đầu ra trong chu kỳ đã định; một bộ giải mã âm thanh phải xử lý mẫu trước khi bộ đệm phát cạn.

**Real-time không có nghĩa là chạy nhanh nhất có thể.** Nó có nghĩa là hệ thống phải đáp ứng yêu cầu thời gian đã xác định, trong điều kiện tải và lỗi được mô hình hóa. Một thuật toán mất 2 ms ổn định có thể phù hợp hơn thuật toán thường mất 0,2 ms nhưng thỉnh thoảng mất 100 ms.

Một thiết kế thời gian thực cần trả lời:

- Công việc nào phải hoàn thành?
- Khi nào công việc được phát hành?
- Công việc có bao nhiêu thời gian CPU tối đa?
- Hạn chót là thời điểm nào?
- Những công việc nào có thể ngắt hoặc trì hoãn công việc khác?
- Hệ thống bảo đảm điều gì và dựa trên giả định nào?

Trong môn **Computer Science System Foundations**, chủ đề này nối luồng, tiến trình, bộ lập lịch, ngắt, đồng hồ, đồng bộ, bộ nhớ và kiến trúc CPU với các yêu cầu của hệ thống điều khiển và dịch vụ có giới hạn thời gian.

## 2. Deadline là gì?

**Deadline (hạn chót)** là thời điểm muộn nhất mà một công việc cần hoàn thành để kết quả còn đáp ứng yêu cầu.

Cần phân biệt ba mốc:

- **Release time:** thời điểm công việc trở nên sẵn sàng để thực thi.
- **Start time:** thời điểm CPU bắt đầu thực thi công việc.
- **Completion time:** thời điểm công việc hoàn thành.

Nếu công việc được phát hành tại thời điểm \(r_i\), có deadline tương đối \(D_i\), thì deadline tuyệt đối là:

\[
d_i = r_i + D_i
\]

Thời gian phản hồi (response time) là khoảng từ lúc phát hành đến lúc hoàn thành:

\[
R_i = f_i - r_i
\]

Trong đó \(f_i\) là completion time. Công việc đáp ứng deadline nếu:

\[
R_i \le D_i
\]

Một công việc có thể bắt đầu đúng lúc nhưng vẫn trễ hạn nếu bị ngắt quá lâu hoặc phải chờ khóa. Vì vậy, chỉ đo thời gian CPU thực thi chưa đủ; cần đo cả thời gian chờ và thời gian bị preempt.

## 3. Hard, firm và soft real-time

Không phải mọi deadline đều có cùng hậu quả khi bị bỏ lỡ.

| Loại | Ý nghĩa khi trễ hạn | Ví dụ |
|---|---|---|
| Hard real-time | Bỏ lỡ deadline được xem là lỗi hệ thống có thể gây hậu quả nghiêm trọng | Điều khiển bay, bảo vệ máy công nghiệp, kích hoạt túi khí |
| Firm real-time | Kết quả đến sau deadline không còn giá trị; một số lần trễ có thể được chấp nhận trong mô hình hệ thống | Bản tin cảm biến cho một chu kỳ điều khiển, kết quả đấu giá theo vòng |
| Soft real-time | Trễ hạn làm giảm chất lượng nhưng kết quả vẫn có thể sử dụng | Phát video, hội nghị trực tuyến, giao diện tương tác |

Ranh giới phụ thuộc ứng dụng và hazard analysis. Một hệ thống video có thể có yêu cầu deadline nghiêm ngặt cho từng khung hình để tránh giật, nhưng việc bỏ lỡ một khung hình thường không gây hậu quả như trễ một lệnh điều khiển máy móc.

Không nên gọi hệ thống là hard real-time chỉ vì nó dùng thread ưu tiên cao hoặc có thời gian phản hồi trung bình thấp. Hard real-time đòi hỏi lập luận về giới hạn thời gian trong các điều kiện đã xác định.

## 4. Độ trễ, jitter và tính dự đoán được

Các đại lượng thường gặp:

- **Latency:** thời gian từ sự kiện đầu vào đến phản hồi.
- **Execution time:** thời gian CPU thực sự thực thi một công việc.
- **Response time:** thời gian từ release đến completion, bao gồm cả thời gian chờ.
- **Jitter:** độ biến thiên thời điểm phát hành, bắt đầu hoặc hoàn thành giữa các chu kỳ.
- **Deadline miss:** công việc hoàn thành sau hạn chót.
- **Throughput:** số công việc hoàn thành trong một đơn vị thời gian.

Ví dụ, một tác vụ cảm biến chạy mỗi 10 ms. Nếu các lần chạy bắt đầu ở 0, 10, 20, 30 ms thì jitter phát hành gần 0. Nếu các lần chạy bắt đầu ở 0, 11, 19, 32 ms thì thời điểm bắt đầu biến động, dù mỗi lần vẫn có thể hoàn thành nhanh.

Jitter có thể đến từ timer, ngắt, bộ lập lịch, tranh chấp bus, cache miss, khóa, garbage collection hoặc hoạt động của thiết bị. Một hệ thống cần kiểm soát jitter phải xem toàn bộ đường đi từ sự kiện đến phản hồi.

## 5. Mô hình tác vụ thời gian thực

Một tác vụ thường được mô tả bằng các tham số:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(C_i\) | Thời gian thực thi CPU tối đa được giả định hoặc chứng minh cho tác vụ i |
| \(T_i\) | Chu kỳ hoặc khoảng cách tối thiểu giữa hai lần phát hành |
| \(D_i\) | Deadline tương đối |
| \(r_i\) | Release time của một job |
| \(d_i\) | Deadline tuyệt đối của job |
| \(J_i\) | Release jitter hoặc độ biến thiên phát hành, nếu mô hình có xét |
| \(B_i\) | Thời gian blocking tối đa do tài nguyên dùng chung |
| \(R_i\) | Response time cần phân tích |

Một **task** có thể phát hành nhiều **job**. Ví dụ, task đọc cảm biến chạy mỗi 10 ms là một task; mỗi lần đọc và xử lý dữ liệu là một job.

Các loại tác vụ:

- **Periodic:** phát hành theo chu kỳ cố định.
- **Sporadic:** phát hành không đều nhưng có khoảng cách tối thiểu giữa hai lần phát hành.
- **Aperiodic:** phát hành không theo chu kỳ và không nhất thiết có giới hạn khoảng cách tối thiểu.

Mô hình sporadic hữu ích để phân tích sự kiện bất thường nhưng vẫn có giới hạn tốc độ đến, chẳng hạn gói mạng hoặc cảnh báo cảm biến.

## 6. Deadline và period không nhất thiết bằng nhau

Ba trường hợp quan trọng:

- **Implicit deadline:** \(D_i = T_i\). Deadline của mỗi job trùng thời điểm phát hành job kế tiếp.
- **Constrained deadline:** \(D_i \le T_i\). Deadline không vượt chu kỳ.
- **Arbitrary deadline:** \(D_i\) có thể lớn hơn \(T_i\). Nhiều job của cùng task có thể cùng tồn tại trước khi job cũ hoàn thành.

Không nên mặc định một task chạy mỗi 20 ms thì luôn có deadline 20 ms. Một vòng điều khiển có thể phát hành mỗi 20 ms nhưng cần hoàn thành trong 8 ms để dành thời gian cho giao tiếp và cập nhật actuator.

Ngược lại, một tác vụ nền có thể có deadline dài hơn chu kỳ phát hành nếu ứng dụng cho phép các job chồng lấn. Khi phân tích, phải dùng deadline thực tế chứ không suy ra từ tên hoặc tần suất.

## 7. WCET: thời gian thực thi tệ nhất

**Worst-Case Execution Time (WCET)** là giới hạn trên của thời gian CPU mà một công việc cần trong mô hình phần cứng, phần mềm và môi trường đã xác định.

WCET khác với:

- Thời gian trung bình.
- Thời gian đo được trong một lần chạy.
- Percentile p99 của latency.
- Thời gian chạy trong môi trường phát triển.

Một chương trình đo 1 ms trong 10.000 lần thử không chứng minh WCET bằng 1 ms. Có thể tồn tại nhánh hiếm, cache miss, tranh chấp bộ nhớ, ngắt hoặc dữ liệu đầu vào khiến lần chạy tiếp theo lâu hơn.

Các cách ước lượng và phân tích WCET:

- Phân tích tĩnh mã máy và đường đi điều khiển.
- Đo trên nền tảng đích với tập đầu vào đại diện và tình huống bất lợi.
- Phân tích cache, pipeline, branch prediction và bộ nhớ.
- Tính phần overhead của ngắt, context switch và kernel.
- Kết hợp phân tích và đo đạc có kiểm soát.

Trên CPU hiện đại, WCET khó xác định vì nhiều cơ chế tối ưu làm thời gian biến động. Hệ thống cần xác định rõ mô hình phần cứng, cấu hình cache, DMA, bus và mức nhiễu được phép.

## 8. Vì sao thời gian trung bình không tạo ra bảo đảm?

Giả sử một job thường chạy 2 ms và deadline là 5 ms. Nếu thỉnh thoảng job mất 8 ms do page fault hoặc khóa bị giữ lâu, hệ thống vẫn có deadline miss dù trung bình rất thấp.

Một percentile như p99 mô tả phân phối quan sát được trong một tập mẫu. Nó không phải giới hạn cứng: 1% trường hợp có thể chậm hơn p99 và workload tương lai có thể khác dữ liệu đo.

Với soft real-time, percentile và tỷ lệ deadline miss có thể là chỉ số SLO hữu ích. Với hard real-time, cần giới hạn WCET, blocking, jitter và interference để chứng minh response time không vượt deadline trong mô hình đã chọn.

## 9. Bộ lập lịch ưu tiên cố định và ưu tiên động

Hai họ thuật toán phổ biến:

- **Fixed-priority scheduling:** mỗi task có mức ưu tiên cố định. Bộ lập lịch chọn task sẵn sàng có ưu tiên cao nhất.
- **Dynamic-priority scheduling:** mức ưu tiên của job có thể thay đổi theo deadline hoặc trạng thái hiện tại.

Với lập lịch preemptive, một task ưu tiên cao có thể ngắt task ưu tiên thấp đang chạy. Điều này giúp phản ứng nhanh với công việc khẩn cấp nhưng có thể khiến task thấp bị đói tài nguyên (starvation).

Ưu tiên chỉ quyết định ai được chạy trước trong số các task sẵn sàng. Nó không tự bảo đảm deadline: task ưu tiên cao vẫn có thể trễ nếu WCET quá lớn, release dồn dập, bị blocking hoặc hệ thống quá tải.

## 10. Rate Monotonic (RM)

**Rate Monotonic (RM)** là thuật toán fixed-priority phổ biến cho các task periodic. Task có chu kỳ ngắn hơn được gán ưu tiên cao hơn.

Ví dụ:

| Task | Chu kỳ | WCET | Ưu tiên RM |
|---|---:|---:|---|
| A | 5 ms | 1 ms | Cao nhất |
| B | 10 ms | 2 ms | Trung bình |
| C | 20 ms | 3 ms | Thấp nhất |

Ý tưởng: task có chu kỳ ngắn cần được phục vụ thường xuyên hơn. RM có tính tối ưu trong lớp fixed-priority preemptive cho các task độc lập với implicit deadlines và các giả định chuẩn.

RM không tự động tối ưu cho mọi mô hình. Khi deadline tương đối khác period, có blocking, release jitter, tài nguyên chia sẻ hoặc overhead đáng kể, cần phân tích phù hợp thay vì chỉ sắp xếp theo chu kỳ.

## 11. Deadline Monotonic (DM)

**Deadline Monotonic (DM)** là fixed-priority scheduling gán ưu tiên cao hơn cho task có deadline tương đối ngắn hơn.

Nếu mọi task có \(D_i = T_i\), thứ tự DM trùng với RM. Khi deadline ngắn hơn period, DM thường phản ánh mức khẩn cấp tốt hơn RM.

Trong mô hình preemptive với task độc lập và constrained deadlines, DM là lựa chọn tối ưu trong lớp fixed-priority theo các giả định kinh điển. Điều đó không có nghĩa DM luôn cho lịch khả thi nếu tải quá cao hoặc hệ thống có blocking không được kiểm soát.

## 12. Earliest Deadline First (EDF)

**Earliest Deadline First (EDF)** là thuật toán dynamic-priority: job có absolute deadline gần nhất được ưu tiên chạy trước.

~~~mermaid
flowchart TD
    A["Các job sẵn sàng"]
    B["So sánh absolute deadline"]
    C["Chọn job có deadline sớm nhất"]
    D["Chạy job được chọn"]
    E["Có job mới hoặc job hoàn tất?"]
    A --> B --> C --> D --> E
    E -->|Có thay đổi| A
    E -->|Không| D
~~~

EDF có thể tận dụng CPU tốt trên một bộ xử lý hơn RM trong mô hình lý tưởng. Với task độc lập, preemptive, implicit deadlines trên một CPU và bỏ qua overhead, điều kiện tổng utilization không vượt 1 là điều kiện cần và đủ cho khả năng lập lịch EDF.

Khi có blocking, interrupt, kernel overhead, non-preemptive section hoặc nhiều CPU, điều kiện đơn giản đó không đủ để chứng minh deadline.

## 13. Utilization và giới hạn Liu-Layland

Với tập task periodic, utilization là phần năng lực CPU được yêu cầu theo thời gian:

\[
U = \sum_{i=1}^{n}\frac{C_i}{T_i}
\]

Ví dụ task cần 1 ms mỗi 5 ms sử dụng 20% CPU theo mô hình lý tưởng.

Với EDF trên một CPU, task độc lập, preemptive và implicit deadlines, điều kiện:

\[
U \le 1
\]

là điều kiện khả thi trong mô hình chuẩn.

Với RM, trong mô hình một CPU, task periodic độc lập, preemptive và implicit deadlines, một điều kiện đủ nổi tiếng là giới hạn Liu-Layland:

\[
U \le n(2^{1/n}-1)
\]

Khi số task tăng, giới hạn đủ này tiến gần:

\[
\ln 2 \approx 0.693
\]

Đây là điều kiện đủ, không phải điều kiện cần. Nếu utilization lớn hơn giới hạn, chưa thể kết luận task chắc chắn không lập lịch được; cần dùng phân tích response time hoặc kiểm tra chính xác hơn. Nếu utilization nhỏ hơn giới hạn nhưng mô hình bỏ qua overhead thực tế, vẫn chưa chứng minh được deadline trong triển khai.

## 14. Ví dụ tính utilization

Có ba task độc lập:

| Task | \(C_i\) | \(T_i\) | \(C_i/T_i\) |
|---|---:|---:|---:|
| A | 1 ms | 4 ms | 0,25 |
| B | 2 ms | 5 ms | 0,40 |
| C | 2 ms | 10 ms | 0,20 |
| Tổng | | | **0,85** |

Với EDF và implicit deadlines, \(U=0,85 \le 1\), nên tập task đáp ứng điều kiện utilization trong mô hình một CPU lý tưởng.

Với RM, giới hạn Liu-Layland cho ba task xấp xỉ 0,78. Vì 0,85 lớn hơn giới hạn đủ này, phép kiểm tra đơn giản chưa thể kết luận. Ta cần phân tích response time cho từng task. Phần tiếp theo thực hiện phép kiểm tra đó.

## 15. Response-time analysis cho fixed priority

Với một CPU, task preemptive fixed-priority độc lập, periodic hoặc sporadic có minimum inter-arrival time, constrained deadlines (\(D_i \le T_i\)), không có release jitter và không có self-suspension, response time của task i có thể được tính lặp. Công thức cơ bản dưới đây giả định không có blocking:

\[
R_i^{(k+1)} = C_i +
\sum_{j \in hp(i)}
\left\lceil \frac{R_i^{(k)}}{T_j}\right\rceil C_j
\]

Trong đó \(hp(i)\) là tập task có ưu tiên cao hơn task i. Số hạng trần biểu diễn số lần task ưu tiên cao hơn có thể phát hành và chiếm CPU trong cửa sổ response time.

Bắt đầu với \(R_i^{(0)}=C_i\), lặp cho tới khi:

- Giá trị hội tụ: đạt response-time fixed point.
- Giá trị vượt deadline: task không đạt điều kiện kiểm tra.
- Giá trị tăng không giới hạn hoặc vượt giới hạn phân tích: không thể chứng minh khả thi bằng mô hình này.

Nếu có blocking tối đa \(B_i\), công thức cơ bản trở thành:

\[
R_i = C_i + B_i +
\sum_{j \in hp(i)}
\left\lceil \frac{R_i}{T_j}\right\rceil C_j
\]

Công thức này là mô hình phân tích có giả định. Khi có release jitter, self-suspension, non-preemptive region hoặc overhead phức tạp, cần dùng mô hình mở rộng thích hợp.

## 16. Ví dụ response-time analysis cho ba task

Dùng tập task ở trên và gán ưu tiên RM: A cao nhất, B tiếp theo, C thấp nhất. Bỏ qua blocking và overhead để minh họa.

- Task A: \(C_A=1\), không có task ưu tiên cao hơn nên \(R_A=1\) ms. Deadline 4 ms: đạt.
- Task B: \(C_B=2\), bị A gây nhiễu.

\[
R_B = 2 + \left\lceil \frac{R_B}{4}\right\rceil 1
\]

Bắt đầu 2: giá trị tiếp theo là 3; lặp lại vẫn là 3. Vậy \(R_B=3\) ms, nhỏ hơn deadline 5 ms.

- Task C: bị A và B gây nhiễu.

\[
R_C = 2 +
\left\lceil \frac{R_C}{4}\right\rceil 1 +
\left\lceil \frac{R_C}{5}\right\rceil 2
\]

Các vòng lặp:

| Lần | Giá trị trước | Giá trị mới |
|---|---:|---:|
| 1 | 2 | 5 |
| 2 | 5 | 6 |
| 3 | 6 | 8 |
| 4 | 8 | 8 |

Kết quả hội tụ \(R_C=8\) ms, nhỏ hơn deadline 10 ms. Tập task đạt phép kiểm tra response time theo mô hình đang dùng.

Trong hệ thống thực, cần cộng blocking, interrupt và scheduler overhead; các giá trị WCET cũng phải có căn cứ. Kết quả minh họa không phải bảo đảm cho một chương trình bất kỳ.

## 17. Priority inversion là gì?

**Priority inversion (đảo ngược ưu tiên)** xảy ra khi task ưu tiên cao phải chờ tài nguyên do task ưu tiên thấp đang giữ.

Ví dụ:

1. Task L (ưu tiên thấp) khóa mutex M.
2. Task H (ưu tiên cao) cần M và bị block.
3. Task M (ưu tiên trung bình) trở nên runnable và preempt L.
4. L không thể chạy để nhả M; H tiếp tục chờ M.

Task trung bình không cần dùng mutex vẫn có thể làm task cao chờ lâu hơn. Nếu task M liên tục chiếm CPU, thời gian H chờ có thể không có giới hạn hữu ích.

~~~mermaid
sequenceDiagram
    participant L as Task L (thấp)
    participant M as Task M (trung bình)
    participant H as Task H (cao)
    L->>L: Lock mutex M
    H->>L: Cần mutex M
    Note over H: H bị block
    M->>M: Preempt L và chạy
    Note over L,H: L chưa thể nhả mutex
    M-->>L: Kết thúc hoặc bị ngắt
    L->>L: Unlock mutex M
    L-->>H: Mutex được giải phóng
    H->>H: Tiếp tục công việc
~~~

Priority inversion có thể làm hỏng phân tích deadline dù tổng utilization thấp. Cần giới hạn critical section và dùng giao thức quản lý ưu tiên phù hợp.

## 18. Priority inheritance và priority ceiling

Hai giao thức thường dùng để giảm priority inversion:

- **Priority Inheritance Protocol (PIP):** khi task ưu tiên cao bị block bởi mutex do task thấp giữ, task giữ mutex tạm thời được nâng lên mức ưu tiên của task đang chờ cao nhất. Khi nhả mutex, ưu tiên gốc được khôi phục theo quy tắc.
- **Priority Ceiling Protocol (PCP):** tài nguyên có mức priority ceiling; giao thức kiểm soát việc khóa để giới hạn blocking và ngăn một số dạng deadlock/chain blocking theo mô hình.

Priority inheritance không làm critical section biến mất; nó giúp task đang giữ khóa được chạy để nhả khóa. Nếu task giữ khóa tự chờ I/O vô hạn hoặc bị treo, inheritance không thể bảo đảm deadline.

Thiết kế nên:

- Giữ critical section ngắn.
- Không thực hiện I/O không giới hạn khi giữ mutex.
- Tránh khóa lồng nhau hoặc xác định thứ tự khóa.
- Chọn mutex hỗ trợ priority inheritance/ceiling khi nền tảng cung cấp và yêu cầu cần.
- Tính blocking vào response-time analysis.

## 19. Preemption, non-preemptive section và interrupt

**Preemption** cho phép scheduler tạm dừng task đang chạy để chạy task có ưu tiên cao hơn. Nó giúp giảm response time của công việc khẩn cấp, nhưng có chi phí:

- Context switch.
- Lưu và khôi phục trạng thái CPU.
- Ảnh hưởng cache và TLB.
- Đồng bộ với kernel hoặc thiết bị.
- Thời gian scheduler quyết định task tiếp theo.

Một đoạn **non-preemptive** không thể bị ngắt bởi task khác trong khoảng thời gian nhất định. Nếu đoạn này dài, task ưu tiên cao có thể bị chặn dù CPU không bận bởi task có ưu tiên cao hơn.

Interrupt handler cũng tiêu thụ thời gian CPU và có thể làm trễ task. Nhiều hệ thống tách phần xử lý ngắt tối thiểu khỏi phần xử lý deferred/threaded để giữ thời gian interrupt ngắn và có thể lập lịch phần việc còn lại.

Trong phân tích deadline, không được coi interrupt và context switch là miễn phí.

## 20. Tác vụ periodic, sporadic và aperiodic

Cách phát hành task ảnh hưởng tới khả năng dự đoán tải:

- **Periodic task:** phát hành theo chu kỳ; dễ mô hình hóa bằng \(C_i,T_i,D_i\).
- **Sporadic task:** sự kiện đến không đều nhưng có minimum inter-arrival time; có thể phân tích như một nguồn tải bị giới hạn.
- **Aperiodic task:** đến tùy ý; nếu không có giới hạn tốc độ hoặc ngân sách, khó đưa ra bảo đảm cho các task khác.

Một hệ thống có thể dùng server hoặc budget để xử lý công việc aperiodic mà không làm ảnh hưởng không kiểm soát đến task periodic:

- **Polling server:** dành ngân sách định kỳ để phục vụ công việc bất đồng bộ.
- **Deferrable server:** giữ ngân sách để dùng khi có request trong một cửa sổ theo chính sách.
- **Sporadic server:** bổ sung lại ngân sách theo quy tắc nhằm giới hạn interference.

Các server này cần phân tích theo thuật toán và quy tắc replenishment cụ thể. Tên gọi không tự bảo đảm tính khả thi.

## 21. Admission control và kiểm soát quá tải

**Admission control** quyết định có nhận thêm task hoặc workload mới hay không dựa trên năng lực còn lại và điều kiện lập lịch.

Quy trình khái quát:

1. Nhận mô tả task: WCET, period/minimum inter-arrival, deadline, blocking và tài nguyên.
2. Chạy phép kiểm tra schedulability theo chính sách đang dùng.
3. Nếu tập task vẫn đạt điều kiện, chấp nhận task.
4. Nếu không, từ chối, trì hoãn hoặc chuyển sang mức dịch vụ khác.

Không nên nhận vô hạn task rồi hy vọng scheduler ưu tiên sẽ giải quyết. Khi tổng tải vượt khả năng CPU, ít nhất một số deadline sẽ bị trễ.

Với soft real-time, hệ thống có thể giảm chất lượng có kiểm soát: giảm độ phân giải, bỏ frame cũ, giảm tần suất cập nhật hoặc hạ mức công việc nền. Với hard real-time, cần chính sách quá tải được thiết kế trước và trạng thái an toàn phù hợp.

## 22. Deadline miss và hành vi khi quá tải

Khi một job không thể hoàn thành đúng hạn, hệ thống cần xác định cách xử lý:

- Bỏ kết quả nếu đã hết giá trị.
- Hoàn thành muộn và ghi nhận chất lượng giảm.
- Dùng kết quả cũ nếu chính sách cho phép.
- Chuyển sang chế độ suy giảm.
- Kích hoạt cảnh báo hoặc safe state.
- Từ chối job mới để bảo vệ các job đã nhận.

Không phải mọi job trễ đều cần tiếp tục chạy. Trong firm real-time, kết quả muộn có thể gây thêm tải nhưng không còn giá trị. Hệ thống nên hủy hoặc bỏ công việc hết hạn khi an toàn.

Cần tránh để backlog tăng vô hạn: job cũ tiếp tục chiếm CPU trong khi job mới có deadline gần hơn. Queue cần giới hạn, deadline-aware dropping và backpressure.

## 23. End-to-end deadline và ngân sách từng giai đoạn

Một thao tác có thể đi qua nhiều giai đoạn:

~~~text
Nhận sự kiện
  -> lập lịch
  -> xử lý dữ liệu
  -> giao tiếp thiết bị
  -> cập nhật đầu ra
~~~

Nếu deadline đầu-cuối là 20 ms, không thể cấp 20 ms cho mỗi giai đoạn. Cần chia ngân sách:

\[
D_{\text{end-to-end}} \ge
D_1 + D_2 + \cdots + D_n + D_{\text{margin}}
\]

Trong đó mỗi giai đoạn có ngân sách riêng và phần margin dành cho jitter, giao tiếp hoặc biến động được mô hình hóa.

Nếu các giai đoạn chạy song song, thời gian đầu-cuối không đơn giản là tổng mọi thời lượng; phải xét critical path và các phụ thuộc. Với pipeline, cần phân biệt latency của một item với throughput của cả pipeline.

## 24. Đồng hồ và timer trong hệ thống thời gian thực

Task periodic thường cần được đánh thức theo timer. Dùng sleep tương đối sau khi xử lý xong có thể gây drift:

~~~text
sleep(period)
do_work()
sleep(period)
do_work()
~~~

Nếu do_work mất thời gian biến động, chu kỳ thực tế sẽ dài hơn period và sai lệch tích lũy.

Một cách thường tốt hơn là dùng lịch thời điểm tuyệt đối theo monotonic clock:

~~~c
struct timespec next;
clock_gettime(CLOCK_MONOTONIC, &next);

for (;;) {
    do_work();

    next = add_duration(next, period);
    clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL);
}
~~~

Đây là pseudocode C rút gọn; hàm add_duration cần xử lý carry của nanosecond và kiểm tra lỗi. Nếu job đã chạy quá thời điểm kế tiếp, chương trình cần chính sách catch-up, bỏ chu kỳ hay báo deadline miss rõ ràng.

CLOCK_MONOTONIC phù hợp để đo khoảng thời gian vì không nhảy theo chỉnh giờ lịch. Đồng hồ realtime wall-clock có thể bị điều chỉnh bởi NTP hoặc người quản trị, nên không nên dùng trực tiếp cho deadline cục bộ.

## 25. Scheduling trong Linux: các policy phổ biến

Linux cung cấp nhiều scheduling policy. Các chi tiết phụ thuộc kernel, cấu hình và quyền của tiến trình.

| Policy | Cách hoạt động khái quát | Trường hợp thường gặp |
|---|---|---|
| SCHED_OTHER | Lập lịch công bằng cho tác vụ thông thường | Ứng dụng desktop/server thông thường |
| SCHED_BATCH | Tác vụ batch ít cần tương tác | Công việc nền thiên về throughput |
| SCHED_IDLE | Mức ưu tiên rất thấp | Công việc chỉ chạy khi CPU rảnh |
| SCHED_FIFO | Real-time fixed priority; task runnable có ưu tiên cao hơn có thể chiếm CPU cho đến khi block/yield/bị task cao hơn preempt | Tác vụ RT có hành vi được kiểm soát |
| SCHED_RR | Tương tự FIFO nhưng task cùng mức ưu tiên chia CPU theo quantum | Nhiều task RT cùng priority |
| SCHED_DEADLINE | Deadline scheduling theo runtime, deadline và period với cơ chế CBS | Workload cần budget/deadline được khai báo |

SCHED_FIFO không tự ngắt task chỉ vì task đã chạy lâu; một task ưu tiên cao chạy vòng lặp không block có thể làm đói task khác. SCHED_RR thêm quantum giữa các task cùng priority, nhưng vẫn cần thiết kế tải và blocking cẩn thận.

## 26. SCHED_DEADLINE và runtime/deadline/period

Linux SCHED_DEADLINE dùng ba tham số chính:

- **Runtime:** ngân sách CPU mà task được cấp trong mỗi chu kỳ.
- **Deadline:** khoảng thời gian tương đối mà ngân sách cần được sử dụng xong.
- **Period:** khoảng cách giữa các lần bổ sung ngân sách.

Thông thường cần bảo đảm:

\[
0 < Runtime \le Deadline \le Period
\]

Kernel dùng Constant Bandwidth Server (CBS) để quản lý ngân sách và hạn chế mức CPU mà task có thể tiêu thụ theo thời gian. Khi runtime đã dùng hết, task có thể bị throttling cho đến lần replenishment tiếp theo theo quy tắc CBS. Admission control kiểm tra khả năng tiếp nhận task theo giới hạn hệ thống.

SCHED_DEADLINE không biến chương trình thành hard real-time tự động. WCET phải phù hợp runtime; công việc phải có hành vi blocking và release được kiểm soát; kernel, driver, firmware, IRQ và phần cứng vẫn có thể tạo độ trễ. Cấu hình sai hoặc yêu cầu quyền không phù hợp có thể khiến thao tác thiết lập policy thất bại.

## 27. Giới hạn bảo đảm trên Linux và hệ điều hành đa dụng

Một hệ điều hành đa dụng có thể cung cấp cơ chế real-time nhưng vẫn không bảo đảm mọi đường đi có giới hạn cứng trong mọi cấu hình.

Các nguồn jitter và latency gồm:

- Interrupt và firmware/SMI.
- Driver không preemptible hoặc giữ lock lâu.
- Page fault và cấp phát bộ nhớ.
- Cache miss, TLB miss và tranh chấp RAM.
- Nhiệt độ, frequency scaling và power management.
- DMA, bus contention và thiết bị chậm.
- Scheduler tick, timer resolution và kernel configuration.
- Container/cgroup quota và CPU throttling.
- Virtualization và host scheduling.

PREEMPT_RT giảm một số vùng kernel không preemptible và chuyển nhiều interrupt handler thành thread có thể lập lịch. Nhưng vẫn cần kiểm tra driver, phần cứng, firmware và cấu hình thực tế. Một hệ thống được gọi là real-time Linux không mặc nhiên đáp ứng mọi deadline hard real-time.

## 28. CPU affinity, isolation và tài nguyên

Một số kỹ thuật giúp giảm biến động:

- **CPU affinity:** giới hạn task chạy trên một tập CPU nhất định.
- **CPU isolation:** giảm tác vụ không liên quan trên CPU dành cho workload quan trọng.
- **Memory locking:** tránh một số page fault do swap đối với vùng đã khóa trong RAM.
- **Pre-faulting:** chạm trước vào trang nhớ cần dùng để giảm fault bất ngờ trong đường xử lý.
- **IRQ affinity:** định tuyến ngắt tới CPU được chọn.
- **Cgroup controls:** giới hạn hoặc phân bổ tài nguyên theo nhóm.

Các kỹ thuật này có tradeoff. Pin task vào một CPU có thể giảm migration nhưng làm mất cân bằng tải. Isolation có thể làm CPU khác bận hơn. Memory locking cần giới hạn bộ nhớ và quyền phù hợp. Cgroup quota có thể gây throttling nếu ngân sách CPU cạn.

Tối ưu phải dựa trên phép đo và mô hình tải, không phải bật tất cả tùy chọn cùng lúc.

## 29. Multiprocessor và giới hạn của phân tích một CPU

Trên nhiều CPU/core, task có thể chạy song song. Tuy nhiên, việc phân tích khó hơn:

- **Partitioned scheduling:** gán mỗi task vào một CPU và lập lịch cục bộ.
- **Global scheduling:** các task runnable được chọn trên toàn bộ tập CPU.
- **Clustered scheduling:** chia CPU thành nhóm và lập lịch trong từng nhóm.

Một tập task khả thi trên một CPU không có nghĩa có thể phân phối tùy ý lên nhiều CPU mà vẫn giữ deadline. Migration, cache affinity, shared lock, memory bus, interrupt routing và contention liên CPU đều ảnh hưởng.

Trong một số hệ thống, phân vùng task giúp phân tích đơn giản và ổn định hơn; đổi lại có thể để CPU này quá tải trong khi CPU khác còn rảnh. Global scheduling tận dụng linh hoạt hơn nhưng tăng overhead và độ phức tạp phân tích.

## 30. Tác vụ thời gian thực và tài nguyên dùng chung

Task có thể cần cùng truy cập:

- Mutex hoặc semaphore.
- Bus thiết bị.
- DMA channel.
- Database hoặc bộ đệm.
- Bộ cấp phát bộ nhớ.
- Driver và hàng đợi I/O.

Blocking cần được giới hạn và đưa vào phân tích. Một task ưu tiên cao có thể phải chờ tài nguyên dù CPU đang rảnh. Nếu tài nguyên được giữ qua thao tác I/O không giới hạn, không thể đưa ra bound hữu ích.

Các nguyên tắc:

- Xác định tất cả shared resource.
- Giới hạn thời gian giữ khóa.
- Tránh cấp phát động trong đường xử lý cần thời gian xác định nếu allocator không có bound phù hợp.
- Dùng buffer có kích thước cố định hoặc pool đã chuẩn bị trước khi cần.
- Thiết kế timeout và recovery cho thiết bị.
- Xác định rõ task nào có quyền truy cập tài nguyên nào.

## 31. Đo lường và kiểm chứng deadline

Một quy trình kiểm chứng nên kết hợp:

1. Xác định release event và điểm completion.
2. Ghi timestamp bằng clock phù hợp.
3. Đo response time, execution time, jitter và deadline miss.
4. Đo cả khi tải cao, I/O bận và các lỗi được dự kiến.
5. Theo dõi context switch, interrupt, page fault, lock wait và CPU migration.
6. So sánh kết quả với WCET bound và schedulability analysis.
7. Lặp lại trên phần cứng và kernel đích.
8. Ghi lại cấu hình firmware, driver, CPU frequency, affinity và policy.

Instrumentation có thể làm thay đổi timing (observer effect). Log đồng bộ hoặc ghi ra console trong critical path có thể phá vỡ kết quả đo. Nên dùng bộ đệm không khóa hoặc tracing phù hợp và đánh giá overhead của công cụ.

Stress test hữu ích để tìm vấn đề nhưng không tự chứng minh WCET. Bằng chứng cần phù hợp mức bảo đảm mà hệ thống tuyên bố.

## 32. Ví dụ thiết kế: chu kỳ điều khiển 10 ms

Giả sử một bộ điều khiển cần đọc cảm biến, tính toán và cập nhật đầu ra trong mỗi chu kỳ 10 ms. Deadline của job là 8 ms để dành 2 ms cho giao tiếp và dự phòng.

| Giai đoạn | WCET mục tiêu |
|---|---:|
| Đọc và kiểm tra cảm biến | 1,0 ms |
| Tính toán điều khiển | 2,0 ms |
| Kiểm tra giới hạn an toàn | 0,5 ms |
| Gửi lệnh tới actuator | 0,5 ms |
| Blocking và overhead được phân bổ | 1,0 ms |
| Tổng ngân sách | 5,0 ms |
| Margin còn lại trong deadline | 3,0 ms |

Tổng WCET dự kiến 5 ms nhỏ hơn deadline 8 ms. Nhưng cần kiểm tra xem các giai đoạn có thực sự tuần tự, có task ưu tiên cao khác gây interference, có page fault hoặc lock dài hay không. Margin không phải bằng chứng tự thân nếu các nguồn interference chưa được giới hạn.

Nếu một task giám sát ưu tiên cao hơn chiếm 4 ms trong cùng cửa sổ, response time của bộ điều khiển có thể vượt 8 ms. Cần đưa workload đó vào response-time analysis hoặc dành CPU budget riêng.

## 33. Khi nào deadline được bảo đảm và khi nào chỉ là mục tiêu?

Có thể phân biệt ba mức tuyên bố:

- **Observed target:** hệ thống thường hoàn thành trong thời gian mục tiêu theo số liệu đã đo.
- **Statistical objective:** một tỷ lệ xác định request/job hoàn thành trong ngưỡng, ví dụ 99,9% dưới 10 ms trong cửa sổ đo.
- **Analytical guarantee:** với các giả định và giới hạn đầu vào đã nêu, phân tích chứng minh mọi job liên quan hoàn thành trước deadline.

Một bảo đảm luôn có phạm vi. Nó phụ thuộc vào:

- Mô hình release và giới hạn arrival.
- WCET và cách tính overhead.
- Scheduler policy và priority assignment.
- Blocking, resource protocol và interrupt interference.
- Số CPU và mô hình migration.
- Kernel, driver, firmware và phần cứng.
- Hành vi khi overload và lỗi.

Nếu một giả định thay đổi, chẳng hạn driver được cập nhật hoặc WCET tăng, phân tích cũ cần được xem xét lại.

## 34. Các sai lầm thường gặp

- **Đồng nhất real-time với tốc độ cao:** điều quan trọng là deadline và tính dự đoán được.
- **Dùng average thay WCET:** trung bình không giới hạn trường hợp xấu nhất.
- **Coi p99 là hard guarantee:** percentile là thống kê, không phải bound tuyệt đối.
- **Cho rằng ưu tiên cao luôn đúng hạn:** blocking và interference vẫn có thể gây trễ.
- **Dùng RM cho mọi task:** RM phù hợp với mô hình giả định cụ thể; deadline khác period có thể cần DM hoặc phân tích khác.
- **Coi Liu-Layland là điều kiện cần:** vượt bound đủ không có nghĩa chắc chắn không khả thi.
- **Bỏ qua priority inversion:** mutex có thể làm task cao chờ task thấp.
- **Quên interrupt và context switch:** overhead cũng tiêu thụ thời gian CPU.
- **Dùng sleep tương đối cho chu kỳ dài:** sai lệch thời gian có thể tích lũy.
- **Retry công việc đã hết deadline:** tạo thêm tải nhưng kết quả không còn hữu ích.
- **Nhận task vô hạn:** overload làm mất khả năng bảo đảm.
- **Cho rằng SCHED_FIFO/SCHED_DEADLINE tự tạo hard real-time:** vẫn cần WCET, cấu hình, driver và phân tích.
- **Chỉ đo trên máy phát triển:** timing trên phần cứng đích có thể khác.
- **Đưa log đồng bộ vào critical path:** công cụ quan sát có thể làm tăng jitter.

## 35. Quy trình thiết kế và kiểm tra hệ thống thời gian thực

1. Xác định sự kiện đầu vào, đầu ra và hậu quả khi trễ.
2. Phân loại hard, firm hay soft real-time.
3. Xác định release pattern, period/minimum inter-arrival và deadline.
4. Ước lượng hoặc chứng minh WCET cho từng task.
5. Liệt kê shared resource, blocking, interrupt và overhead.
6. Chọn fixed-priority hoặc dynamic-priority theo mô hình task.
7. Chạy utilization test và response-time/schedulability analysis phù hợp.
8. Đặt admission control và chính sách overload.
9. Chọn timer, clock, affinity và memory policy phù hợp.
10. Đo response time, jitter, deadline miss trên phần cứng đích.
11. Kiểm tra các tình huống lỗi, mất thiết bị, quá tải và deadline miss.
12. Ghi rõ giả định, giới hạn bảo đảm và điều kiện cần phân tích lại.

## 36. Ghi nhớ

- Real-time là tính đúng đắn gắn với thời điểm hoàn thành, không đơn thuần là tốc độ.
- Hard, firm và soft real-time có hậu quả khác nhau khi bỏ lỡ deadline.
- Release time, execution time, response time và deadline là các đại lượng khác nhau.
- Mô hình task thường gồm WCET \(C_i\), period \(T_i\), deadline \(D_i\), jitter và blocking.
- WCET là bound theo mô hình, không phải thời gian trung bình hoặc p99.
- RM ưu tiên chu kỳ ngắn; DM ưu tiên deadline tương đối ngắn; EDF ưu tiên absolute deadline gần nhất.
- Utilization \(U=\sum C_i/T_i\) hỗ trợ kiểm tra khả năng lập lịch trong mô hình cụ thể.
- Liu-Layland là điều kiện đủ cho RM trong mô hình chuẩn, không phải điều kiện cần.
- Response-time analysis tính interference từ task ưu tiên cao hơn và blocking.
- Priority inversion có thể làm task ưu tiên cao chờ task thấp; PIP/PCP giúp giới hạn một số dạng blocking.
- Interrupt, context switch, cache, page fault và driver đều ảnh hưởng deadline.
- Admission control và overload policy bảo vệ các công việc đã được chấp nhận.
- Timer tuyệt đối trên monotonic clock giúp tránh drift của chu kỳ.
- Linux cung cấp SCHED_FIFO, SCHED_RR và SCHED_DEADLINE nhưng policy không tự tạo ra hard guarantee.
- Mọi bảo đảm đều phụ thuộc giả định về workload, WCET, tài nguyên, kernel và phần cứng.

