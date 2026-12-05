# Quan hệ giữa concurrency, thông lượng và thời gian phục vụ

## 1. Ba đại lượng mô tả khả năng xử lý

Khi một ứng dụng nhận nhiều request cùng lúc, cần biết có bao nhiêu công việc đang được xử lý, hệ thống hoàn tất được bao nhiêu công việc trong một đơn vị thời gian và mỗi công việc chiếm tài nguyên trong bao lâu. Ba đại lượng này liên hệ chặt chẽ với nhau:

- **Concurrency (mức đồng thời):** số công việc đang tồn tại đồng thời trong một phạm vi xác định. Có thể đo số request đang ở trong hệ thống, số worker đang chạy, số connection đang được mượn hoặc số tác vụ đang chờ.
- **Throughput (thông lượng):** số công việc hoàn tất trong một đơn vị thời gian, ví dụ request/giây, message/giây hoặc giao dịch/giây.
- **Service time (thời gian phục vụ):** thời gian một tài nguyên thực sự được chiếm dụng để phục vụ một công việc. Tùy phạm vi đo, đây có thể là thời gian CPU xử lý, thời gian giữ connection, thời gian worker thực thi hoặc thời gian database xử lý truy vấn.

Cần phân biệt service time với **response time (thời gian phản hồi)**. Response time là thời gian từ khi hệ thống nhận công việc đến khi trả kết quả, có thể bao gồm thời gian chờ trong queue, thời gian lấy tài nguyên, thời gian xử lý và thời gian chờ các dependency. Một request có thể chỉ cần 40 ms xử lý thực tế nhưng mất 500 ms để hoàn tất vì phải chờ 460 ms.

| Đại lượng | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Concurrency | Có bao nhiêu công việc đang cùng tồn tại hoặc chiếm tài nguyên? | 80 request đang in-flight; 12 connection đang active |
| Throughput | Hệ thống hoàn tất bao nhiêu công việc mỗi giây? | 250 request/giây |
| Service time | Một công việc chiếm tài nguyên trong bao lâu? | Một request giữ connection trung bình 40 ms |
| Response time | Người gọi phải chờ bao lâu để nhận kết quả? | p95 response time là 320 ms |

Mỗi số đo phải gắn với phạm vi cụ thể. Concurrency của toàn API không giống concurrency của một thread pool. Service time ở tầng ứng dụng không nhất thiết bằng thời gian giữ connection hoặc CPU time. Nếu trộn các phạm vi đo, phép tính năng lực sẽ sai.

## 2. Định luật Little: số công việc, thông lượng và thời gian trong hệ thống

Định luật Little mô tả một hệ thống ổn định bằng công thức:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình đang ở trong hệ thống, bao gồm công việc chờ và công việc đang được phục vụ.
- \(\lambda\) là throughput trung bình, tức số công việc hoàn tất trong một đơn vị thời gian.
- \(W\) là thời gian trung bình một công việc lưu lại trong hệ thống, từ lúc vào đến lúc rời khỏi phạm vi đo.

Nếu đo request ở toàn bộ API, \(L\) là số request in-flight và \(W\) là response time trung bình. Nếu đo riêng một queue, \(L\) là số tác vụ trung bình trong queue và \(W\) là thời gian chờ trung bình tại queue đó. Ba đại lượng phải thuộc cùng một ranh giới đo.

Ví dụ, một API hoàn tất trung bình 200 request/giây và mỗi request mất trung bình 0,5 giây trong hệ thống. Số request in-flight trung bình là:

\[
L = 200 \times 0.5 = 100\text{ request}
\]

Nếu response time tăng lên 1 giây trong khi throughput vẫn là 200 request/giây, số request in-flight trung bình tăng lên 200. Điều này không có nghĩa hệ thống đã tăng năng lực; có thể nhiều request đang chờ hơn.

Định luật Little áp dụng cho trung bình trong một khoảng quan sát ổn định, với dòng công việc vào và ra được đo nhất quán. Không dùng một ảnh chụp tức thời của queue hoặc một đợt tăng tải ngắn để thay thế các giá trị trung bình trong trạng thái ổn định.

## 3. Concurrency đang phục vụ và concurrency đang chờ

Tổng số công việc in-flight thường gồm hai nhóm:

1. **Đang được phục vụ:** đã chiếm worker, connection, CPU hoặc tài nguyên tương ứng.
2. **Đang chờ:** đã được nhận nhưng chưa lấy được tài nguyên hoặc chưa đến lượt xử lý.

