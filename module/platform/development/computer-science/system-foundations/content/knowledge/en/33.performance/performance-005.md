# Hàng đợi, mức sử dụng và độ trễ tăng mạnh khi gần bão hòa

## Vì sao hệ thống chậm đi khi gần hết công suất?

Một máy chủ có thể vẫn đang xử lý được yêu cầu, CPU chưa chạm 100% và không có lỗi phần cứng rõ ràng, nhưng người dùng vẫn thấy độ trễ tăng nhanh. Một nguyên nhân phổ biến là **hàng đợi (queue)** đã dài lên khi lượng công việc đến gần bằng khả năng xử lý của hệ thống.

Hãy hình dung một dịch vụ có thể xử lý trung bình 100 yêu cầu mỗi giây. Khi chỉ có 40 yêu cầu mỗi giây, phần lớn yêu cầu có thể được xử lý gần như ngay khi đến. Khi lượng yêu cầu tăng lên 90 mỗi giây, hệ thống chỉ còn ít khoảng trống để hấp thụ các đợt tăng đột biến. Một nhóm yêu cầu đến cùng lúc phải chờ các yêu cầu trước hoàn thành. Khi lượng yêu cầu tiếp tục tiến sát công suất tối đa, thời gian chờ có thể tăng theo cấp số rất nhanh dù thông lượng chỉ tăng thêm một phần nhỏ.

**Bão hòa (saturation)** là trạng thái một tài nguyên hoặc một công đoạn đã sử dụng gần hết năng lực phục vụ. Khi đó, công việc mới phải chờ, bị từ chối hoặc bị mất. Hàng đợi là nơi lưu phần công việc chưa được xử lý; độ dài và thời gian chờ trong hàng đợi là tín hiệu quan trọng để nhận biết hệ thống đang tiến gần giới hạn.

COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS xây dựng nền tảng từ biểu diễn nhị phân, logic số, CPU, bộ nhớ và biên dịch đến tiến trình, luồng và hệ điều hành; sau đó kết nối lưu trữ, mạng, ảo hóa, container và hệ phân tán để giải thích hiệu năng, đồng bộ và độ tin cậy. Bài học này áp dụng góc nhìn đó vào các hàng đợi: CPU có run queue; ổ đĩa có hàng đợi I/O; card mạng và socket có buffer; server có thread pool và connection pool; database có hàng đợi truy vấn. Các hàng đợi này có thể nối tiếp nhau, khiến một nút thắt cổ chai làm tăng độ trễ của toàn bộ yêu cầu.

## Những đại lượng cơ bản của lý thuyết hàng đợi

Lý thuyết hàng đợi (*queueing theory*) mô tả công việc đến hệ thống, chờ được phục vụ và rời khỏi hệ thống. Một mô hình thường dùng các đại lượng sau:

| Ký hiệu | Tên | Ý nghĩa |
|---|---|---|
| \(\lambda\) | Arrival rate | Tốc độ công việc đến, ví dụ yêu cầu/giây |
| \(\mu\) | Service rate | Tốc độ một server phục vụ, ví dụ yêu cầu/giây |
| \(S\) | Service time | Thời gian phục vụ trung bình cho một yêu cầu |
| \(c\) | Số server | Số worker hoặc đơn vị phục vụ song song |
| \(\rho\) | Utilization | Tỷ lệ năng lực phục vụ đang được sử dụng |
| \(L\) | Number in system | Số công việc trung bình trong toàn hệ thống, gồm chờ và đang phục vụ |
| \(L_q\) | Queue length | Số công việc trung bình đang chờ |
| \(W\) | Time in system | Thời gian trung bình từ lúc đến đến khi hoàn tất |
| \(W_q\) | Waiting time | Thời gian trung bình chỉ chờ trước khi được phục vụ |

Với một server, nếu thời gian phục vụ trung bình là \(S\), tốc độ phục vụ trung bình là:

\[
\mu = \frac{1}{S}
\]

Nếu một worker xử lý trung bình một yêu cầu trong 10 ms thì:

\[
\mu = \frac{1}{0.010} = 100 \text{ yêu cầu/giây}
\]

Với \(c\) server giống nhau, tổng công suất lý thuyết là \(c\mu\). Mức sử dụng tổng thể được ước lượng bằng:

\[
\rho = \frac{\lambda}{c\mu}
\]

Trong mô hình một server, công thức trở thành \(\rho=\lambda/\mu\). Nếu \(\rho=0.7\), hệ thống đang sử dụng khoảng 70% năng lực phục vụ trung bình. Nếu \(\rho\) tiến gần 1, phần năng lực dự phòng còn lại ngày càng nhỏ.

Cần phân biệt **tải đến (offered load)** và **throughput thực tế**. Offered load là lượng công việc mà bên ngoài gửi tới. Throughput là lượng công việc hệ thống hoàn tất trong một đơn vị thời gian. Khi hệ thống quá tải, throughput có thể chững lại ở giới hạn năng lực trong khi hàng đợi tiếp tục dài lên hoặc yêu cầu bị từ chối. Với hàng đợi hữu hạn, throughput hoàn tất còn phụ thuộc tỷ lệ yêu cầu bị drop hoặc reject.

### Điều kiện ổn định

Một hàng đợi cần có năng lực phục vụ trung bình lớn hơn tải đến trung bình để duy trì trạng thái ổn định lâu dài:

- Một server: \(\lambda < \mu\).
- \(c\) server giống nhau: \(\lambda < c\mu\).

Nếu tốc độ đến lớn hơn tốc độ phục vụ trong một khoảng thời gian kéo dài, lượng công việc tồn đọng sẽ tăng. Hàng đợi vô hạn sẽ không có trạng thái ổn định; hàng đợi hữu hạn sẽ đầy và bắt đầu từ chối hoặc làm mất công việc.

Điều kiện \(\rho<1\) chỉ là điều kiện ổn định trong các mô hình cơ bản. Một hệ thống có \(\rho=0.99\) vẫn có thể ổn định về mặt toán học nhưng độ trễ trung bình và độ nhạy với burst có thể không chấp nhận được đối với ứng dụng thực tế.