Hai nhóm này có ý nghĩa vận hành khác nhau. Tăng số worker có thể tăng concurrency đang phục vụ nếu còn tài nguyên phía sau. Tăng queue capacity chỉ cho phép giữ thêm công việc chờ; nó không làm tăng số công việc có thể hoàn tất mỗi giây.

Với một loại tài nguyên có thời gian chiếm dụng trung bình \(S\), số tài nguyên đang bận trung bình liên hệ với throughput theo:

\[
N_{active} = X S
\]

Trong đó \(X\) là throughput và \(S\) là thời gian một công việc giữ tài nguyên đó. Công thức này là cách áp dụng định luật Little cho phần thời gian phục vụ của tài nguyên.

Ví dụ, nếu hệ thống hoàn tất 300 request/giây và mỗi request giữ một connection trung bình 30 ms, số connection đang được mượn trung bình là:

\[
N_{connection} = 300 \times 0.030 = 9
\]

Con số 9 là mức active trung bình theo giả định trên. Pool vẫn cần đủ chỗ cho biến động, phân bố thời gian giữ connection, các request đồng thời tăng đột biến và các tác vụ khác dùng chung pool. Không thể kết luận pool tối đa nên có đúng 9 connection chỉ từ phép tính trung bình.

Nếu một request phải chờ connection 200 ms trước khi sử dụng connection trong 30 ms, response time của request tăng thêm 200 ms nhưng service time của connection vẫn là 30 ms. Khi tính nhu cầu connection, dùng thời gian connection thực sự bị giữ; khi tính concurrency toàn API, dùng response time từ đầu đến cuối.

## 4. Mối quan hệ giữa concurrency và throughput

Khi tài nguyên còn dư, tăng concurrency thường giúp hệ thống tận dụng khoảng thời gian mà một công việc đang chờ I/O hoặc chờ một tài nguyên khác. Nhiều công việc có thể tiến triển xen kẽ, vì vậy throughput tăng khi concurrency tăng.

Mối quan hệ này chỉ đúng trong vùng hệ thống còn khả năng phục vụ thêm. Khi một tài nguyên đạt giới hạn, throughput tiến gần mức trần. Tăng concurrency sau điểm đó thường làm queue và response time tăng nhanh, trong khi throughput chỉ tăng rất ít hoặc không tăng.

```mermaid
flowchart TD
    A[Concurrency tăng] --> B{Tài nguyên còn dư?}
    B -->|Có| C[Thêm công việc được phục vụ đồng thời]
    C --> D[Throughput có thể tăng]
    B -->|Không| E[Tài nguyên bão hòa]
    E --> F[Queue và thời gian chờ tăng]
    F --> G[Response time tăng; throughput gần mức trần]
```

Có thể hình dung đường tải theo ba vùng:

- **Vùng tải thấp:** concurrency thấp, tài nguyên còn nhàn rỗi. Tăng concurrency thường làm throughput tăng gần tuyến tính và latency ít thay đổi.
- **Vùng gần điểm bão hòa:** tài nguyên chính bắt đầu bận phần lớn thời gian. Throughput vẫn có thể tăng nhưng latency và queue nhạy hơn với biến động tải.
- **Vùng quá tải:** nhu cầu vượt khả năng phục vụ. Queue kéo dài, timeout và rejection tăng; throughput hữu ích có thể đứng yên hoặc giảm vì retry, context switching, GC và công việc bị hủy.

Điểm chuyển từ vùng gần bão hòa sang quá tải thường được gọi là *knee* của đường hiệu năng. Mục tiêu vận hành là chọn concurrency và throughput mục tiêu có đủ khoảng dự phòng trước điểm này, dựa trên SLO và mức biến động thực tế.

## 5. Thời gian phục vụ quyết định nhu cầu tài nguyên

Service time càng dài thì một công việc giữ tài nguyên càng lâu. Với cùng throughput, thời gian giữ dài hơn làm tăng số tài nguyên phải hoạt động đồng thời.

Ví dụ, một API hoàn tất 100 request/giây. Nếu mỗi request giữ connection 20 ms, nhu cầu active trung bình là 2 connection. Nếu thời gian giữ connection tăng lên 100 ms, nhu cầu active trung bình tăng lên 10 connection dù throughput không đổi.