## Định luật Little: số việc, tốc độ và thời gian liên hệ với nhau

**Định luật Little (Little's Law)** là một quan hệ nền tảng:

\[
L = \lambda W
\]

Trong đó \(L\) là số công việc trung bình trong hệ thống, \(\lambda\) là throughput của phạm vi đang đo và \(W\) là thời gian trung bình một công việc ở trong hệ thống. Với hệ thống ổn định không mất công việc, tốc độ đến và tốc độ hoàn tất bằng nhau. Nếu có drop hoặc reject, cần dùng tốc độ công việc thực sự được nhận vào hệ thống, không dùng offered load trước khi bị từ chối.

Áp dụng riêng cho hàng đợi:

\[
L_q = \lambda W_q
\]

Định luật này không yêu cầu một phân phối đến hay phân phối phục vụ cụ thể. Nó áp dụng khi đo cùng một ranh giới hệ thống trong thời gian đủ dài và hệ thống đạt trạng thái ổn định với các đại lượng trung bình hữu hạn.

Ví dụ, một API hoàn tất trung bình 200 yêu cầu mỗi giây. Nếu mỗi yêu cầu ở trong hệ thống trung bình 50 ms, số yêu cầu trung bình đang tồn tại trong hệ thống là:

\[
L = 200 \times 0.050 = 10 \text{ yêu cầu}
\]

Nếu thời gian phản hồi tăng lên 250 ms trong khi throughput vẫn là 200 yêu cầu/giây:

\[
L = 200 \times 0.250 = 50 \text{ yêu cầu}
\]

Hệ thống lúc này phải giữ trung bình 50 yêu cầu đang chờ hoặc được xử lý. Số yêu cầu đồng thời tăng lên có thể làm tăng áp lực bộ nhớ, số socket, số thread và lượng context switch.

Little's Law cũng hữu ích để kiểm tra tính nhất quán của số liệu. Nếu dashboard báo throughput, số request in-flight và latency trung bình nhưng ba đại lượng không gần thỏa \(L=\lambda W\), có thể các chỉ số đang đo các phạm vi khác nhau, dùng cửa sổ thời gian khác nhau hoặc bỏ qua yêu cầu bị drop.

## Mô hình M/M/1: vì sao độ trễ tăng phi tuyến gần 100% utilization?

Mô hình **M/M/1** mô tả một hàng đợi có:

- công việc đến theo quá trình Poisson;
- thời gian phục vụ có phân phối mũ;
- một server;
- hàng đợi không giới hạn và phục vụ theo thứ tự đến trước, xử lý trước (FCFS);
- tốc độ đến trung bình nhỏ hơn tốc độ phục vụ.

Đây là mô hình đơn giản để thấy tác động của utilization. Hệ thống thật có thể không đáp ứng mọi giả định, nhưng quan hệ phi tuyến gần bão hòa vẫn là trực giác quan trọng.

Với M/M/1, thời gian trung bình trong hệ thống là:

\[
W = \frac{1}{\mu-\lambda}
  = \frac{S}{1-\rho}
\]

Thời gian chờ trung bình trước khi được phục vụ là:

\[
W_q = \frac{\rho}{\mu-\lambda}
    = \frac{\rho S}{1-\rho}
\]

Số công việc trung bình trong hệ thống và trong hàng đợi:

\[
L = \frac{\rho}{1-\rho}
\]

\[
L_q = \frac{\rho^2}{1-\rho}
\]

Điểm cần chú ý là mẫu số \(1-\rho\). Khi utilization tăng từ 50% lên 90%, phần năng lực chưa dùng giảm từ 50% xuống 10%. Khi utilization tăng từ 90% lên 99%, phần năng lực chưa dùng chỉ còn 1%. Độ trễ vì thế tăng nhanh hơn nhiều so với mức tăng của tải.

### Ví dụ tính toán

Giả sử một worker có service time trung bình 10 ms, tương ứng \(\mu=100\) yêu cầu/giây. Dùng mô hình M/M/1 để ước lượng:

| Utilization | Arrival rate | Response time trung bình \(W\) | Queue wait trung bình \(W_q\) |
|---:|---:|---:|---:|
| 50% | 50 yêu cầu/giây | 20 ms | 10 ms |
| 80% | 80 yêu cầu/giây | 50 ms | 40 ms |
| 90% | 90 yêu cầu/giây | 100 ms | 90 ms |
| 95% | 95 yêu cầu/giây | 200 ms | 190 ms |
| 99% | 99 yêu cầu/giây | 1.000 ms | 990 ms |

Ở mức 50%, worker còn nhiều khoảng trống và thời gian chờ trung bình chỉ bằng service time. Ở mức 90%, response time đã gấp 10 lần service time. Ở mức 99%, worker chỉ tăng tải thêm 9 điểm phần trăm so với mức 90%, nhưng response time trung bình tăng từ 100 ms lên 1 giây.

Các con số trên là kết quả của mô hình M/M/1, không phải dự báo chính xác cho mọi máy chủ. Chúng minh họa một đặc tính chung: khi tải tiến sát công suất phục vụ, thời gian chờ trở nên rất nhạy với biến động nhỏ của lượng công việc đến hoặc thời gian xử lý.

### Độ trễ không chỉ là thời gian CPU làm việc

Response time thường bao gồm nhiều phần:

\[
T_{\text{response}} =
T_{\text{queue}} +
T_{\text{service}} +
T_{\text{other}}
\]

Trong đó \(T_{\text{other}}\) có thể gồm truyền mạng, chờ lock, chờ I/O hoặc thời gian ở các công đoạn khác. Nếu CPU chỉ thực sự chạy một request trong 8 ms nhưng request mất 120 ms từ lúc đến đến lúc hoàn tất, phần chênh lệch có thể nằm ở hàng đợi hoặc chờ tài nguyên.

Vì vậy, tăng tốc CPU hoặc tối ưu số lệnh có thể không cải thiện đáng kể latency nếu nút thắt nằm ở connection pool, database, storage hoặc mạng.

## Vì sao cùng utilization nhưng độ trễ vẫn khác nhau?

M/M/1 giả định thời gian phục vụ có phân phối mũ và công việc đến theo Poisson. Hệ thống thực thường có request rất ngắn xen kẽ request rất dài, các đợt traffic burst, cache miss, GC pause hoặc truy vấn database có thời gian xử lý khác nhau. **Độ biến thiên (variability)** của thời gian phục vụ và luồng đến cũng ảnh hưởng mạnh đến thời gian chờ.

### Mô hình M/G/1 và độ biến thiên service time

Mô hình **M/G/1** có arrival Poisson, một server và phân phối service time tổng quát. Mô hình cơ bản giả định phục vụ FCFS, hàng đợi đủ khả năng nhận công việc và \(\rho<1\). Trong điều kiện ổn định, thời gian chờ trung bình trong hàng đợi được mô tả bởi công thức Pollaczek–Khinchine:

\[
W_q = \frac{\lambda E[S^2]}{2(1-\rho)}
\]

Trong đó \(E[S^2]\) là moment bậc hai của service time. Vì:

\[
E[S^2] = E[S]^2(1+C_s^2)
\]

nên có thể viết:

\[
W_q = \frac{\rho E[S](1+C_s^2)}{2(1-\rho)}
\]

\(C_s\) là hệ số biến thiên của service time, bằng độ lệch chuẩn chia cho giá trị trung bình.

Khi cùng service time trung bình và cùng utilization, hệ thống có service time biến động lớn hơn thường có thời gian chờ trung bình cao hơn. Một request chạy 1 ms và một request chạy 99 ms tạo ra độ biến thiên lớn hơn hai request đều chạy 50 ms, dù thời gian trung bình bằng nhau. Request dài chiếm server lâu, khiến nhiều request ngắn đến trong khoảng đó phải xếp hàng.

### Burstiness của luồng đến

Hai hệ thống có cùng arrival rate trung bình vẫn có thể có độ trễ rất khác:

- Luồng đến đều đặn tạo tải tương đối dễ dự đoán.
- Luồng đến theo burst có thể tạo hàng đợi lớn trong vài mili giây dù trung bình theo phút vẫn thấp.
- Nhiều client đồng bộ retry cùng lúc có thể tạo một đợt tải mới ngay sau một sự cố.
- Batch job có thể cạnh tranh tài nguyên với traffic tương tác vào một thời điểm cố định.

Đo trung bình theo phút có thể che khuất burst theo mili giây hoặc giây. Hệ thống cần đủ headroom và chính sách hấp thụ burst phù hợp với thời gian burst, kích thước buffer và mục tiêu latency.

## Nhiều server: mô hình M/M/c

Một hệ thống thường có nhiều worker cùng phục vụ một hàng đợi. Mô hình **M/M/c** giả định arrival Poisson, service time mũ, \(c\) server giống nhau và một hàng đợi chung theo FCFS.

Utilization trung bình trên mỗi server là:

\[
\rho = \frac{\lambda}{c\mu}
\]

Điều kiện ổn định là \(\rho<1\). Khi một worker rảnh, nó nhận công việc tiếp theo từ hàng đợi chung. Hàng đợi chung thường cân bằng tải tốt hơn nhiều hàng đợi độc lập khi thời gian phục vụ giữa các request khác nhau, vì worker rảnh có thể lấy công việc tiếp theo ngay.

Trong M/M/c, xác suất một request phải chờ được gọi là Erlang C. Đặt \(a=\lambda/\mu\), ta có:

\[
P_0 =
\left[
\sum_{n=0}^{c-1}\frac{a^n}{n!}
+
\frac{a^c}{c!(1-\rho)}
\right]^{-1}
\]

\[
P(\text{wait}) =
\frac{a^c}{c!(1-\rho)}P_0
\]

Thời gian chờ trung bình:

\[
W_q = \frac{P(\text{wait})}{c\mu-\lambda}
\]

Sau đó:

\[
W = W_q + \frac{1}{\mu}
\]

Các công thức này áp dụng cho mô hình M/M/c cơ bản. Hệ thống thật có thể có worker không đồng nhất, nhiều hàng đợi, giới hạn kết nối, priority hoặc service time không theo phân phối mũ.

### Ví dụ với worker pool

Giả sử có 4 worker, mỗi worker phục vụ trung bình 50 yêu cầu/giây. Tổng công suất danh nghĩa là 200 yêu cầu/giây.

- Khi \(\lambda=150\), utilization mỗi worker theo mô hình là 75%. Erlang C ước lượng khoảng 51% yêu cầu phải chờ; thời gian chờ trung bình khoảng 10 ms.
- Khi \(\lambda=190\), utilization tăng lên 95%. Xác suất phải chờ tăng lên khoảng 89%; thời gian chờ trung bình tăng lên khoảng 89 ms.

Chỉ tăng tải từ 150 lên 190 yêu cầu/giây, tức khoảng 27%, nhưng thời gian chờ trong mô hình tăng gần 9 lần. Điều này cho thấy thêm worker giúp tăng công suất, nhưng khi tổng tải lại tiến sát công suất mới, hàng đợi vẫn tăng nhanh.

### Một hàng đợi chung hay nhiều hàng đợi riêng?

Một hàng đợi chung cho phép worker rảnh lấy công việc tiếp theo, giảm tình trạng một worker rảnh trong khi worker khác còn backlog. Nhiều hàng đợi riêng có thể giảm tranh chấp lock hoặc cải thiện locality, nhưng có nguy cơ mất cân bằng nếu phân phối công việc không đều.

Một số hệ thống dùng nhiều hàng đợi theo CPU core hoặc shard để tăng khả năng mở rộng. Khi đó cần cơ chế phân phối, stealing hoặc cân bằng tải phù hợp. Thiết kế tối ưu phụ thuộc chi phí đồng bộ, cache locality, thứ tự xử lý và mức độ đồng nhất của workload.

## Hàng đợi xuất hiện ở đâu trong hệ thống máy tính?

Một yêu cầu ứng dụng thường đi qua nhiều tầng. Mỗi tầng có thể có hàng đợi và giới hạn năng lực riêng.

~~~mermaid
flowchart LR
    A["Client requests"] --> Q1["Network / socket queue"]
    Q1 --> Q2["Server accept queue"]
    Q2 --> Q3["Thread or worker pool"]
    Q3 --> Q4["Database connection pool"]
    Q4 --> Q5["Storage I/O queue"]
    Q5 --> R["Response"]
~~~

Một số ví dụ:

| Thành phần | Công việc chờ | Dấu hiệu quá tải |
|---|---|---|
| CPU scheduler | Runnable threads/processes | Run queue dài, thời gian chờ CPU tăng |
| NIC và network stack | Packet chờ xử lý hoặc gửi | Buffer đầy, packet drop, retransmission |
| Socket accept queue | Kết nối chờ ứng dụng accept | Kết nối mới bị trễ hoặc bị từ chối |
| Thread/worker pool | Request chờ worker | Queue depth tăng, worker bận liên tục |
| Database connection pool | Query chờ connection | Pool pending cao, acquisition timeout |
| Database engine | Query chờ CPU, lock hoặc I/O | Lock wait, disk queue, query latency |
| Storage device | Read/write request | I/O queue depth và await tăng |
| Message broker | Message chưa được consumer xử lý | Consumer lag và backlog tăng |

### CPU run queue

Một thread có thể ở trạng thái runnable nhưng chưa được CPU cấp thời gian. Nó nằm trong run queue của scheduler. Khi số runnable thread vượt quá số CPU core có thể thực thi đồng thời, thread phải chờ lượt.

Tăng số thread không tự động làm tăng năng lực CPU. Nếu công việc chủ yếu CPU-bound và số thread lớn hơn nhiều số core, hệ thống có thể tốn thêm context switch, tranh chấp cache và scheduler overhead. Nếu workload chủ yếu chờ I/O, nhiều thread hơn có thể giúp che thời gian chờ, nhưng vẫn cần giới hạn concurrency để không làm quá tải tài nguyên phía sau.

### Storage I/O queue

Ổ đĩa hoặc thiết bị lưu trữ có thể xử lý một số I/O song song. Khi ứng dụng phát nhiều request hơn mức thiết bị hoàn tất, I/O queue tăng. Tăng queue depth đôi khi giúp SSD tận dụng song song nội bộ và tăng throughput, nhưng sau một mức nhất định nó có thể chỉ làm tăng thời gian chờ và tail latency.

HDD thường nhạy với vị trí truy cập và seek; SSD có đặc tính song song khác. Vì vậy, queue depth tối ưu phụ thuộc thiết bị, kích thước I/O, tỷ lệ đọc/ghi, scheduler và mục tiêu độ trễ.

### Network queue và bufferbloat

Packet có thể chờ trong buffer của NIC, router, switch hoặc kernel. Buffer giúp hấp thụ burst ngắn và tránh mất packet, nhưng buffer quá lớn có thể giữ packet quá lâu trước khi gửi. Hiện tượng độ trễ tăng do hàng đợi mạng tích tụ thường được gọi là **bufferbloat**.

Buffer lớn không làm tăng tốc độ đường truyền. Khi link đã bão hòa, buffer chỉ trì hoãn thời điểm packet bị drop và có thể làm ứng dụng tương tác chậm rõ rệt. Active Queue Management và congestion control được thiết kế để kiểm soát hàng đợi và báo hiệu tắc nghẽn sớm hơn.

## Hàng đợi nối tiếp và nút thắt cổ chai

Trong một hệ thống nhiều tầng, tổng thời gian phản hồi gần bằng tổng thời gian ở các công đoạn:

\[
T_{\text{end-to-end}} =
\sum_i (W_{q,i}+S_i) + T_{\text{network}}
\]

Một yêu cầu có thể chờ trong worker pool, sau đó chờ connection pool, rồi chờ database I/O. Nếu chỉ đo CPU time của ứng dụng, ta có thể bỏ qua phần lớn thời gian chờ.

**Nút thắt cổ chai (bottleneck)** là công đoạn giới hạn throughput của toàn hệ thống. Nếu một tầng chỉ xử lý được 500 yêu cầu/giây trong khi các tầng khác có thể xử lý 1.000 yêu cầu/giây, throughput end-to-end không thể vượt quá năng lực của tầng đó trong điều kiện tương ứng.

Khi tầng sau chậm lại, hàng đợi tầng trước thường tăng. Ví dụ, database chậm khiến request giữ connection lâu hơn; connection pool nhanh chóng hết slot; worker của ứng dụng tiếp tục giữ request đang chờ; số request in-flight tăng và bộ nhớ bị chiếm dụng. Một sự cố ở một thành phần có thể lan thành quá tải ở các thành phần khác.

### Head-of-line blocking

Trong hàng đợi FCFS, một công việc dài ở đầu hàng có thể khiến nhiều công việc ngắn phía sau phải chờ. Đây là **head-of-line blocking**.

Ví dụ, một request báo cáo mất 2 giây nằm trước các request đọc trạng thái chỉ mất 5 ms. Dù các request ngắn có thể xử lý nhanh, chúng vẫn phải đợi nếu cùng một hàng đợi và cùng worker. Tách workload theo lớp, dùng priority có kiểm soát hoặc giới hạn concurrency của tác vụ dài có thể giảm ảnh hưởng, nhưng cần tránh starvation cho lớp ưu tiên thấp.

### Retry làm hàng đợi tệ hơn

Khi request timeout, client có thể gửi lại. Nếu request đầu vẫn đang được xử lý, retry tạo thêm công việc trùng lặp. Nhiều client cùng retry theo một lịch giống nhau có thể tạo retry storm ngay khi hệ thống đang quá tải.

Một retry policy an toàn thường cần:

- giới hạn số lần retry;
- exponential backoff và jitter để tránh các client retry cùng thời điểm;
- timeout phù hợp với thời gian còn lại của request;
- phân biệt lỗi tạm thời với lỗi không thể phục hồi;
- idempotency hoặc request deduplication khi thao tác có tác dụng phụ;
- retry budget để giới hạn phần tải phát sinh do retry.

Retry chỉ có ích khi nó giúp vượt qua lỗi tạm thời và hệ thống còn đủ năng lực xử lý. Khi queue đã quá dài, retry mù quáng có thể làm tình hình xấu hơn.

## Hàng đợi hữu hạn, drop và overload

Không phải hệ thống nào cũng giữ hàng đợi vô hạn. Server thường giới hạn queue length, thread pool, số kết nối hoặc số request đang xử lý. Message broker có thể giới hạn dung lượng lưu trữ; network buffer có kích thước hữu hạn.

Khi hàng đợi đầy, hệ thống có thể:

- từ chối request mới ngay lập tức;
- drop packet hoặc message;
- áp dụng backpressure lên producer;
- chặn producer cho đến khi có chỗ trống;
- ghi dữ liệu xuống storage nếu cơ chế cho phép.

Hàng đợi hữu hạn bảo vệ bộ nhớ và giới hạn thời gian chờ tối đa theo một mức nhất định, nhưng làm tăng xác suất reject/drop khi burst lớn. Hàng đợi vô hạn có thể giữ được nhiều công việc hơn trong ngắn hạn nhưng có nguy cơ dùng hết RAM, tăng latency không giới hạn và làm sụp đổ cả tiến trình.

### Vì sao queue dài không nhất thiết tăng throughput?

Giả sử một database chỉ hoàn tất 500 query/giây. Nếu ứng dụng đưa 1.000 query/giây vào queue, database vẫn chỉ xử lý được khoảng 500 query/giây trong điều kiện đó. Queue dài hơn chỉ làm số query chờ tăng và thời gian hoàn tất kéo dài.

Nếu mỗi request chiếm một object 20 KiB và queue tăng lên 100.000 request, riêng phần object có thể tiêu thụ gần 2 GiB bộ nhớ, chưa tính buffer, stack, metadata và các bản sao dữ liệu. Khi memory pressure xuất hiện, garbage collection, paging hoặc allocation failure có thể làm hệ thống chậm thêm.

Vì vậy, queue length phải được xem cùng throughput, queue age, reject rate và memory footprint. Một queue sâu nhưng luôn được drain nhanh có thể hữu ích để hấp thụ burst ngắn; một queue liên tục tăng và có thời gian chờ dài là dấu hiệu quá tải.

## Giữ hệ thống ổn định khi gần bão hòa

Mục tiêu vận hành không chỉ là đạt throughput cao nhất trong một benchmark. Hệ thống còn cần đáp ứng latency SLO, chịu burst, xử lý lỗi và giữ tài nguyên trong giới hạn.

### Headroom và operating point

**Headroom** là phần năng lực còn dự phòng để hấp thụ burst, request đột biến, một node bị lỗi hoặc service time tăng. Chạy sát 100% utilization liên tục khiến hệ thống ít khả năng thích nghi với biến động.

Không có một ngưỡng utilization phù hợp cho mọi hệ thống. CPU-bound batch job có thể chấp nhận mức sử dụng cao hơn dịch vụ tương tác cần p99 thấp. Storage và network cũng có đặc tính khác CPU. Operating point cần được chọn dựa trên:

- latency SLO, đặc biệt p95/p99;
- phân phối arrival rate và burst duration;
- service-time variability;
- khả năng mở rộng và số failure domain;
- queue capacity và thời gian chờ tối đa;
- mức tải khi một node hoặc một dependency không sẵn sàng.

Một hệ thống có thể đặt cảnh báo ở nhiều ngưỡng để phát hiện xu hướng, nhưng cần dùng số liệu thực tế để xác định mức vận hành an toàn.

### Bounded queue và admission control

**Bounded queue** đặt giới hạn số công việc được phép chờ. Khi đạt giới hạn, hệ thống có thể từ chối hoặc áp dụng backpressure. Cách này bảo vệ bộ nhớ và ngăn latency tăng vô hạn.

**Admission control** quyết định có nhận thêm công việc hay không dựa trên năng lực hiện tại, deadline, quota hoặc trạng thái queue. Ví dụ, API có thể trả HTTP 429 khi client vượt rate limit, hoặc HTTP 503 khi dịch vụ tạm thời không còn năng lực nhận thêm request.

Từ chối sớm thường giúp client nhận lỗi rõ ràng và thử lại theo chính sách phù hợp. Giữ request trong queue quá lâu rồi timeout có thể lãng phí tài nguyên của cả client và server.

### Backpressure

**Backpressure** truyền tín hiệu từ thành phần đang quá tải về thành phần tạo công việc, yêu cầu producer giảm tốc độ hoặc tạm dừng gửi thêm dữ liệu.

Ví dụ, một consumer message broker chỉ xử lý được 1.000 message/giây. Khi consumer lag tăng, broker hoặc consumer có thể giảm lượng message được giao đồng thời; producer có thể bị giới hạn tốc độ hoặc phải chờ xác nhận trước khi gửi thêm.

Backpressure giúp điều tiết toàn tuyến. Nếu producer không thể giảm tốc độ, hệ thống cần chọn chính sách khác như reject, drop có kiểm soát, lưu tạm hoặc tăng năng lực phục vụ.

### Load shedding và ưu tiên

**Load shedding** loại bỏ một phần công việc khi hệ thống quá tải để bảo vệ phần quan trọng. Có thể bỏ request analytics không thiết yếu, tắt tính năng phụ, giảm chất lượng xử lý hoặc từ chối request có deadline đã hết.

Priority queue cho phép xử lý công việc quan trọng trước. Tuy nhiên, nếu ưu tiên cao luôn có công việc, hàng đợi ưu tiên thấp có thể bị starvation. Có thể dùng weighted fair queueing, quota theo lớp hoặc aging để cân bằng.

**Bulkhead** chia hệ thống thành các pool hoặc giới hạn tài nguyên độc lập để một workload không chiếm hết worker/connection của workload khác. Ví dụ, request báo cáo nặng dùng pool riêng để không làm cạn worker phục vụ API đọc trạng thái.

### Giới hạn concurrency

Giới hạn concurrency đặt trần số request đang được xử lý đồng thời. Nó giúp ngăn quá nhiều request cùng giữ memory, connection hoặc lock. Giới hạn phù hợp có thể làm throughput ổn định hơn và giảm tail latency dù số request được nhận đồng thời ít hơn.

Một concurrency limit quá thấp làm tài nguyên nhàn rỗi; quá cao khiến queue chuyển vào tầng sau, database hoặc storage bị quá tải. Cần đo thời gian xử lý và queue tại từng tầng để chọn giới hạn.

### Autoscaling không giải quyết mọi hàng đợi

Tăng số instance hoặc worker có thể tăng công suất nếu workload có thể phân chia và dependency phía sau còn headroom. Nhưng autoscaling có độ trễ: cần thời gian phát hiện tải, khởi động máy, warm cache và nhận traffic. Trong lúc scale-out, queue vẫn có thể tiếp tục tăng.

Nếu bottleneck nằm ở database dùng chung, tăng số application server có thể làm database nhận nhiều query đồng thời hơn và quá tải nặng hơn. Autoscaling cần kết hợp với admission control, concurrency limit và giới hạn tải cho dependency.

## Cải thiện hiệu năng bằng cách giảm công việc hoặc thời gian phục vụ

Khi một hàng đợi dài, có hai hướng cơ bản: tăng năng lực phục vụ hoặc giảm lượng công việc cần xử lý.

Một số cách tăng năng lực hoặc giảm service time:

- **Caching:** tránh lặp lại truy vấn hoặc phép tính tốn kém; cần chú ý cache miss và invalidation.
- **Batching:** gộp nhiều thao tác để giảm overhead cố định; batch quá lớn có thể tăng latency của từng phần tử.
- **Indexing và query optimization:** giảm lượng dữ liệu database phải quét.
- **I/O coalescing:** gộp truy cập nhỏ khi phù hợp để giảm chi phí thiết bị.
- **Giảm lock contention:** giảm thời gian giữ lock và chia sẻ trạng thái ít hơn.
- **Parallelism:** xử lý song song khi công việc độc lập và tài nguyên còn khả dụng.
- **Giảm payload:** giảm thời gian truyền, sao chép và parse dữ liệu.
- **Giảm số lần gọi dependency:** gom request hoặc dùng giao thức hiệu quả hơn.

Tăng parallelism chỉ giúp đến một giới hạn. Nhiều worker hơn có thể làm tăng tranh chấp CPU, memory bandwidth, lock, connection pool và I/O queue. Cần tìm đúng công đoạn giới hạn throughput thay vì tăng concurrency một cách tùy tiện.

## Tail latency: trung bình không kể hết câu chuyện

Độ trễ trung bình có thể che khuất trải nghiệm của một nhóm request rất chậm. Vì vậy, hệ thống thường theo dõi các percentile:

- **p50:** 50% request hoàn tất trong thời gian này hoặc nhanh hơn; gần với median.
- **p95:** 95% request hoàn tất trong thời gian này hoặc nhanh hơn.
- **p99:** 99% request hoàn tất trong thời gian này hoặc nhanh hơn.
- **p99.9:** tập trung vào phần đuôi rất chậm của phân phối.

Ví dụ, p50 là 20 ms nhưng p99 là 900 ms có nghĩa phần lớn request nhanh, song một phần nhỏ phải chờ rất lâu. Queueing và service-time variability thường làm phần đuôi tăng trước khi trung bình trở nên quá xấu.

### Fan-out khuếch đại tail latency

Một request tổng hợp có thể gọi nhiều dịch vụ con song song. Nếu kết quả chỉ trả về khi tất cả dịch vụ con hoàn tất, latency end-to-end phụ thuộc vào dịch vụ con chậm nhất.

Giả sử mỗi dịch vụ con có xác suất 99% hoàn tất trong 100 ms. Nếu request gọi 20 dịch vụ độc lập và cần tất cả hoàn tất, xác suất tất cả đều dưới 100 ms là:

\[
0.99^{20} \approx 0.818
\]

Như vậy chỉ khoảng 81,8% request tổng hợp hoàn tất trong 100 ms, dù từng dịch vụ con riêng lẻ đạt 99%. Fan-out khiến tail latency của các thành phần ảnh hưởng mạnh đến trải nghiệm toàn hệ thống.

### Coordinated omission trong đo tải

Một công cụ benchmark gửi request tiếp theo chỉ sau khi request trước hoàn tất có thể vô tình giảm tốc độ gửi khi hệ thống chậm. Trong giai đoạn hệ thống bị nghẽn, chính công cụ tạo tải lại gửi ít request hơn, nên histogram latency có thể bỏ sót những request lẽ ra đã đến trong lúc hệ thống bận.

Hiện tượng này thường được gọi là **coordinated omission**. Khi đo latency, cần phân biệt:

- thời điểm request được lên lịch gửi;
- thời điểm request thực sự được gửi;
- thời điểm server nhận request;
- thời điểm request hoàn tất.

Open-loop load generator có thể giữ tốc độ gửi độc lập với tốc độ phản hồi, giúp quan sát overload rõ hơn. Cần giới hạn số request in-flight để bản thân công cụ không làm cạn tài nguyên hoặc tạo thêm nhiễu.

## Đo lường và chẩn đoán hàng đợi

Một dashboard chỉ có CPU utilization thường không đủ để tìm nguyên nhân latency tăng. Cần đo cả lượng công việc đến, lượng công việc hoàn tất, thời gian phục vụ và thời gian chờ tại từng tầng.

### Các chỉ số nên theo dõi

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Arrival rate | Số công việc đến mỗi giây | Cho biết offered load |
| Completion rate / throughput | Số công việc hoàn tất mỗi giây | Cho biết năng lực thực tế đang phục vụ |
| Queue depth | Số công việc đang chờ | Tăng liên tục cho thấy backlog đang tích tụ |
| Queue age | Tuổi của công việc chờ lâu nhất hoặc một percentile của thời gian chờ | Phát hiện công việc bị kẹt dù queue depth không lớn |
| In-flight requests | Số request đang chờ hoặc đang xử lý | Cho biết mức concurrency và tài nguyên bị giữ |
| Service time | Thời gian thực sự xử lý tại công đoạn | Phân biệt server chậm với request chờ lâu |
| Queue wait time | Thời gian chờ trước khi xử lý | Cho biết tác động trực tiếp của hàng đợi |
| Utilization | Mức sử dụng CPU, worker, connection hoặc thiết bị | Cho biết tài nguyên có gần giới hạn không |
| Reject/drop/timeout rate | Tỷ lệ công việc không được nhận hoặc không hoàn tất đúng hạn | Cho biết overload đã ảnh hưởng người dùng chưa |
| Consumer lag | Số message hoặc thời gian consumer đang tụt lại | Hữu ích với hệ thống streaming và message broker |

Một công thức đơn giản cho backlog trong một khoảng thời gian:

\[
\Delta Q \approx A - C - D
\]

Trong đó \(A\) là số công việc được nhận, \(C\) là số công việc hoàn tất và \(D\) là số công việc bị drop/reject khỏi hàng đợi. Nếu \(A>C+D\), backlog tăng. Với hệ thống không drop, phần chênh lệch giữa arrival và completion tích lũy thành queue.

Cần dùng cùng ranh giới đo. Ví dụ, arrival rate ở API gateway không nhất thiết bằng arrival rate tại database vì một API có thể tạo nhiều query, retry hoặc cache hit.

### Queue depth và queue age bổ sung cho nhau

Queue depth là số công việc đang chờ tại một thời điểm. Queue age là thời gian công việc đã chờ. Một queue có 10 request nhưng request lâu nhất đã chờ 5 giây có thể đáng lo hơn queue có 1.000 request nhưng worker đang drain rất nhanh và request lâu nhất chỉ chờ 2 ms.

Với message broker, consumer lag có thể biểu diễn bằng số message chưa xử lý hoặc thời gian ước tính để bắt kịp. Cần quan sát cả hai nếu tốc độ message không đồng nhất.

### Phân biệt thời gian chờ và thời gian phục vụ

Đặt timestamp tại các ranh giới:

1. request được nhận;
2. request vào queue;
3. worker lấy request;
4. bắt đầu thao tác phụ thuộc;
5. dependency trả kết quả;
6. response được gửi.

Từ đó có thể tính:

\[
W_q = t_{\text{worker-start}} - t_{\text{queue-enter}}
\]

\[
S = t_{\text{service-end}} - t_{\text{worker-start}}
\]

\[
W = t_{\text{response}} - t_{\text{arrival}}
\]

Nếu \(W_q\) tăng nhưng \(S\) ổn định, nguyên nhân thường nằm ở lượng công việc chờ hoặc thiếu worker. Nếu \(S\) tăng, cần kiểm tra CPU, lock, storage, network hoặc dependency. Nếu cả hai tăng, quá tải có thể đã lan qua nhiều tầng.

### Đọc CPU utilization cùng run queue

CPU utilization cao đi kèm run queue dài và CPU pressure tăng thường cho thấy CPU đang là nút thắt. Nhưng CPU utilization thấp không có nghĩa hệ thống không bão hòa: worker có thể đang chờ database connection, lock hoặc I/O; connection pool có thể đầy trong khi CPU còn rảnh.

Trên Linux, các công cụ như top, vmstat, pidstat, iostat, sar và /proc/pressure/ giúp xem CPU, runnable task, I/O và pressure stall. Tên và độ sẵn có của chỉ số phụ thuộc kernel, bản phân phối và cấu hình.

### Đo hàng đợi storage và mạng

- Với storage, xem I/O throughput, IOPS, average request size, queue depth, await/latency và mức sử dụng thiết bị.
- Với network, xem link utilization, packet drop, retransmission, socket backlog, buffer occupancy và RTT.
- Với database, xem active query, lock wait, connection pool pending, query latency và số transaction đang chạy.
- Với thread pool, xem active worker, idle worker, pending task, queue wait và task duration.

Không nên suy luận chỉ từ một chỉ số. Ví dụ, storage utilization cao có thể đi cùng throughput cao và latency thấp trên thiết bị song song tốt; queue depth lớn không tự nó chứng minh thiết bị lỗi. Cần so sánh với baseline của workload và mục tiêu latency.

## Quy trình kiểm tra khi latency tăng

Một quy trình thực tế có thể đi theo thứ tự sau:

1. **Xác định phạm vi ảnh hưởng:** một API, một nhóm người dùng, một vùng địa lý hay toàn bộ dịch vụ.
2. **So sánh arrival rate và completion rate:** xem tải đến có tăng hay năng lực phục vụ có giảm.
3. **Quan sát latency theo percentile:** so sánh p50, p95, p99 và error/timeout rate với baseline.
4. **Tìm queue tăng đầu tiên:** kiểm tra queue depth, queue age và in-flight ở gateway, worker pool, database, storage và broker.
5. **Tách wait time khỏi service time:** xác định request đang chờ worker hay worker đang mất nhiều thời gian xử lý.
6. **Kiểm tra tài nguyên và dependency:** CPU run queue, memory pressure, lock wait, I/O queue, network drop và connection pool.
7. **Thử một thay đổi có kiểm soát:** giảm concurrency, giới hạn admission, tách workload hoặc tăng capacity đúng bottleneck.
8. **Đo lại:** xác minh queue age, throughput, latency percentile và error rate cùng cải thiện.

Trong sự cố đang diễn ra, ưu tiên khôi phục dịch vụ và bảo vệ các request quan trọng. Phân tích tối ưu sâu nên diễn ra sau khi tải đã được kiểm soát để tránh thay đổi nhiều thông số cùng lúc và làm khó việc xác định nguyên nhân.

## Load testing và xác định operating point

Một bài load test có ích cần mô phỏng đúng kiểu traffic và đo cả latency lẫn throughput.

### Các pha thử tải

- **Baseline:** chạy ở tải thấp để đo service time và chi phí cố định.
- **Ramp-up:** tăng arrival rate theo từng bước để tìm điểm queue bắt đầu tăng nhanh.
- **Steady state:** giữ tải ở mỗi mức đủ lâu để quan sát queue và latency ổn định.
- **Burst:** tạo đợt tải ngắn cao hơn bình thường để kiểm tra headroom và khả năng drain queue.
- **Overload:** vượt công suất có kiểm soát để xác minh reject, backpressure và phục hồi.
- **Recovery:** giảm tải về mức bình thường và đo thời gian backlog trở lại mức an toàn.

Cần kiểm tra cả cold cache và warm cache nếu hành vi khác nhau; chạy nhiều lần và dùng cùng dữ liệu đầu vào để kết quả có thể so sánh.

### Open-loop và closed-loop load

**Closed-loop test** gửi request mới khi request trước hoàn tất. Khi server chậm, tốc độ gửi tự giảm. Cách này hữu ích để mô phỏng client có concurrency cố định, nhưng có thể che khuất coordinated omission.

**Open-loop test** lên lịch request theo tốc độ đến mục tiêu độc lập với tốc độ phản hồi. Nó phù hợp để mô phỏng offered load và quan sát hệ thống khi arrival rate vượt khả năng xử lý. Cần đặt giới hạn in-flight và tài nguyên cho load generator để tránh làm chính máy tạo tải thành bottleneck.

### Throughput-latency curve

Khi tải tăng, throughput thường tăng gần tuyến tính ở vùng tải thấp. Gần giới hạn, throughput bắt đầu tăng chậm hoặc chững lại, trong khi latency và queue depth tăng mạnh. Vùng sau điểm gãy là vùng cần thận trọng.

Một operating point phù hợp thường nằm dưới điểm gãy, có đủ headroom cho burst và vẫn đáp ứng SLO. Không nên chọn điểm vận hành chỉ dựa trên throughput tối đa của một lần benchmark.

## Ví dụ sự cố: worker pool bị nghẽn do database

Một API có 20 worker. Bình thường mỗi worker hoàn tất trung bình 10 request/giây, nên công suất lý thuyết của pool là 200 request/giây. Database là dependency dùng chung.

Trong giờ cao điểm:

- arrival rate tăng từ 120 lên 180 request/giây;
- một truy vấn mới làm service time của thao tác database tăng;
- mỗi request giữ worker và connection lâu hơn;
- số connection đang dùng tăng đến giới hạn pool;
- request mới phải chờ connection, làm queue của ứng dụng tăng;
- p99 latency tăng và một số client timeout.

Chỉ tăng worker từ 20 lên 40 có thể làm ứng dụng gửi nhiều query đồng thời hơn, khiến database chịu áp lực lớn hơn. Một cách xử lý có thứ tự:

1. Tách thời gian chờ connection khỏi thời gian query thực thi.
2. Xác định query nào tăng service time và kiểm tra execution plan, index, lock hoặc I/O.
3. Giới hạn concurrency truy cập database để giữ số query đồng thời trong mức database xử lý ổn định.
4. Dùng bounded queue và trả lỗi quá tải sớm khi không còn slot.
5. Cache hoặc tối ưu query nếu dữ liệu và tính nhất quán cho phép.
6. Đặt timeout và retry budget; không retry ngay các request đã timeout khi database đang nghẽn.
7. Chỉ tăng worker hoặc connection limit sau khi xác nhận database có headroom.

Khi service time database trở lại bình thường, throughput có thể tăng và queue giảm. Đo queue age và p99 giúp xác nhận request mới không còn phải chờ quá lâu.

## Các hiểu lầm thường gặp

- **“CPU dưới 100% nghĩa là hệ thống còn dư công suất.”** Một pool, lock, database connection hoặc thiết bị I/O có thể đã bão hòa trong khi CPU vẫn rảnh.
- **“Utilization 90% luôn là an toàn.”** Độ trễ phụ thuộc mô hình đến, độ biến thiên, số server và SLO; không có ngưỡng chung cho mọi workload.
- **“Queue càng dài càng hấp thụ burst tốt.”** Queue quá dài giữ tài nguyên và biến overload thành latency rất lớn.
- **“Tăng worker luôn tăng throughput.”** Nếu bottleneck ở dependency dùng chung, nhiều worker có thể làm dependency quá tải hơn.
- **“Throughput cao nghĩa là latency tốt.”** Throughput có thể chững lại trong khi queue và p99 tiếp tục tăng.
- **“Latency trung bình đủ để đánh giá trải nghiệm.”** p95/p99 và queue age có thể xấu đi dù trung bình chưa tăng nhiều.
- **“Timeout nghĩa là request đã dừng ở server.”** Client có thể đã timeout trong khi server vẫn đang xử lý; retry có thể tạo công việc trùng lặp.
- **“Buffer lớn luôn tốt.”** Buffer hấp thụ burst nhưng có thể gây bufferbloat và giữ packet/request chờ quá lâu.
- **“Autoscaling lập tức giải quyết overload.”** Scale-out cần thời gian và không giúp nếu bottleneck nằm ở dependency không thể mở rộng cùng cách.
- **“Một queue depth snapshot đủ để kết luận.”** Cần xem xu hướng, queue age, arrival/completion rate và latency theo thời gian.

## Ghi nhớ

Hàng đợi xuất hiện khi công việc đến nhanh hơn khả năng được phục vụ ngay. Utilization đo tỷ lệ năng lực đang dùng, nhưng khi tiến gần 100%, phần headroom còn lại nhỏ và thời gian chờ có thể tăng phi tuyến. Little's Law \(L=\lambda W\) liên hệ số công việc trung bình, throughput và thời gian trong hệ thống. Mô hình M/M/1 cho thấy \(W=S/(1-\rho)\); M/G/1 cho thấy độ biến thiên service time cũng làm tăng thời gian chờ; M/M/c mô tả một hàng đợi dùng chung nhiều worker.

Trong hệ thống thực, hàng đợi nằm ở CPU scheduler, socket, thread pool, database connection pool, storage và network buffer. Chúng có thể nối tiếp nhau và tạo nút thắt cổ chai, head-of-line blocking hoặc overload cascade. Retry storm và buffer quá lớn có thể làm tình trạng xấu thêm.

Muốn giữ latency ổn định, cần theo dõi arrival/completion rate, queue depth, queue age, service time, wait time, utilization, p95/p99 và error rate. Bounded queue, admission control, backpressure, load shedding, concurrency limit, bulkhead và autoscaling có thể giúp kiểm soát tải nếu được áp dụng tại đúng bottleneck. Load test cần bao gồm ramp-up, burst, overload và recovery để chọn operating point có headroom và đáp ứng SLO.