Thời gian phục vụ có thể tăng do:

- Truy vấn database chậm, khóa tranh chấp hoặc thiếu index.
- Dịch vụ HTTP phụ thuộc phản hồi chậm.
- CPU contention, CPU throttling hoặc công việc tính toán tăng.
- Garbage collection kéo dài, allocation rate cao hoặc bộ nhớ bị thiếu.
- I/O chậm, buffer không phù hợp hoặc payload lớn.
- Lock contention, thread bị block hoặc scheduler không cấp CPU kịp.
- Retry hoặc xử lý lặp khiến một yêu cầu tiêu tốn thêm công việc.

Service time không phải lúc nào cũng cố định khi concurrency tăng. Tranh chấp CPU, cache miss, khóa và tải lên dependency có thể làm service time tăng theo tải. Vì vậy, không nên lấy service time đo ở tải thấp rồi dùng như một hằng số tuyệt đối để dự báo tải rất cao.

## 6. Ước lượng năng lực của từng tài nguyên

Một request có thể tiêu thụ nhiều tài nguyên. Mỗi tài nguyên có một mức năng lực riêng và tài nguyên giới hạn nhất sẽ chi phối throughput tối đa của đường xử lý.

Với tài nguyên có \(m\) đơn vị phục vụ song song và mỗi request sử dụng tài nguyên trong thời gian trung bình \(D\), mức sử dụng tài nguyên xấp xỉ:

\[
U = \frac{X D}{m}
\]

Trong đó:

- \(U\) là tỷ lệ sử dụng tài nguyên, từ 0 đến 1 trong mô hình lý tưởng.
- \(X\) là throughput của request.
- \(D\) là service demand: tổng thời gian một request chiếm một đơn vị tài nguyên thuộc nhóm đang xét.
- \(m\) là số đơn vị phục vụ song song, ví dụ số core được cấp hoặc số connection trong pool.

Từ đó, mức throughput lý tưởng tại giới hạn tài nguyên là:

\[
X_{max} \approx \frac{m}{D}
\]

Đây là ước lượng trần cho riêng tài nguyên đó. Throughput thực tế còn phụ thuộc các tài nguyên khác, chi phí điều phối, phân bố service time, giới hạn downstream và headroom cần giữ.

### 6.1. CPU

Với CPU, \(D_{CPU}\) là số giây CPU mà một request tiêu thụ, không phải tổng thời gian request tồn tại. Nếu một request dùng trung bình 25 ms CPU và container có 4 core hiệu dụng, trần lý tưởng theo CPU là:

\[
X_{CPU,max} \approx \frac{4}{0.025} = 160\text{ request/giây}
\]

Nếu request mất 500 ms wall-clock nhưng chỉ dùng 25 ms CPU, không được lấy 500 ms làm CPU demand. Phần thời gian còn lại có thể là chờ I/O hoặc chờ tài nguyên khác.

### 6.2. Thread pool

Với thread pool có \(m\) worker, thời gian worker bị chiếm dụng trên mỗi tác vụ là service demand của pool. Nếu worker chờ I/O đồng bộ, thời gian chờ đó vẫn chiếm worker và làm giảm năng lực của pool. Thread pool có thể bão hòa dù CPU chưa bận hết.

Tăng worker có thể giúp nếu worker trước đó chờ I/O và dependency còn khả năng xử lý thêm. Nếu bottleneck nằm ở CPU hoặc database, tăng worker chỉ làm tăng số công việc cạnh tranh, số thread stack và số request đang giữ tài nguyên.

### 6.3. Connection pool

Với connection pool có \(P\) connection, nếu mỗi request giữ connection trung bình \(D_{conn}\) giây thì:

\[
X_{conn,max} \approx \frac{P}{D_{conn}}
\]

Phải tính tổng thời gian connection bị giữ trong một request. Nếu request mở hai connection đồng thời, hoặc gọi nhiều truy vấn tuần tự, service demand cần phản ánh đúng thời gian chiếm dụng tương ứng. Connection được giữ trong khi gọi một API không liên quan cũng làm tăng demand của pool.

### 6.4. Heap, off-heap và buffer

Bộ nhớ không có công thức throughput đơn giản như số worker hoặc connection. Tuy vậy, concurrency thường làm tăng số đối tượng và buffer đang sống cùng lúc. Nếu mỗi request giữ trung bình 2 MB dữ liệu và có 150 request đồng thời, phần dữ liệu đó có thể chiếm khoảng 300 MB, chưa tính object overhead, bản sao, cache và bộ nhớ dùng chung.

Heap, direct buffer, native memory và thread stack phải được quan sát riêng và đối chiếu với memory limit của tiến trình/container. Tăng concurrency có thể làm heap occupancy, allocation rate và GC pressure tăng, từ đó kéo dài service time và giảm throughput.

### 6.5. File descriptor và socket

Request đồng thời có thể mở file hoặc socket. Cần theo dõi số descriptor đang dùng, số kết nối, thời gian giữ socket và giới hạn của tiến trình. Một socket bị giữ lâu làm tăng số kết nối cần thiết ngay cả khi CPU demand của request rất nhỏ. Giới hạn descriptor hoặc giới hạn phía đối tác có thể trở thành trần throughput trước khi CPU bão hòa.

## 7. Ví dụ tính ngân sách cho một API

Giả sử một API có đặc điểm đo được ở tải đại diện:

- Mỗi request dùng trung bình 25 ms CPU.
- Mỗi request giữ một connection database trung bình 40 ms.
- Container được cấp 6 core hiệu dụng.
- Connection pool có 24 connection.
- Đội vận hành muốn giữ các tài nguyên chính dưới khoảng 70% mức sử dụng trong điều kiện tải mục tiêu để dành headroom.

Ước lượng trần theo từng tài nguyên:

| Tài nguyên | Năng lực | Service demand mỗi request | Throughput trần lý tưởng |
|---|---:|---:|---:|
| CPU | 6 core | 0,025 giây CPU | 240 request/giây |
| Connection pool | 24 connection | 0,040 giây | 600 request/giây |

CPU là giới hạn thấp hơn trong hai tài nguyên đã xét. Với mục tiêu sử dụng CPU khoảng 70%, throughput mục tiêu sơ bộ là:

\[
X_{target} = 0.70 \times 240 = 168\text{ request/giây}
\]

Ở mức 168 request/giây, nhu cầu trung bình theo hai tài nguyên là:

\[
N_{CPU-equivalent} = 168 \times 0.025 = 4.2\text{ core}
\]

\[
N_{connection} = 168 \times 0.040 = 6.72\text{ connection}
\]

Nếu response time trung bình toàn API là 120 ms, số request in-flight trung bình theo định luật Little là:

\[
L = 168 \times 0.120 = 20.16\text{ request}
\]

Ba con số trên mô tả ba phạm vi khác nhau: CPU-equivalent là mức tiêu thụ CPU, số connection là mức active trung bình trong pool và 20,16 là số request trung bình đang ở toàn bộ API. Không thể lấy một con số thay cho con số còn lại.

Đây mới là ước lượng ban đầu. Database có thể có giới hạn thấp hơn, service time có thể tăng khi tải cao, và p95/p99 có thể vượt SLO trước khi mức sử dụng trung bình đạt 70%. Cần kiểm chứng bằng load test và telemetry trong môi trường gần với production.

## 8. Đo lường đúng để tính được quan hệ

Để tính và giải thích concurrency, throughput và service time, cần thu thập số đo có cùng ranh giới và cùng khoảng thời gian.

| Nhóm đo | Metric nên có | Ý nghĩa |
|---|---|---|
| Lưu lượng | Request/message completed, throughput theo endpoint hoặc loại tác vụ | Số công việc hoàn tất trong một đơn vị thời gian |
| Concurrency | In-flight requests, active workers, active connections, running tasks | Số công việc đang tồn tại hoặc đang chiếm tài nguyên |
| Độ trễ | Response time histogram, p50/p95/p99, timeout | Thời gian người gọi thực sự chờ |
| Queue | Queue depth, oldest age, enqueue/dequeue rate, rejection | Công việc đang chờ và tốc độ queue tăng/giảm |
| CPU | Process/container CPU, CPU time, throttling, run queue | Mức tiêu thụ và tranh chấp CPU |
| JVM memory | Heap used/committed, allocation rate, GC pause, live set sau GC | Áp lực cấp phát và bộ nhớ còn được giữ |
| Native/container memory | RSS, direct buffer, native memory, memory limit và OOM event | Tổng bộ nhớ ngoài heap và giới hạn container |
| Thread | Pool active/size/queue, thread state, blocked time | Mức chiếm dụng worker và thời gian chờ khóa/I/O |
| Connection | Active/idle/pending, acquire latency, hold duration, timeout | Nhu cầu và thời gian chiếm dụng connection |
| I/O và socket | I/O latency, descriptor count, socket count, network throughput | Năng lực và mức chiếm dụng tài nguyên hệ điều hành |

### 8.1. Đo service time theo từng tài nguyên

Một request nên có các mốc thời gian đủ để tách thời gian chờ và thời gian phục vụ. Ví dụ:

1. Thời điểm request đến cổng vào.
2. Thời điểm request được nhận vào hàng đợi.
3. Thời điểm worker bắt đầu xử lý.
4. Thời điểm lấy được connection.
5. Thời điểm bắt đầu và kết thúc truy vấn.
6. Thời điểm trả connection.
7. Thời điểm trả response.

Từ các mốc này có thể xác định queue wait, connection acquire time, connection hold time, query duration và tổng response time. Không nên suy ra connection hold time từ response time nếu request còn làm nhiều việc khác.

Với CPU, đo CPU time theo request hoặc theo nhóm tác vụ bằng profiler hoặc công cụ quan sát phù hợp. Với thread pool, đo thời gian worker bị chiếm dụng và thời gian tác vụ chờ trong queue. Với buffer, theo dõi số byte đang dùng, thời gian lưu giữ và allocation/release rate.

### 8.2. Dùng histogram và percentile

Giá trị trung bình giúp áp dụng các quan hệ tổng quát, nhưng có thể che khuất đuôi phân bố. Một số ít request giữ connection trong vài giây có thể làm pool cạn dù thời gian giữ trung bình có vẻ thấp. Vì vậy, cần quan sát histogram và p50/p95/p99 của response time, service time và thời gian giữ tài nguyên.

Percentile của nhiều giai đoạn không thể cộng trực tiếp để tạo percentile toàn request. Muốn hiểu request chậm, cần trace theo từng request hoặc phân tích histogram theo từng giai đoạn trên cùng tập mẫu.

### 8.3. Dùng đơn vị và khoảng thời gian nhất quán

Nếu throughput đo bằng request/giây thì service time phải đổi sang giây/request. CPU demand phải dùng CPU-second/request. Bộ nhớ phải thống nhất byte hoặc MiB. Khi đối chiếu metric, dùng cùng khoảng thời gian và lọc cùng nhóm endpoint, status hoặc loại tác vụ.

Throughput nên tính theo công việc hoàn tất thành công và theo dõi riêng lỗi, timeout, rejection và retry. Nếu chỉ tính request được gửi vào, có thể nhầm tốc độ nhận tải với tốc độ hệ thống thực sự hoàn tất công việc.

## 9. Load test để tìm điểm bão hòa

Load test giúp xác định throughput và latency thay đổi thế nào khi tăng concurrency hoặc tốc độ request đến. Một quy trình thực tế gồm:

1. **Chọn workload đại diện:** xác định endpoint, kích thước payload, tỷ lệ đọc/ghi, cache hit, dependency và phân bố dữ liệu gần thực tế.
2. **Đặt baseline:** đo khi tải thấp để biết service time, CPU demand, connection hold time và response time nền.
3. **Làm nóng hệ thống:** cho JVM, JIT, cache và pool đạt trạng thái ổn định trước khi lấy số liệu chính.
4. **Tăng tải theo bậc:** tăng concurrency hoặc arrival rate theo từng mức, giữ đủ lâu để queue và metric ổn định.
5. **Ghi nhận điểm knee:** tìm vùng throughput bắt đầu chững trong khi latency, queue hoặc utilization tăng nhanh.
6. **Thử mức tải mục tiêu và burst:** xác nhận hệ thống có headroom và có thể phục hồi sau đợt tăng tải.
7. **Lặp lại khi thay đổi một yếu tố:** ví dụ đổi pool size, worker count hoặc timeout để xác định tác động và giới hạn mới.

### 9.1. Mô hình tải mở và tải đóng

Trong **open workload**, bộ tạo tải phát request theo arrival rate định trước, độc lập với thời gian phản hồi của hệ thống. Mô hình này phù hợp để mô phỏng lưu lượng đến từ người dùng hoặc hệ thống bên ngoài. Nếu hệ thống chậm, request vẫn tiếp tục đến và queue thể hiện rõ nguy cơ tích tụ.

Trong **closed workload**, một số lượng client ảo cố định gửi request tiếp theo sau khi request trước hoàn tất, có thể cộng thêm think time. Khi response time tăng, tốc độ gửi request tự giảm. Mô hình này hữu ích cho một nhóm người dùng tương tác cố định nhưng có thể che khuất hiện tượng quá tải nếu dùng thay cho workload có arrival rate độc lập.

Với closed workload, quan hệ thường dùng là:

\[
N = X(R + Z)
\]

Trong đó \(N\) là số client đang hoạt động, \(X\) là throughput, \(R\) là response time và \(Z\) là think time trung bình. Khi không có think time, công thức trở về dạng Little cho số công việc trong hệ thống. Cần chọn mô hình tải phù hợp với hành vi thực tế của hệ thống cần kiểm tra.

### 9.2. Tránh kết luận từ một lần chạy

Load generator có thể trở thành bottleneck nếu CPU, mạng hoặc số socket của máy phát tải bị giới hạn. Cache quá nóng, dữ liệu thử quá nhỏ hoặc chỉ chạy trong thời gian ngắn cũng có thể tạo kết quả lạc quan. Nên kiểm tra sức khỏe của máy phát tải, lặp lại thử nghiệm và giữ lại cấu hình, phiên bản, dữ liệu và điều kiện chạy để so sánh.

Không nên chỉ báo cáo throughput cực đại. Cần báo cáo throughput đạt được tại ngưỡng latency và error rate chấp nhận được, cùng với mức sử dụng và queue của các tài nguyên liên quan.

## 10. Chọn giới hạn concurrency và kích thước pool

Giới hạn concurrency nhằm ngăn hệ thống nhận nhiều công việc hơn khả năng phục vụ an toàn. Việc chọn giới hạn cần kết hợp:

- Throughput mục tiêu và service demand đo được của từng tài nguyên.
- Năng lực của downstream, ví dụ database hoặc dịch vụ HTTP.
- SLO response time, đặc biệt là p95 và p99.
- Headroom cho burst, biến động service time và công việc nền.
- Memory budget cho request đang in-flight, thread stack, buffer và đối tượng tạm.
- Chính sách từ chối, backpressure và ưu tiên nghiệp vụ khi quá tải.

### 10.1. Tính concurrency đang phục vụ cần thiết

Nếu throughput mục tiêu là \(X\) và service time của một tài nguyên là \(S\), số đơn vị tài nguyên bận trung bình cần thiết là:

\[
C_{active} = X S
\]

Ví dụ, một pool phục vụ 150 request/giây và mỗi request giữ worker 80 ms cần trung bình:

\[
C_{active} = 150 \times 0.080 = 12\text{ worker}
\]

Đây là mức bận trung bình, không phải giới hạn pool hoàn chỉnh. Cần xem phân bố thời gian phục vụ, burst, tác vụ nền, số worker bị block và ngân sách CPU/bộ nhớ trước khi chọn kích thước thực tế.

### 10.2. Giới hạn queue và áp dụng backpressure

Queue hữu hạn giúp giới hạn lượng công việc đang chờ và bộ nhớ bị giữ. Khi queue đầy, hệ thống có thể từ chối sớm, trả mã quá tải, giảm tốc producer hoặc chuyển tác vụ sang cơ chế xử lý bền vững nếu nghiệp vụ yêu cầu.

Một queue quá lớn có thể khiến request chờ lâu hơn deadline, giữ payload và làm tăng heap. Queue nhỏ hơn giúp phát hiện quá tải sớm nhưng cần chính sách xử lý rejection rõ ràng. Chọn queue capacity dựa trên ngân sách thời gian chờ, tốc độ tiêu thụ và bộ nhớ mỗi tác vụ, không chỉ dựa trên số lượng tùy ý.

### 10.3. Tách giới hạn theo tài nguyên và nhóm công việc

Thread pool, connection pool và giới hạn request in-flight phục vụ các mục đích khác nhau. Một request có thể chiếm worker nhưng chưa chiếm connection; sau đó lấy connection trong một khoảng thời gian ngắn. Nếu dùng chung một giới hạn cho tất cả giai đoạn, có thể lãng phí tài nguyên hoặc để một nhóm tác vụ chiếm hết năng lực của nhóm khác.

Bulkhead hoặc pool riêng có thể cô lập nhóm công việc có đặc tính khác nhau, chẳng hạn truy vấn báo cáo dài và request tra cứu ngắn. Việc tách pool cần cân nhắc tổng ngân sách tài nguyên và giới hạn downstream; chia pool không tạo thêm CPU hay connection ở phía database.

## 11. Ví dụ điều tra: tăng concurrency nhưng throughput không tăng

Một API có 16 worker và throughput ổn định ở 180 request/giây. Nhóm vận hành tăng lên 32 worker nhưng throughput vẫn quanh 182 request/giây. Trong khi đó, p95 response time tăng từ 220 ms lên 900 ms, số request chờ connection tăng và CPU của ứng dụng chỉ ở mức 45%.

Các quan sát gợi ý bottleneck có thể nằm ở connection pool hoặc database thay vì CPU. Quy trình điều tra:

1. So sánh throughput và latency theo cùng khoảng thời gian trước/sau khi tăng worker.
2. Kiểm tra active, idle, pending và connection acquire latency của pool.
3. Đo connection hold duration và thời gian truy vấn ở database.
4. Dùng trace để xem request giữ worker trong lúc chờ lấy connection hay trong lúc chờ database.
5. Kiểm tra tải và giới hạn phía database trước khi thay đổi kích thước pool.

Nếu connection pool đã bão hòa, tăng worker chỉ cho phép nhiều request cùng chờ connection hơn. Hướng xử lý có thể là giảm thời gian giữ connection, tối ưu truy vấn, giới hạn concurrency ở tầng gọi database hoặc điều chỉnh pool sau khi xác nhận database còn khả năng phục vụ. Mục tiêu là cải thiện throughput trong ngưỡng latency chấp nhận được, không phải tối đa hóa số worker.

## 12. Những sai lầm thường gặp

- **Đồng nhất concurrency với throughput:** nhiều request đang chạy không có nghĩa nhiều request hoàn tất hơn.
- **Dùng response time thay service time:** thời gian chờ queue làm sai ước lượng nhu cầu worker hoặc connection.
- **Dùng CPU utilization để kết luận toàn hệ thống còn dư tải:** pool, thread, I/O hoặc downstream có thể đã bão hòa.
- **Tăng pool theo cảm tính:** pool lớn hơn có thể đẩy quá tải sang database, tăng memory hoặc tăng context switching.
- **Chỉ nhìn trung bình:** tail latency và thời gian giữ tài nguyên dài có thể làm pool cạn dù average vẫn thấp.
- **Đếm request đến thay vì request hoàn tất:** tốc độ nhận tải không phải throughput hữu ích.
- **Tăng queue để che latency:** queue lớn làm công việc chờ lâu hơn và giữ nhiều bộ nhớ hơn.
- **Ngoại suy service time ở tải thấp:** contention và GC có thể khiến service demand tăng khi concurrency cao.
- **Bỏ qua lỗi và retry:** retry có thể làm số lần thực thi tăng và tạo throughput đo được nhưng không tạo thêm kết quả nghiệp vụ hữu ích.

## 13. Nguyên tắc áp dụng trong vận hành

- Định nghĩa rõ phạm vi của mọi số đo: toàn request, queue, worker, connection hay một dependency.
- Dùng định luật Little để liên hệ số công việc trung bình, throughput và thời gian trong cùng một phạm vi.
- Đo service demand theo từng tài nguyên; phân biệt CPU time, wall-clock time, thời gian chờ và thời gian giữ tài nguyên.
- Tăng concurrency chỉ khi tài nguyên và dependency còn khả năng phục vụ thêm.
- Tìm điểm knee bằng load test và chọn mục tiêu có headroom theo SLO.
- Theo dõi throughput hoàn tất, latency percentile, queue age, active/pending pool, CPU, memory và lỗi cùng nhau.
- Giới hạn concurrency và queue; áp dụng backpressure hoặc từ chối sớm khi hệ thống gần quá tải.
- Kiểm chứng mọi thay đổi bằng cùng workload và điều kiện đo có thể so sánh.

Hiểu quan hệ giữa concurrency, throughput và service time giúp xác định số công việc nên nhận đồng thời, lượng tài nguyên cần cấp và thời điểm hệ thống bắt đầu bão hòa. Khi các đại lượng được đo đúng phạm vi, người vận hành có thể phân biệt tăng tải hữu ích với tích tụ công việc chờ, tìm bottleneck và đặt ngân sách tài nguyên phù hợp cho ứng dụng runtime.
